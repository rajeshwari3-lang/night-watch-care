"""
Fake IV sensor. Sends one reading every 2 seconds.
Each tick represents 1 minute of bag time so demos are fast.

Usage (set the env vars first, never commit them):
    export API_URL="https://xxxx.lambda-url.ap-south-1.on.aws/"
    export API_KEY="your-secret"
    python simulator.py --patient bed12 --scenario low

Windows PowerShell:
    $env:API_URL="https://..."; $env:API_KEY="your-secret"

Scenarios:
    normal   steady drip, no alerts
    low      starts nearly empty, triggers LOW_FLUID then EMPTY
    blocked  flow drops to 0 after a few ticks, triggers FLOW_STOPPED
"""
import argparse
import json
import os
import time
import urllib.request

RATE = 100.0  # ml/hr expected rate


def send(url, key, patient, level, flow):
    payload = json.dumps(
        {"patient_id": patient, "level_ml": round(level, 1), "flow_ml_hr": flow}
    ).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "x-api-key": key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--patient", default="bed12")
    p.add_argument("--scenario", choices=["normal", "low", "blocked"], default="normal")
    p.add_argument("--ticks", type=int, default=40)
    args = p.parse_args()

    url, key = os.environ["API_URL"], os.environ["API_KEY"]
    level = {"normal": 500.0, "low": 40.0, "blocked": 400.0}[args.scenario]

    for tick in range(args.ticks):
        flow = RATE
        if args.scenario == "blocked" and tick >= 5:
            flow = 0.0
        level = max(0.0, level - flow / 60)  # 1 simulated minute per tick
        try:
            result = send(url, key, args.patient, level, flow)
        except Exception as e:
            result = f"error: {e}"
        print(f"tick {tick:02d} level={level:6.1f} ml flow={flow:5.1f} -> {result}")
        time.sleep(2)


if __name__ == "__main__":
    main()
