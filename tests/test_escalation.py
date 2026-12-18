"""Run with:  python -m unittest tests.test_escalation -v   (no AWS needed)"""
import os
import sys
import unittest
from unittest.mock import MagicMock

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ["NURSE_TOPIC_ARN"] = "arn:nurse"
os.environ["FAMILY_TOPIC_ARN"] = "arn:family"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lambda"))

import escalation_function as esc  # noqa: E402


def record(event_name, new_status, old_status=None, alert_type="EMPTY"):
    def image(status):
        return {
            "patient_id": {"S": "bed12"},
            "alert_type": {"S": alert_type},
            "status": {"S": status},
            "message": {"S": "IV bag almost empty (3 ml left)"},
        }

    data = {"NewImage": image(new_status)}
    if old_status:
        data["OldImage"] = image(old_status)
    return {"eventName": event_name, "dynamodb": data}


class EscalationTests(unittest.TestCase):
    def setUp(self):
        esc.sns = MagicMock()
        esc.patients = MagicMock()
        esc.patients.get_item.return_value = {
            "Item": {"patient_id": "bed12", "name": "Mr Rao", "bed": "12"}
        }

    def topics(self):
        return [c.kwargs["TopicArn"] for c in esc.sns.publish.call_args_list]

    def test_empty_alerts_nurse_and_family(self):
        esc.lambda_handler({"Records": [record("INSERT", "OPEN")]}, None)
        self.assertEqual(self.topics(), ["arn:nurse", "arn:family"])

    def test_low_fluid_alerts_nurse_only(self):
        r = record("INSERT", "OPEN", alert_type="LOW_FLUID")
        esc.lambda_handler({"Records": [r]}, None)
        self.assertEqual(self.topics(), ["arn:nurse"])

    def test_reopened_alert_notifies(self):
        r = record("MODIFY", "OPEN", old_status="RESOLVED")
        esc.lambda_handler({"Records": [r]}, None)
        self.assertEqual(len(self.topics()), 2)

    def test_resolved_and_unchanged_are_ignored(self):
        recs = [
            record("MODIFY", "RESOLVED", old_status="OPEN"),
            record("MODIFY", "OPEN", old_status="OPEN"),
            record("REMOVE", "OPEN"),
        ]
        esc.lambda_handler({"Records": recs}, None)
        esc.sns.publish.assert_not_called()

    def test_patient_family_topic_overrides_default(self):
        esc.patients.get_item.return_value = {
            "Item": {"patient_id": "bed12", "family_topic_arn": "arn:rao-family"}
        }
        esc.lambda_handler({"Records": [record("INSERT", "OPEN")]}, None)
        self.assertEqual(self.topics(), ["arn:nurse", "arn:rao-family"])

    def test_publish_failure_raises_for_retry(self):
        esc.sns.publish.side_effect = Exception("boom")
        with self.assertRaises(RuntimeError):
            esc.lambda_handler({"Records": [record("INSERT", "OPEN")]}, None)


if __name__ == "__main__":
    unittest.main()
