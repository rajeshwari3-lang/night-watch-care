"""
Night Watch Care - escalation Lambda (Python 3.12)

Triggered by the DynamoDB Stream of the Alerts table. When an alert becomes
OPEN (a brand new alert, or one re-opened after being RESOLVED) it sends:

    LOW_FLUID     -> nurse only        (there is still time to act)
    FLOW_STOPPED  -> nurse + family
    EMPTY         -> nurse + family

Env vars:  NURSE_TOPIC_ARN    SNS topic the ward staff subscribe to
           FAMILY_TOPIC_ARN   default SNS topic for relatives
Optional:  a Patients item may carry its own "family_topic_arn", which
           overrides FAMILY_TOPIC_ARN for that patient.
"""
import logging
import os

import boto3
from boto3.dynamodb.types import TypeDeserializer

log = logging.getLogger()
log.setLevel(logging.INFO)

sns = boto3.client("sns")
dynamodb = boto3.resource("dynamodb")
patients = dynamodb.Table("Patients")
_deserializer = TypeDeserializer()

NOTIFY_FAMILY = {"EMPTY", "FLOW_STOPPED"}


def plain(image):
    """Convert a DynamoDB Stream image ({'S': 'x'} style) to a normal dict."""
    return {k: _deserializer.deserialize(v) for k, v in (image or {}).items()}


def newly_open_alert(record):
    """Return the alert dict if this stream record opened an alert, else None."""
    if record.get("eventName") not in ("INSERT", "MODIFY"):
        return None
    data = record.get("dynamodb", {})
    new, old = plain(data.get("NewImage")), plain(data.get("OldImage"))
    if new.get("status") == "OPEN" and old.get("status") != "OPEN":
        return new
    return None


def publish(topic_arn, subject, message):
    """Send one SNS message. Returns True on success."""
    if not topic_arn:
        log.warning("No topic configured, skipping: %s", subject)
        return False
    try:
        sns.publish(TopicArn=topic_arn, Subject=subject[:100], Message=message)
        return True
    except Exception:
        log.exception("SNS publish failed: %s", subject)
        return False


def lambda_handler(event, context):
    sent, failed = 0, 0

    for record in event.get("Records", []):
        alert = newly_open_alert(record)
        if not alert:
            continue

        patient_id = alert["patient_id"]
        alert_type = alert["alert_type"]
        patient = patients.get_item(Key={"patient_id": patient_id}).get("Item") or {}
        who = patient.get("name") or patient_id
        bed = patient.get("bed")
        where = f"{who} (bed {bed})" if bed else who

        subject = f"Night Watch Care: {alert_type} - {where}"
        nurse_msg = (
            f"ALERT for {where}\n"
            f"{alert.get('message', alert_type)}\n"
            f"Type: {alert_type}\n"
            "Please check the patient now."
        )
        family_msg = (
            f"Update on {who}: {alert.get('message', alert_type)}.\n"
            "A nurse has been alerted and is being asked to check."
        )

        targets = [(os.environ.get("NURSE_TOPIC_ARN"), nurse_msg)]
        if alert_type in NOTIFY_FAMILY:
            family_topic = patient.get("family_topic_arn") or os.environ.get(
                "FAMILY_TOPIC_ARN"
            )
            targets.append((family_topic, family_msg))

        for topic_arn, message in targets:
            if publish(topic_arn, subject, message):
                sent += 1
            else:
                failed += 1

    log.info("escalation done: sent=%d failed=%d", sent, failed)
    if failed:
        # Raising makes the stream retry the batch (set BatchSize 1 to keep
        # a retry from re-sending messages that already went out).
        raise RuntimeError(f"{failed} notification(s) failed")
    return {"sent": sent}
