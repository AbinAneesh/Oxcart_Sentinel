import argparse
import csv
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path


def generate_failed_logins(target, count, interval):
    ssh = shutil.which("ssh")

    if not ssh:
        raise RuntimeError("Windows OpenSSH client was not found.")

    output = Path("data/simulator/ssh_attempts.csv")
    output.parent.mkdir(parents=True, exist_ok=True)

    username = "sentinel_invalid_user"
    file_exists = output.exists()

    with output.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        if not file_exists:
            writer.writerow([
                "timestamp",
                "scenario",
                "label",
                "target",
                "username",
                "exit_code",
                "result"
            ])

        for number in range(count):
            timestamp = datetime.now(timezone.utc).isoformat()

            command = [
                ssh,
                "-o", "BatchMode=yes",
                "-o", "PreferredAuthentications=publickey",
                "-o", "PasswordAuthentication=no",
                "-o", "KbdInteractiveAuthentication=no",
                "-o", "ConnectTimeout=5",
                "-o", "ConnectionAttempts=1",
                "-o", "StrictHostKeyChecking=accept-new",
                f"{username}@{target}",
                "exit"
            ]

            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=10
                )

                exit_code = result.returncode
                message = (
                    result.stderr.strip() or result.stdout.strip()
                )[:300]

            except subprocess.TimeoutExpired:
                exit_code = None
                message = "Connection timed out"

            writer.writerow([
                timestamp,
                "failed_ssh_logins",
                "unusual",
                target,
                username,
                exit_code,
                message
            ])

            file.flush()

            print(
                f"[{number + 1}/{count}] "
                f"SSH exit code: {exit_code} | {message}"
            )

            if number < count - 1:
                time.sleep(interval)

    print(f"\nFinished. Results saved to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="OxCart Sentinel failed SSH login simulator"
    )

    parser.add_argument("--target", required=True)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--interval", type=float, default=3)

    args = parser.parse_args()

    if not 1 <= args.count <= 10:
        parser.error("Count must be between 1 and 10")

    if not 2 <= args.interval <= 10:
        parser.error("Interval must be between 2 and 10 seconds")

    generate_failed_logins(
        args.target,
        args.count,
        args.interval
    )