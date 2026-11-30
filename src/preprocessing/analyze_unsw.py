
import pandas as pd
import numpy as np
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "raw" / "unsw_nb15"

COLUMNS = [
    "srcip", "sport", "dstip", "dsport", "proto",
    "state", "dur", "sbytes", "dbytes", "sttl",
    "dttl", "sloss", "dloss", "service", "Sload",
    "Dload", "Spkts", "Dpkts", "swin", "dwin",
    "stcpb", "dtcpb", "smeansz", "dmeansz",
    "trans_depth", "res_bdy_len", "Sjit", "Djit",
    "Stime", "Ltime", "Sintpkt", "Dintpkt",
    "tcprtt", "synack", "ackdat", "is_sm_ips_ports",
    "ct_state_ttl", "ct_flw_http_mthd", "is_ftp_login",
    "ct_ftp_cmd", "ct_srv_src", "ct_srv_dst",
    "ct_dst_ltm", "ct_src_ltm", "ct_src_dport_ltm",
    "ct_dst_sport_ltm", "ct_dst_src_ltm",
    "attack_cat", "label"
]

files = [
    "UNSW-NB15_1.csv",
    "UNSW-NB15_2.csv",
    "UNSW-NB15_3.csv",
    "UNSW-NB15_4.csv"
]

# Dataset totals
total_rows = 0
label_counts = pd.Series(dtype="int64")
attack_counts = pd.Series(dtype="int64")

# Missing values
missing_counts = pd.Series(0, index=COLUMNS, dtype="int64")

# Data types observed across chunks
observed_dtypes = {col: set() for col in COLUMNS}

# Unique values for selected categorical columns
categorical_columns = [
    "proto", "state", "service", "attack_cat"
]
unique_values = {col: set() for col in categorical_columns}

# Numerical statistics
numeric_columns = [
    "dur", "sbytes", "dbytes", "sttl", "dttl",
    "sloss", "dloss", "Sload", "Dload",
    "Spkts", "Dpkts", "smeansz", "dmeansz",
    "Sintpkt", "Dintpkt", "ct_dst_ltm",
    "ct_src_ltm", "label"
]

numeric_stats = {
    col: {
        "count": 0,
        "sum": 0.0,
        "sum_sq": 0.0,
        "min": np.inf,
        "max": -np.inf
    }
    for col in numeric_columns
}

for filename in files:
    path = DATA_DIR / filename
    print(f"\nProcessing {filename}...")

    file_rows = 0

    for chunk in pd.read_csv(
        path,
        header=None,
        names=COLUMNS,
        chunksize=100_000,
        low_memory=False
    ):
        file_rows += len(chunk)

        # 1. Label distribution
        labels = chunk["label"].value_counts()
        label_counts = label_counts.add(labels, fill_value=0)

        # 2. Attack category distribution
        attacks = (
            chunk["attack_cat"]
            .astype("string")
            .str.strip()
            .fillna("Missing")
            .value_counts()
        )

        attack_counts = attack_counts.add(attacks, fill_value=0)

        # 3. Missing values
        missing_counts += chunk.isna().sum()

        # 4. Data types
        for col in COLUMNS:
            observed_dtypes[col].add(str(chunk[col].dtype))

        # 5. Unique categorical values
        for col in categorical_columns:
            values = (
                chunk[col]
                .dropna()
                .astype(str)
                .str.strip()
                .unique()
            )
            unique_values[col].update(values)

        # 6. Numerical statistics
        for col in numeric_columns:
            values = pd.to_numeric(
                chunk[col], errors="coerce"
            ).dropna()

            if len(values) == 0:
                continue

            stats = numeric_stats[col]

            stats["count"] += len(values)
            stats["sum"] += values.sum()
            stats["sum_sq"] += (values ** 2).sum()
            stats["min"] = min(stats["min"], values.min())
            stats["max"] = max(stats["max"], values.max())

    total_rows += file_rows
    print(f"Rows processed: {file_rows:,}")


   
# ==================================================
# RESULTS
# ==================================================

print("\n" + "=" * 60)
print("FULL DATASET SUMMARY")
print("=" * 60)

print(f"Total records: {total_rows:,}")

print("\nLABEL DISTRIBUTION")
print(label_counts.astype(int))

print("\nATTACK CATEGORY DISTRIBUTION")
print(attack_counts.astype(int))


print("\n" + "=" * 60)
print("MISSING VALUES")
print("=" * 60)

missing_report = missing_counts.sort_values(ascending=False)
print(missing_report[missing_report > 0])

print("\n" + "=" * 60)
print("DATA TYPES")
print("=" * 60)

for col, dtypes in observed_dtypes.items():
    print(f"{col}: {', '.join(sorted(dtypes))}")


print("\n" + "=" * 60)
print("UNIQUE CATEGORICAL VALUES")
print("=" * 60)

for col, values in unique_values.items():
    print(f"\n{col} ({len(values)} unique values):")
    print(sorted(values)[:50])

    if len(values) > 50:
        print("Showing first 50 only.")


print("\n" + "=" * 60)
print("NUMERICAL STATISTICS")
print("=" * 60)

for col, stats in numeric_stats.items():
    count = stats["count"]

    if count == 0:
        print(f"\n{col}: No valid numerical values")
        continue

    mean = stats["sum"] / count
    variance = max(
        0,
        (stats["sum_sq"] / count) - mean ** 2
    )
    std = np.sqrt(variance)

    print(f"\n{col}")
    print(f"  Count: {count:,}")
    print(f"  Mean: {mean:.4f}")
    print(f"  Std: {std:.4f}")
    print(f"  Min: {stats['min']}")
    print(f"  Max: {stats['max']}")


print("\n" + "=" * 60)
print("CONSTANT FEATURE CHECK")
print("=" * 60)

for col in numeric_columns:
    stats = numeric_stats[col]

    if stats["count"] > 0 and stats["min"] == stats["max"]:
        print(f"{col}: CONSTANT ({stats['min']})")

print("\nInspection complete.")
