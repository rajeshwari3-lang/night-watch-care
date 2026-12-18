# Night Watch Care

A care companion with two sides:

1. **Ward side** - IV monitoring, alerts and escalation for nurses.
2. **Patient and family side** - voice-first medicine explanations in the local language, reminders, and a simple understanding check. The family or attendant is the real user.

## Architecture (ward side, built)

```
IV sensor / simulator --HTTPS POST (x-api-key)--> Lambda Function URL
                                                      |
                                  +-------------------+-------------------+
                                  v                   v                   v
                              Patients            IVReadings            Alerts
                           (pk patient_id)   (pk patient_id, sk ts)  (pk patient_id,
                                                                       sk alert_type)
```

- `lambda/lambda_function.py` - ingest function (Python 3.12). Authenticates with a shared API key, stores each reading, evaluates alert rules, and writes each alert only once using a DynamoDB conditional write.
- `simulator/simulator.py` - fake IV sensor with `normal`, `low` and `blocked` scenarios. One tick = 1 simulated minute, sent every 2 seconds.

### Alert rules

| Alert | Fires when |
|---|---|
| `EMPTY` | 5 ml or less remains |
| `FLOW_STOPPED` | expected rate > 0 but flow < 1 ml/hr |
| `LOW_FLUID` | bag will be empty within 15 minutes at the current flow |

## Setup

1. Create three DynamoDB tables: `Patients` (pk `patient_id`), `IVReadings` (pk `patient_id`, sk `ts` Number), `Alerts` (pk `patient_id`, sk `alert_type`).
2. Add a patient item, e.g. `{ "patient_id": "bed12", "expected_rate_ml_hr": 100 }`.
3. Create a Lambda (Python 3.12) from `lambda/lambda_function.py`. Give its role read/write on the three tables. Set env var `API_KEY`. Enable a Function URL.
4. Run the simulator:

```bash
export API_URL="https://xxxx.lambda-url.<region>.on.aws/"
export API_KEY="your-secret"
python simulator/simulator.py --patient bed12 --scenario low
```

Windows PowerShell: `$env:API_URL="https://..."; $env:API_KEY="your-secret"`

Never commit the API key or URL. They live in environment variables only.

## Patient and family side (design)

See [docs/design.md](docs/design.md). In short: no quizzes for patients. A voice-first flow, one big "I took it" button, one big "Call nurse" button, tablet pictures, local-language audio with a repeat button, and automatic escalation to the family or nurse when a dose is missed or the patient does not respond. Streaks and a short "what to watch for" check live in the caregiver view only.

## Roadmap

- [x] IV ingest, alert rules, deduplicated alerts
- [x] Simulator
- [ ] Alert escalation to nurse and family (SNS)
- [ ] Nurse dashboard
- [ ] Patient voice flow (Polly, Translate)
- [ ] Family circle and caregiver view
- [ ] Short animated explainer: "what this drip does"
