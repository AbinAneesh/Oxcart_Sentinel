
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "raw" / "unsw_nb15"

# Use the same COLUMNS and files lists
# from investigate_duplicates.py.

first_classification = {}

label_conflicts = set()
category_conflicts = set()

total_rows = 0

files = [
    "UNSW-NB15_1.csv",
    "UNSW-NB15_2.csv",
    "UNSW-NB15_3.csv",
    "UNSW-NB15_4.csv"
]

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
        total_rows += len(chunk)
        file_rows += len(chunk)

        # Hash only the 47 traffic-related columns
        traffic_hashes = pd.util.hash_pandas_object(
            chunk.iloc[:, :47],
            index=False
        )

        for row_hash, label, category in zip(
            traffic_hashes,
            chunk["label"],
            chunk["attack_cat"]
        ):
            row_hash = int(row_hash)

            label = int(label)

            if pd.isna(category):
                category = None
            else:
                category = str(category).strip().casefold()

            current_classification = (label, category)

            if row_hash not in first_classification:
                first_classification[row_hash] = current_classification

            else:
                original_label, original_category = (
                    first_classification[row_hash]
                )

                if label != original_label:
                    label_conflicts.add(row_hash)

                if category != original_category:
                    category_conflicts.add(row_hash)

    print(f"Rows processed: {file_rows:,}")


# Select all traffic hashes with category conflicts
conflict_categories = {}

for filename in files:
    path = DATA_DIR / filename

    for chunk in pd.read_csv(
        path,
        header=None,
        names=COLUMNS,
        chunksize=100_000,
        low_memory=False
    ):
        traffic_hashes = pd.util.hash_pandas_object(
            chunk.iloc[:, :47],
            index=False
        )

        mask = traffic_hashes.isin(category_conflicts)

        if mask.any():
            matches = chunk.loc[mask]

            for row_hash, category, label in zip(
                traffic_hashes[mask],
                matches["attack_cat"],
                matches["label"]
            ):
                category = (
                    "Missing"
                    if pd.isna(category)
                    else str(category).strip().casefold()
                )

                row_hash = int(row_hash)

                if row_hash not in conflict_categories:
                    conflict_categories[row_hash] = set()

                conflict_categories[row_hash].add(category)


# Count the different category combinations
from collections import Counter

combination_counts = Counter(
    tuple(sorted(categories))
    for categories in conflict_categories.values()
)

print("\nCATEGORY CONFLICT COMBINATIONS")

for combination, count in combination_counts.most_common():
    print(f"{combination}: {count:,} groups")

    
print("\n" + "=" * 55)
print("LABEL CONSISTENCY RESULTS")
print("=" * 55)

print(f"Total rows examined: {total_rows:,}")
print(f"Unique traffic hashes: {len(first_classification):,}")

print(
    f"Groups with conflicting binary labels: "
    f"{len(label_conflicts):,}"
)

print(
    f"Groups with conflicting attack categories: "
    f"{len(category_conflicts):,}"
)

print(
    f"Groups with either type of conflict: "
    f"{len(label_conflicts | category_conflicts):,}"
)
