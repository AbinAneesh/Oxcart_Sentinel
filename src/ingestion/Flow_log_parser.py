
import pandas as pd
from pathlib import Path

RAW_FILE = Path("data/raw/vpc_flow_logs/vpc_flow_logs_full_week.csv")
OUTPUT_FILE = Path("data/processed/vpc_flow_logs_parsed.csv")

FIELDS = [
    "version", "account_id", "interface_id",
    "srcaddr", "dstaddr", "srcport", "dstport",
    "protocol", "packets", "bytes", "start", "end",
    "action", "log_status"
]

# Load the original export
raw = pd.read_csv(RAW_FILE)

# Split each Flow Log message into its 14 fields
parsed = raw["@message"].str.split(expand=True)

if parsed.shape[1] != 14:
    raise ValueError(
        f"Expected 14 fields, found {parsed.shape[1]}"
    )

parsed.columns = FIELDS

# Preserve CloudWatch's timestamp separately
parsed.insert(0, "cloudwatch_timestamp", raw["@timestamp"])

# Convert numeric fields
numeric_fields = [
    "version", "srcport", "dstport", "protocol",
    "packets", "bytes", "start", "end"
]

for field in numeric_fields:
    parsed[field] = pd.to_numeric(
        parsed[field], errors="coerce"
    )

# Convert timestamps
parsed["cloudwatch_timestamp"] = pd.to_datetime(
    parsed["cloudwatch_timestamp"], utc=True
)

parsed["start_time"] = pd.to_datetime(
    parsed["start"], unit="s", utc=True, errors="coerce"
)

parsed["end_time"] = pd.to_datetime(
    parsed["end"], unit="s", utc=True, errors="coerce"
)

# Save structured data
OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
parsed.to_csv(OUTPUT_FILE, index=False)

print("Parsed records:", len(parsed))
print("Output:", OUTPUT_FILE)

print("\nLog status:")
print(parsed["log_status"].value_counts().to_string())

print("\nAction:")
print(parsed["action"].value_counts().to_string())

print("\nTop interfaces:")
print(parsed["interface_id"].value_counts().to_string())

print("\nProtocol distribution (OK records only):")
print(
    parsed.loc[parsed["log_status"] == "OK", "protocol"]
    .value_counts(dropna=False)
    .to_string()
)

print("\nMissing values in parsed fields:")
print(parsed[FIELDS].isna().sum().to_string())
