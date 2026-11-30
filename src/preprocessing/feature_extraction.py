import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "vpc_flow_logs_clean.csv"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "vpc_flow_features.csv"
)

# Map AWS network interfaces to their respective hosts.
HOST_MAPPING = {
    "eni-0108d6c426921eb35": "bastion",
    "eni-085b9dea5ba9790e7": "wazuh",
    "eni-0f1f12c332350290b": "app_server"
}

HOST_IP_MAPPING = {
    "eni-0108d6c426921eb35": "10.0.2.242",
    "eni-085b9dea5ba9790e7": "10.0.1.110",
    "eni-0f1f12c332350290b": "10.0.1.88"
}

df = pd.read_csv(INPUT_FILE)

# Use the actual traffic start time, not CloudWatch ingestion time.
df["start_time"] = pd.to_datetime(
    df["start"],
    unit="s",
    utc=True
)

df["end_time"] = pd.to_datetime(
    df["end"],
    unit="s",
    utc=True
)

# Calculate flow duration in seconds.
df["flow_duration"] = (
    df["end"] - df["start"]
).clip(lower=0)

# Create one-minute windows per network interface.
df["time_window"] = df["start_time"].dt.floor("min")

# Map each flow to its machine's private IP.
df["host_ip"] = df["interface_id"].map(HOST_IP_MAPPING)

# Determine traffic direction relative to the machine.
df["direction"] = "other"

df.loc[
    df["dstaddr"] == df["host_ip"],
    "direction"
] = "inbound"

df.loc[
    df["srcaddr"] == df["host_ip"],
    "direction"
] = "outbound"

# Aggregate individual flows into behavioural features.
features = (
    df.groupby(["interface_id", "time_window"])
    .agg(
        # General traffic volume
        flow_count=("interface_id", "size"),
        total_packets=("packets", "sum"),
        total_bytes=("bytes", "sum"),

        # Destination diversity
        unique_destinations=("dstaddr", "nunique"),
        unique_dst_ports=("dstport", "nunique"),

        # Traffic decisions
        rejected_flows=("action", lambda x: (x == "REJECT").sum()),
        accepted_flows=("action", lambda x: (x == "ACCEPT").sum()),

        # Protocol distribution
        tcp_flows=("protocol", lambda x: (x == 6).sum()),
        udp_flows=("protocol", lambda x: (x == 17).sum()),

        # Traffic direction
        inbound_flows=("direction", lambda x: (x == "inbound").sum()),
        outbound_flows=("direction", lambda x: (x == "outbound").sum()),
        other_flows=("direction", lambda x: (x == "other").sum()),

        # Directional traffic volume
        inbound_bytes=(
            "bytes",
            lambda x: x[df.loc[x.index, "direction"] == "inbound"].sum()
        ),
        outbound_bytes=(
            "bytes",
            lambda x: x[df.loc[x.index, "direction"] == "outbound"].sum()
        ),

        # Directional rejected traffic
        inbound_rejected=(
            "action",
            lambda x: (
                (x == "REJECT") &
                (df.loc[x.index, "direction"] == "inbound")
            ).sum()
        ),
        outbound_rejected=(
            "action",
            lambda x: (
                (x == "REJECT") &
                (df.loc[x.index, "direction"] == "outbound")
            ).sum()
        ),

        # Flow duration (retained temporarily for analysis)
        avg_flow_duration=("flow_duration", "mean")
    )
    .reset_index()
)

# Add human-readable host identities.
features["host_role"] = features["interface_id"].map(HOST_MAPPING)

# Check for unmapped interfaces.
if features["host_role"].isna().any():
    unknown = features.loc[
        features["host_role"].isna(),
        "interface_id"
    ].unique()

    raise ValueError(f"Unmapped interfaces found: {unknown}")
# Save extracted features.
features.to_csv(OUTPUT_FILE, index=False)

print(f"Original flow records: {len(df)}")
print(f"Feature rows generated: {len(features)}")
print("\nFeature preview:")
print(features.head(10).to_string(index=False))

print(f"\nSaved to: {OUTPUT_FILE}")
