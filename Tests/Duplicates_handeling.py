import pandas as pd
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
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

# Store the frequency of every unique row hash
hash_counts = {}

total_rows = 0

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
        total_rows += len(chunk)

        # Generate a hash for every complete row
        row_hashes = pd.util.hash_pandas_object(
            chunk,
            index=False
        )

        # Count occurrences across all chunks and files
        for row_hash in row_hashes:
            hash_value = int(row_hash)
            hash_counts[hash_value] = (
                hash_counts.get(hash_value, 0) + 1
            )

    print(f"Rows processed: {file_rows:,}")


# ==================================================
# DUPLICATE FREQUENCY SUMMARY
# ==================================================

frequency_distribution = Counter(hash_counts.values())

unique_groups = len(hash_counts)

repeated_groups = sum(
    count > 1 for count in hash_counts.values()
)

repeated_occurrences = sum(
    count - 1 for count in hash_counts.values()
)

print("\n" + "=" * 60)
print("DUPLICATE FREQUENCY SUMMARY")
print("=" * 60)

print(f"Total rows processed: {total_rows:,}")
print(f"Unique record groups: {unique_groups:,}")
print(f"Groups appearing more than once: {repeated_groups:,}")
print(f"Total repeated occurrences: {repeated_occurrences:,}")

print("\nOccurrences per record:")

for occurrences, groups in sorted(frequency_distribution.items()):
    print(f"{occurrences} occurrence(s): {groups:,} groups")


# ==================================================
# MOST FREQUENTLY REPEATED RECORDS
# ==================================================

top_hashes = sorted(
    hash_counts.items(),
    key=lambda item: item[1],
    reverse=True
)[:10]

print("\n" + "=" * 60)
print("TOP 10 MOST FREQUENT RECORDS")
print("=" * 60)

for row_hash, occurrences in top_hashes:
    print(f"\nHash: {row_hash}")
    print(f"Occurrences: {occurrences}")

top_hash_set = {row_hash for row_hash, count in top_hashes}

matching_rows = []

for filename in files:
    path = DATA_DIR / filename

    for chunk in pd.read_csv(
        path,
        header=None,
        names=COLUMNS,
        chunksize=100_000,
        low_memory=False
    ):
        row_hashes = pd.util.hash_pandas_object(
            chunk,
            index=False
        )

        mask = row_hashes.isin(top_hash_set)

        if mask.any():
            matches = chunk.loc[mask].copy()
            matches.insert(0, "row_hash", row_hashes[mask].values)
            matches.insert(1, "source_file", filename)
            matching_rows.append(matches)


top_records = pd.concat(matching_rows, ignore_index=True)

# Display one copy of each record
unique_top_records = top_records.drop_duplicates(
    subset=COLUMNS
)


print("\nTOP 10 RECORD DETAILS")
print(unique_top_records.to_string(index=False))

print("\nOCCURRENCES BY SOURCE FILE")

distribution = (
    top_records
    .groupby(["row_hash", "source_file"])
    .size()
    .unstack(fill_value=0)
)

print(distribution.to_string())

print("\nDuplicate investigation complete.")
