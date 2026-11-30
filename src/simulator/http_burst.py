
import argparse
import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import requests


def generate_http_burst(target, count, interval):
    output = Path("data/simulator/ground_truth.csv")
    output.parent.mkdir(parents=True, exist_ok=True)

    file_exists = output.exists()

    with output.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        if not file_exists:
            writer.writerow([
                "timestamp",
                "scenario",
                "label",
                "target",
                "status_code",
                "response_time_ms",
                "response_bytes"
            ])

        print(f"Starting HTTP burst: {count} requests")
        print(f"Target: {target}")

        for number in range(count):
            timestamp = datetime.now(timezone.utc).isoformat()
            status_code = None
            response_time = None
            response_bytes = None

            try:
                start = time.perf_counter()

                response = requests.get(
                    target,
                    timeout=5,
                    headers={
                        "User-Agent": "OxCart-Sentinel-Simulator/1.0"
                    }
                )

                response_time = round(
                    (time.perf_counter() - start) * 1000, 2
                )
                status_code = response.status_code
                response_bytes = len(response.content)

                print(
                    f"[{number + 1}/{count}] "
                    f"HTTP {status_code} | {response_time} ms"
                )

            except requests.RequestException as error:
                print(f"[{number + 1}/{count}] Failed: {error}")

            writer.writerow([
                timestamp,
                "http_burst",
                "unusual",
                target,
                status_code,
                response_time,
                response_bytes
            ])

            file.flush()

            if number < count - 1:
                time.sleep(interval)

    print(f"\nFinished. Records saved to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="OxCart Sentinel HTTP burst generator"
    )

    parser.add_argument("--target", required=True)
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--interval", type=float, default=0.2)

    args = parser.parse_args()

    if not args.target.startswith(("http://", "https://")):
        parser.error("Target must start with http:// or https://")

    if not 1 <= args.count <= 100:
        parser.error("Count must be between 1 and 100")

    if not 0.1 <= args.interval <= 5:
        parser.error("Interval must be between 0.1 and 5 seconds")

    generate_http_burst(args.target, args.count, args.interval)
