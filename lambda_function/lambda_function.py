"""
Night Watch Care - ingest Lambda (Python 3.12)

Receives an IV reading, stores it, checks the alert rules and
records an alert (once) in the Alerts table.

Env vars:  API_KEY  (shared secret the simulator must send)
Tables:    Patients  (pk: patient_id)
           IVReadings (pk: patient_id, sk: ts [Number])
           Alerts     (pk: patient_id, sk: alert_type)
"""
import json
import os
import time
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb")
patients = dynamodb.Table("Patients")
readings = dynamodb.Table("IVReadings")
alerts = dynamodb.Table("Alerts")

LOW_MINUTES = 15      # alert when bag will be empty within this many minutes
EMPTY_ML = 5          # alert when this little fluid remains
STOPPED_FLOW = 1.0    # ml/hr below this means flow has stopped


def respond(code, body):
    return {
        "statusCode": code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def evaluate(level_ml, flow_ml_hr, expected_ml_hr):
    """Return a list of (alert_type, message) for this reading."""
    found = []
    if level_ml <= EMPTY_ML:
        found.append(("EMPTY", f"IV bag almost empty ({level_ml:.0f} ml left)"))
    elif expected_ml_hr > 0 and flow_ml_hr < STOPPED_FLOW:
        found.append(("FLOW_STOPPED", "IV flow has stopped or is blocked"))
    elif flow_ml_hr > 0:
        minutes_left = level_ml / flow_ml_hr * 60
        if minutes_left <= LOW_MINUTES:
            found.append(
                ("LOW_FLUID", f"IV bag empty in about {minutes_left:.0f} minutes")
            )
    return found


def raise_alert(patient_id, alert_type, message):
    """Create the alert unless one is already open. Returns True if new."""
    try:
        alerts.put_item(
            Item={
                "patient_id": patient_id,
                "alert_type": alert_type,
                "status": "OPEN",
                "message": message,
                "created_at": int(time.time()),
            },
            ConditionExpression="attribute_not_exists(patient_id) OR #s = :resolved",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":resolved": "RESOLVED"},
        )
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False  # already open, do not duplicate
        raise


def lambda_handler(event, context):
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    if headers.get("x-api-key") != os.environ.get("API_KEY"):
        return respond(401, {"error": "unauthorized"})

    try:
        body = json.loads(event.get("body") or "{}")
        patient_id = str(body["patient_id"])
        level_ml = float(body["level_ml"])
        flow_ml_hr = float(body["flow_ml_hr"])
    except (KeyError, ValueError, TypeError):
        return respond(400, {"error": "need patient_id, level_ml, flow_ml_hr"})

    patient = patients.get_item(Key={"patient_id": patient_id}).get("Item")
    if not patient:
        return respond(404, {"error": f"unknown patient {patient_id}"})
    expected = float(patient.get("expected_rate_ml_hr", 0))

    # DynamoDB needs Decimal, not float
    readings.put_item(
        Item={
            "patient_id": patient_id,
            "ts": int(time.time() * 1000),
            "level_ml": Decimal(str(level_ml)),
            "flow_ml_hr": Decimal(str(flow_ml_hr)),
        }
    )

    new_alerts = []
    for alert_type, message in evaluate(level_ml, flow_ml_hr, expected):
        if raise_alert(patient_id, alert_type, message):
            new_alerts.append(alert_type)

    return respond(200, {"stored": True, "new_alerts": new_alerts})
