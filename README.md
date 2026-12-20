# Night Watch Care

A night-time safety net for hospital wards. It alerts nurses and families when an IV bag runs low or the flow stops, and it speaks to patients about their medicines in their own language.

Built for **Winter Hacks** (WeMakeDevs x AWS) on AWS serverless services.

## The problem

At night, nobody watches an IV drip continuously. A bag can run empty or the line can kink and go unnoticed. Elderly and low-literacy patients also often do not know which medicine to take, when, or why.

## What is built

| Part | Status |
|---|---|
| IV ingest, alert rules, de-duplicated alerts | Working |
| Escalation: nurse and family notified by alert type (SNS email) | Working |
| Unit tests for escalation logic | Working |
| Simulated IV sensor | Working (simulation, no hardware) |
| Patient voice page: medicine explained aloud (English / Hindi / Kannada), alarm at dose time, repeated reminders, voice or button reply, family and nurse alerted if the dose is missed | Prototype (alarm works while the page is open) |

## Architecture

```mermaid
flowchart LR
    S["Simulated IV sensor"] -->|"HTTPS + API key"| I["Lambda: ingest"]
    I --> P[("Patients")]
    I --> R[("IVReadings")]
    I --> A[("Alerts")]
    A -->|"DynamoDB Stream"| E["Lambda: escalation"]
    E --> N["SNS: nurse topic"]
    E --> F["SNS: family topic"]
    PT["Patient page"] --> PL["Lambda: patient"]
    PL --> PO["Amazon Polly (voice)"]
    PL --> N
    PL --> F
```

AWS services: Lambda, DynamoDB (and Streams), SNS, Polly.

## Alert rules

| Alert | Fires when | Who is told |
|---|---|---|
| `EMPTY` | 5 ml or less remains | Nurse and family |
| `FLOW_STOPPED` | expected rate > 0 but flow < 1 ml/hr | Nurse and family |
| `LOW_FLUID` | bag empty within 15 minutes at current flow | Nurse only |

An open alert is stored once per patient and type, so nurses are not spammed.

## Try it

1. Create DynamoDB tables `Patients` (pk `patient_id`), `IVReadings` (pk `patient_id`, sk `ts` Number), `Alerts` (pk `patient_id`, sk `alert_type`, stream on with new and old images).
2. Deploy `lambda/lambda_function.py` (set `API_KEY`, enable a Function URL) and `lambda/escalation_function.py` (set `NURSE_TOPIC_ARN`, `FAMILY_TOPIC_ARN`, add the `Alerts` stream trigger).
3. Send a reading, either with `simulator/simulator.py` or the Lambda test event:

```json
{"headers": {"x-api-key": "YOUR_KEY"},
 "body": "{\"patient_id\": \"bed12\", \"level_ml\": 400, \"flow_ml_hr\": 0}"}
```

4. A `FLOW_STOPPED` alert appears in `Alerts`, and the nurse and family topics receive a message.

Secrets live in environment variables only and are never committed.

## Honest limits

- The IV sensor is **simulated**. A real version needs a drip sensor or load cell.
- Alerts are delivered by **email** through SNS. SMS is supported by SNS, but the account's SMS spending threshold needs AWS Support approval, so SMS is not enabled in this demo.
- Medicine text in the patient page is **demo data**. In real use it must come only from a prescription entered or confirmed by a doctor or nurse, never from AI memory.
- This is a prototype, not a medical device.

## Roadmap

- [ ] Supervisor escalation if the nurse does not acknowledge (Step Functions)
- [ ] Nurse dashboard with acknowledge button
- [ ] Prescription upload (Textract) with nurse confirmation
- [ ] More languages through Amazon Translate, scheduled reminders through EventBridge
- [ ] Family circle and caregiver streaks
