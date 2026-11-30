# Architecture

This document describes how the components of OxCart Sentinel fit together,
what is implemented today, and the design decisions behind it.

> **Status:** the lab and the data-processing pipeline exist. The ML,
> correlation and dashboard layers are **planned only**.

## 1. Layers

| Layer | Purpose | Status |
|---|---|---|
| **Telemetry sources** | Produce raw security and network data | Implemented |
| **Simulation** | Generate controlled, labelled activity to test detections | Implemented |
| **Data pipeline** | Parse, clean and aggregate telemetry into features | Implemented for VPC Flow Logs |
| **Benchmark research** | Investigate a public labelled dataset (UNSW-NB15) | Investigation done; preprocessing in progress |
| **Models** | Anomaly detection (Isolation Forest first) | Not started |
| **Correlation** | Join ML detections with Wazuh / Suricata alerts | Not started |
| **Presentation** | Dashboard for investigation | Not started |

## 2. Telemetry sources

Three independent sources exist in the lab, each seeing a different part of the
picture:

| Source | Where it runs | What it sees | Strength | Limitation |
|---|---|---|---|---|
| **VPC Flow Logs** | AWS VPC (all ENIs) | Connection-level metadata: addresses, ports, protocol, packets, bytes, accept/reject | Cheap, agentless, covers every interface | No payload, no TCP flags/TTL in the default format; one-minute aggregation |
| **Suricata IDS** | Bastion (`ens5`) | Packet-level signature matching on traffic crossing the bastion | Rich alerts (scans, web attacks) | Only sees traffic through the bastion; signature-based |
| **Wazuh** | Agents on bastion and app server → private Wazuh server | Host logs (e.g. SSH authentication), plus Suricata EVE JSON forwarded from the bastion | Host context and central alerting | Rule-based; depends on agent coverage |

The motivating observation behind the project: some simulated unusual traffic
(outbound patterns in particular) was **not** flagged by the existing rules.
ML-based behavioural detection is intended to cover part of that gap.

## 3. Data flows

```mermaid
flowchart LR
    subgraph Lab["AWS lab"]
        BAS["Bastion<br/>Suricata + Wazuh agent"]
        APP["App server<br/>Wazuh agent"]
        WAZ["Wazuh server"]
    end

    BAS -- "EVE JSON (via agent)" --> WAZ
    APP -- "host events" --> WAZ
    Lab -- "VPC Flow Logs" --> CWL[("CloudWatch Logs")]
    CWL -- "Logs Insights export (CSV)" --> RAW["data/raw/vpc_flow_logs"]
    RAW --> P1["Flow_log_parser.py"] --> P2["clean_flow_logs.py"] --> P3["feature_extraction.py"]
    P3 --> F["vpc_flow_features.csv<br/>(host × minute)"]

    SIM["src/simulator/*"] -- "labelled test traffic" --> Lab
    SIM -- "ground-truth CSVs" --> GT["data/simulator"]
```

Flow Logs reach the pipeline by a **manual CloudWatch Logs Insights export**;
there is no automated ingestion yet.

## 4. Two datasets, two representations

| | UNSW-NB15 | AWS VPC features |
|---|---|---|
| Unit of observation | One network flow (49 attributes) | One host-minute (aggregate of many flows) |
| Labels | Yes (`label`, `attack_cat`) | None usable for ML |
| Size | 2,540,047 rows | 96 rows (~32 minutes) |
| Source | Synthetic traffic in a cyber range | Real traffic in the OxCart lab |
| Role | Benchmark and learning vehicle | Eventual deployment target |

Because the representations differ, **a model trained on UNSW-NB15 is not
assumed to work on AWS telemetry.** The UNSW work is a separate benchmark; an
AWS-compatible model must be built from features that VPC Flow Logs actually
provide (see [`ml-development.md`](ml-development.md#6-aws-compatibility)).

## 5. Design decisions

| Decision | Rationale | Trade-off |
|---|---|---|
| NAT via the bastion (iptables MASQUERADE) instead of a NAT Gateway | Avoids the recurring NAT Gateway cost for a lab | Single point of failure; bastion handles forwarded traffic |
| Private app and Wazuh servers | Not exposed to the internet | Access needs the bastion / Instance Connect Endpoint / SSH tunnel |
| Suricata on the bastion | One vantage point where all north-south traffic crosses | Blind to east-west traffic between private hosts |
| VPC Flow Logs at 1-minute aggregation, all traffic | Finer time resolution than the 10-minute default; includes REJECT records useful for scan/probe visibility | More log volume and cost |
| Features keyed on the flow `start` time, not CloudWatch ingestion time | Ingestion time can lag the real event | Flows spanning a window boundary are attributed to the start window only |
| Exclude `NODATA` and treat `SKIPDATA` as missing coverage | They are not flow observations | Idle periods become *absent* rows rather than zero rows |
| Keep `label` and `attack_cat` out of model inputs | Prevents label leakage | Categories are used only for evaluation |
| Chunked, hash-based scripts for UNSW-NB15 | The dataset is ~590 MB; avoids loading it all into memory | Hashes are 64-bit; collisions are extremely unlikely but not impossible |

## 6. What is intentionally not claimed

- OxCart Sentinel does **not** currently provide AI-powered or real-time threat detection.
- ML output, once it exists, will be a *lead for investigation*, not proof of an attack.
- Rejected connections in the flow logs are not evidence of successful attacks.
