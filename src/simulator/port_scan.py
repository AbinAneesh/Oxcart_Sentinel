
import argparse
import csv
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


PORTS = "22,80,443,3306,3389,8080,8443"


def run_port_scan(target):
    nmap = shutil.which("nmap")

    if not nmap:
        raise RuntimeError("Nmap was not found. Install Nmap first.")

    command = [
        nmap,
        "--unprivileged",
        "-sT",
        "-Pn",
        "-n",
        "-T2",
        "--max-retries", "1",
        "--scan-delay", "300ms",
        "--host-timeout", "60s",
        "-p", PORTS,
        "-oX", "-",
        target
    ]

    print(f"Scanning {target}")
    print(f"Selected ports: {PORTS}")

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=90
    )

    if result.returncode != 0:
        raise RuntimeError(result.stderr or "Nmap scan failed")

    root = ET.fromstring(result.stdout)
    output = Path("data/simulator/port_scan.csv")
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
                "port",
                "protocol",
                "state",
                "service"
            ])

        timestamp = datetime.now(timezone.utc).isoformat()

        for host in root.findall("host"):
            for port in host.findall(".//port"):
                state_element = port.find("state")
                service_element = port.find("service")

                state = (
                    state_element.get("state")
                    if state_element is not None else "unknown"
                )

                service = (
                    service_element.get("name")
                    if service_element is not None else "unknown"
                )

                port_number = port.get("portid")
                protocol = port.get("protocol")

                writer.writerow([
                    timestamp,
                    "port_scan",
                    "unusual",
                    target,
                    port_number,
                    protocol,
                    state,
                    service
                ])

                print(
                    f"Port {port_number}/{protocol}: "
                    f"{state} ({service})"
                )

    print(f"\nResults saved to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="OxCart Sentinel controlled port scanner"
    )

    parser.add_argument("--target", required=True)
    args = parser.parse_args()

    run_port_scan(args.target)
