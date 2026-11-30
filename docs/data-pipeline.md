# AWS VPC Flow Log Data Pipeline

This is one of the completed parts of the project. It turns raw VPC Flow Log
exports into a per-host, per-minute feature table that could eventually feed an
AWS-compatible anomaly model.

> Everything in this document was checked against the scripts and the data they
> produce.

```mermaid
flowchart LR
    CW[("CloudWatch Logs<br/>/oxcart/vpc-flow-logs")] -- "Logs Insights export (manual)" --> RAW["vpc_flow_logs_full_week.csv<br/>9,458 rows · @timestamp, @message"]
    RAW --> S1["1 · Flow_log_parser.py"]
    S1 --> PARSED["vpc_flow_logs_parsed.csv<br/>9,458 rows · 14 fields + timestamps"]
    PARSED --> S2["2 · clean_flow_logs.py<br/>keep log_status == OK"]
    S2 --> CLEAN["vpc_flow_logs_clean.csv<br/>2,223 rows"]
    CLEAN --> S3["3 · feature_extraction.py<br/>1-min window × interface"]
    S3 --> FEAT["vpc_flow_features.csv<br/>96 rows"]
```

## 1. Raw data

`data/raw/vpc_flow_logs/vpc_flow_logs_full_week.csv` is a CloudWatch Logs
Insights export with two columns, `@timestamp` and `@message`. Each message is
a space-separated record in the default (version 2) format:

| # | Field | | # | Field |
|---|---|---|---|---|
| 1 | `version` | | 8 | `protocol` |
| 2 | `account-id` | | 9 | `packets` |
| 3 | `interface-id` | | 10 | `bytes` |
| 4 | `srcaddr` | | 11 | `start` (Unix s) |
| 5 | `dstaddr` | | 12 | `end` (Unix s) |
| 6 | `srcport` | | 13 | `action` (ACCEPT/REJECT) |
| 7 | `dstport` | | 14 | `log-status` |

The raw file contains the AWS account ID and third-party source IPs, which is
why it is not committed.

## 2. Stage 1 — parse (`src/ingestion/Flow_log_parser.py`)

- Splits `@message` into the 14 named fields (and **fails loudly** if a row does not have exactly 14).
- Keeps CloudWatch's timestamp separately as `cloudwatch_timestamp`.
- Converts numeric fields (`errors="coerce"`, so `-` placeholders become `NaN`) and derives `start_time` / `end_time` from the Unix timestamps.
- Prints diagnostics: log-status, action, interface and protocol distributions, and missing values.

Run from the repository root — this script uses **root-relative paths**.

## 3. Stage 2 — clean (`src/preprocessing/clean_flow_logs.py`)

- Keeps only `log_status == "OK"`.
- Drops rows missing essential fields (interface, addresses, protocol, packets, bytes, start, end, action) or with invalid numerics.
- Result: 9,458 → **2,223** rows (7,235 removed = 7,228 `NODATA` + 7 `SKIPDATA`; no further `OK` rows were lost).

The raw and parsed files are retained untouched; cleaning only produces a new file.

## 4. Stage 3 — features (`src/preprocessing/feature_extraction.py`)

Flows are grouped by **(network interface, one-minute window)**. The window is
taken from the flow's `start` timestamp — the real traffic time — rather than
CloudWatch's ingestion time. Traffic *direction* is inferred by comparing each
flow's addresses with the private IP of the interface's host: destination =
host → `inbound`; source = host → `outbound`; neither → `other`.

| Feature | Definition |
|---|---|
| `flow_count` | Number of flow records in the window |
| `total_packets`, `total_bytes` | Sums over those flows |
| `unique_destinations` | Distinct `dstaddr` values |
| `unique_dst_ports` | Distinct `dstport` values |
| `accepted_flows`, `rejected_flows` | Count by `action` |
| `tcp_flows`, `udp_flows` | Count of protocol 6 / 17 (ICMP and GRE are not counted separately) |
| `inbound_flows`, `outbound_flows`, `other_flows` | Count by inferred direction |
| `inbound_bytes`, `outbound_bytes` | Bytes by direction |
| `inbound_rejected`, `outbound_rejected` | Rejected flows by direction |
| `avg_flow_duration` | Mean of `end − start` in seconds (**unvalidated**, see §6) |
| `host_role` | `bastion`, `wazuh` or `app_server` (from interface mapping) |

Two diversity features — *unique inbound sources* and *unique outbound
destinations* — were considered but are **not implemented** in the script.

The script raises an error if it meets an interface that is not in its mapping,
so new interfaces cannot silently enter the data.

**Result:** 96 rows = 32 one-minute windows × 3 hosts. A sanitised copy (with
interface IDs removed) is in
[`samples/vpc_flow_features_sample.csv`](samples/vpc_flow_features_sample.csv).

## 5. Data-quality investigation

| Measurement | Result |
|---|---:|
| Total records | 9,458 |
| `NODATA` | 7,228 |
| `OK` | 2,223 |
| `SKIPDATA` | 7 |
| `ACCEPT` (all `OK` records) | 1,125 |
| `REJECT` (all `OK` records) | 1,098 |

- **`NODATA`** (76% of the export) is the log service reporting an interface with no traffic in the interval. It is not a flow and is excluded from modelling.
- **`SKIPDATA`** means some flow records were skipped during the interval — a gap in *coverage*, not a flow. It is excluded and should be remembered as a limitation of the window it falls in (2026-11-23 ~01:59–02:01 UTC).
- **Usable records by host:** bastion 1,584 · Wazuh 392 · application server 247.
- **Protocols in the clean data:** TCP 1,896 · UDP 315 · ICMP 11 · GRE 1.
- **Direction:** every clean flow was classifiable (`other_flows` = 0); 1,477 inbound, 746 outbound.

### The time-span trap

The CloudWatch query covered a longer period than the data, and the file name
(`..._full_week.csv`) suggests a week. In fact:

| Subset | Event time range (UTC) |
|---|---|
| `NODATA` rows | 2026-11-22 02:17 → 2026-11-23 02:16 (~24 h) |
| **`OK` rows (usable flows)** | **2026-11-23 01:45 → 02:16 (~32 min)** |

The ~24-hour span exists only because idle-interface placeholders are spread
across the day. **The usable flow data covers about 32 minutes**, which is why
the feature table has just 32 windows.

### REJECT records

All 1,098 `REJECT` records are inbound to the **bastion** interface; the
application server and Wazuh server interfaces have none. Of these, 586 come
from 414 external addresses probing many ports (Telnet/23 most often) and 512
are *internal* TCP connections from the Wazuh and application servers to the
bastion (ports 443 and 4460), whose cause is not yet established
(see [`aws-infrastructure.md`](aws-infrastructure.md#6-observations-from-the-first-flow-log-export)).
**No successful malicious access has been established from these records**, and
rejected connections must not be described as successful attacks.

### Other export

`data/raw/vpc_flow_logs/vpc_flow_logs_Week1.csv` (199 rows) is an earlier
export with a different layout (`timestamp` in epoch ms, `message`,
`logStreamName`). It includes the Instance Connect Endpoint's interface, which
the main export does not. No script reads it.

## 6. Limitations and open issues

1. **Too small to train on.** 96 rows over ~32 minutes cannot support a reliable anomaly model, and hosts have very different baselines (mean flows per minute: bastion ≈ 50, Wazuh ≈ 12, application server ≈ 8).
2. **Single, brief, unlabelled capture.** The simulator ground-truth files date from 16–19 Nov; the flow window is 23 Nov. No simulated attack in the ground-truth files falls inside this feature table.
3. **`avg_flow_duration` is suspicious.** Flow durations in the clean data have a median of 29 s (mean 26.7, max 46 s), whereas the configured aggregation interval is 60 s. The bastion's per-window average duration has a median of ≈ 30 s. Until the relationship between flow length and the capture/aggregation behaviour is understood, treat this feature as a diagnostic, not a model input.
4. **Idle windows are absent, not zero.** Windows with no flows produce no row.
5. **Direction is inferred from IP equality**, so traffic that merely transits an interface (for example NAT-forwarded flows) would be labelled `other`; none occurred in this capture, but it may in a larger one.
6. **Host mappings are hard-coded** in `feature_extraction.py` (interface IDs and private IPs), so reusing the script on another VPC requires editing it. Moving these into a config file is a planned improvement.
7. **Manual ingestion.** The CloudWatch export is a manual step.

## 7. What was learned

- Read the *event* timestamps, not the query window or export metadata, before drawing conclusions about coverage.
- Placeholder records (`NODATA`) can dominate a log export; measure the status distribution before anything else.
- "Rejected" is a filtering outcome, not an attack outcome; internal misconfiguration can produce as many rejects as hostile probing.
- Aggregation and feature definitions need validation (the duration feature) before they reach a model.
