
import pandas as pd
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "vpc_flow_logs_parsed.csv"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "vpc_flow_logs_clean.csv"
)

# Load parsed data
df = pd.read_csv(INPUT_FILE)

print(f"Original records: {len(df)}")

# Keep only successfully recorded flows
clean_df = df[df["log_status"] == "OK"].copy()

# Remove records without essential flow information
essential_columns = [
    "interface_id",
    "srcaddr",
    "dstaddr",
    "protocol",
    "packets",
    "bytes",
    "start",
    "end",
    "action"
]

clean_df = clean_df.dropna(subset=essential_columns)

# Convert numeric columns
numeric_columns = [
    "srcport",
    "dstport",
    "protocol",
    "packets",
    "bytes",
    "start",
    "end"
]

for column in numeric_columns:
    clean_df[column] = pd.to_numeric(
        clean_df[column],
        errors="coerce"
    )

# Remove records with invalid numeric values
clean_df = clean_df.dropna(subset=numeric_columns)

# Save cleaned dataset
clean_df.to_csv(OUTPUT_FILE, index=False)

print(f"Clean records: {len(clean_df)}")
print(f"Removed records: {len(df) - len(clean_df)}")
print(f"Saved to: {OUTPUT_FILE}")
