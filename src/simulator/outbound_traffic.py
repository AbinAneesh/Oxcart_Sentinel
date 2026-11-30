
import csv
import random
import time
import urllib.request
import urllib.error
import socket
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

OUTPUT = Path("outbound_ground_truth.csv")

ENDPOINTS = [
    "https://example.com/",
    "https://httpbin.org/get",
    "https://www.cloudflare.com/cdn-cgi/trace",
    "https://httpbin.org/bytes/262144",
]

records = []


def make_request(url, scenario, label):
    parsed = urlparse(url)
    start = time.perf_counter()

    status = None
    response_bytes = 0
    error = ""

    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "OxCart-Sentinel-Test/1.0",
                     "Connection": "close"}
        )

        with urllib.request.urlopen(request, timeout=20) as response:
            status = response.status
            body = response.read()
            response_bytes = len(body)

    except Exception as exc:
        error = str(exc)

    duration_ms = round((time.perf_counter() - start) * 1000, 2)

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "scenario": scenario,
        "label": label,
        "target_host": parsed.hostname,
        "target_path": parsed.path,
        "status_code": status,
        "response_bytes": response_bytes,
        "duration_ms": duration_ms,
        "error": error,
    }

    records.append(record)

    print(
        f"[{scenario}] {parsed.hostname} | "
        f"status={status} | bytes={response_bytes} | "
        f"{duration_ms}ms"
    )


def normal_outbound():
    print("\n--- NORMAL OUTBOUND ---")

    for _ in range(5):
        make_request(
            random.choice(ENDPOINTS[:3]),
            "normal_outbound",
            "normal"
        )
        time.sleep(random.uniform(8, 12))


def connection_burst():
    print("\n--- CONNECTION BURST ---")

    for _ in range(12):
        make_request(
            "https://httpbin.org/get",
            "connection_burst",
            "unusual"
        )
        time.sleep(1)


def destination_diversity():
    print("\n--- DESTINATION DIVERSITY ---")

    for url in ENDPOINTS[:3]:
        make_request(url, "destination_diversity", "unusual")
        time.sleep(2)


def large_download():
    print("\n--- LARGE DOWNLOAD ---")

    make_request(
        "https://httpbin.org/bytes/262144",
        "large_download",
        "unusual"
    )


def save_results():
    if not records:
        return

    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    print(f"\nSaved {len(records)} records to {OUTPUT.resolve()}")


if __name__ == "__main__":
    print("OxCart Sentinel - Outbound Traffic Simulator")
    print("Traffic will originate from this machine.")

    try:
        normal_outbound()
        connection_burst()
        destination_diversity()
        large_download()
    finally:
        save_results()

    print("\nSimulation complete.")
