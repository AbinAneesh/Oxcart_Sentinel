# OxCart Sentinel

**A network monitoring and anomaly-detection project built on an AWS security lab.**

![Status](https://img.shields.io/badge/status-work%20in%20progress-orange)
![Stage](https://img.shields.io/badge/stage-data%20investigation%20%26%20ML%20preparation-blue)
![Python](https://img.shields.io/badge/python-3.12-blue)

> **Project status — please read first.**
> OxCart Sentinel is **not finished**. There is currently **no trained model, no
> detection pipeline and no dashboard** in this repository. What exists today is
> the AWS lab, the traffic-simulation scripts, a VPC Flow Log processing
> pipeline, and a detailed data investigation of the UNSW-NB15 dataset that is
> preparing the ground for the first machine-learning experiments.
> See [Current status](#current-status) for a precise breakdown.

---

## Table of contents

1. [Project objective](#project-objective)
2. [Current status](#current-status)
3. [System architecture](#system-architecture)
4. [Technologies](#technologies)
5. [AWS infrastructure overview](#aws-infrastructure-overview)
6. [Data collection and preprocessing pipeline](#data-collection-and-preprocessing-pipeline)
7. [Security testing performed](#security-testing-performed)
8. [UNSW-NB15 dataset investigation](#unsw-nb15-dataset-investigation)
9. [ML development status](#ml-development-status)
10. [Roadmap](#roadmap)
11. [Repository layout](#repository-layout)
12. [Installation](#installation)
13. [Running the existing scripts](#running-the-existing-scripts)
14. [Known issues and limitations](#known-issues-and-limitations)
15. [Dataset source and attribution](#dataset-source-and-attribution)
16. [Documentation index](#documentation-index)

---

## Project objective

The long-term goal is a system that uses machine learning to flag unusual
network behaviour in an AWS environment, correlates those flags with existing
security alerts, and presents them for investigation.

| # | Objective | State |
|---|---|---|
| 1 | Collect network telemetry from an AWS environment | Done (VPC Flow Logs → CloudWatch) |
| 2 | Process and clean raw network traffic data | Done for VPC Flow Logs; in progress for UNSW-NB15 |
| 3 | Extract meaningful features for ML | Initial VPC feature set built; UNSW-NB15 feature set provisional |
| 4 | Train anomaly detection models | **Not started** |
| 5 | Evaluate models on labelled data | **Not started** |
| 6 | Correlate ML detections with Wazuh / Suricata alerts | **Not started** |
| 7 | Build a monitoring dashboard | **Not started** |
| 8 | Deploy a model that monitors the OxCart AWS environment | **Not started** |

An anomaly is not necessarily an attack. The intent is for ML output to act as
an *investigation lead*, interpreted alongside Wazuh and Suricata telemetry.

## Current status

**Built and working**

- AWS lab: public/private VPC, bastion with NAT, Wazuh server, application server, Suricata IDS, VPC Flow Logs.
- Five traffic-simulation scripts that generate labelled "normal" and "unusual" activity in the lab.
- A three-stage VPC Flow Log pipeline: parse → clean → one-minute per-host feature extraction.
- Four UNSW-NB15 investigation scripts (overview, first-rows inspection, exact-duplicate analysis, label-consistency analysis). Their headline results have been re-run and reproduce the numbers reported below.

**In progress**

- Understanding the origin of duplicate records in UNSW-NB15 and how they interact with train/test splitting.
- Finalising the UNSW-NB15 preprocessing approach and model feature set.

**Not started** (nothing exists in the repo for these)

- Isolation Forest and every other model (`src/models/` is an empty placeholder).
- Evaluation, feature ablation, per-attack-category analysis.
- An AWS-compatible model, Wazuh/Suricata correlation, dashboard, Autoencoder / LSTM.

## System architecture

### Lab environment (implemented)

```mermaid
flowchart TB
    NET(("Internet")) --> IGW["Internet Gateway"]

    subgraph VPC["VPC · ap-southeast-1 (Singapore)"]
        direction TB
        subgraph PUB["Public subnet"]
            BAS["Bastion host<br/>SSH jump host · NAT via iptables MASQUERADE<br/>Suricata IDS (ens5) · Wazuh agent"]
        end
        subgraph PRIV["Private subnet"]
            APP["Application server<br/>Nginx :80 → Flask 127.0.0.1:5000 → SQLite<br/>Wazuh agent"]
            WAZ["Wazuh server<br/>Manager · Indexer · Dashboard"]
        end
        ICE["EC2 Instance Connect Endpoint"]
    end

    IGW --> BAS
    BAS -- "SSH / NAT" --> APP
    BAS -- "SSH / NAT" --> WAZ
    BAS -. "Suricata EVE JSON via agent" .-> WAZ
    APP -. "agent events" .-> WAZ

    VPC -- "VPC Flow Logs<br/>all traffic · 1-min aggregation" --> CWL[("CloudWatch Logs<br/>/oxcart/vpc-flow-logs")]
    APP -- "restricted IAM role" --> S3[("S3 backups<br/>SSE-S3 · versioned · HTTPS-only")]
    CT["CloudTrail"] -.-> S3
```

### Data and ML pipeline (partially implemented)

```mermaid
flowchart LR
    subgraph AWS["AWS telemetry"]
        A1["CloudWatch export<br/>(CSV)"] --> A2["Flow_log_parser.py"]
        A2 --> A3["clean_flow_logs.py"]
        A3 --> A4["feature_extraction.py<br/>1-min windows per host"]
    end

    subgraph UNSW["UNSW-NB15 benchmark"]
        U1["4 raw CSVs<br/>2,540,047 rows"] --> U2["analysis &amp; investigation scripts"]
        U2 --> U3["preprocessing<br/>(in progress)"]
    end

    A4 -.-> M2["AWS-compatible model<br/>(planned)"]
    U3 -.-> M1["Isolation Forest<br/>(planned)"]
    M1 -.-> M3["Autoencoder (PyTorch)<br/>(planned)"]
    M1 -.-> C["Correlation with<br/>Wazuh / Suricata<br/>(planned)"]
    M2 -.-> C
    C -.-> D["Dashboard<br/>(planned)"]

    classDef done fill:#d4edda,stroke:#28a745,color:#000;
    classDef wip fill:#fff3cd,stroke:#ffc107,color:#000;
    classDef planned fill:#f8f9fa,stroke:#adb5bd,stroke-dasharray: 5 5,color:#000;
    class A1,A2,A3,A4,U1,U2 done;
    class U3 wip;
    class M1,M2,M3,C,D planned;
```

Green = implemented, yellow = in progress, dashed grey = planned.
The two data streams are **different representations** (flow-level records vs.
per-host one-minute aggregates), so a model trained on UNSW-NB15 is *not*
assumed to transfer to the AWS data. See [`docs/architecture.md`](docs/architecture.md).

## Technologies

| Area | Tools |
|---|---|
| Cloud | AWS EC2, VPC, subnets, Internet Gateway, Security Groups, NACLs, VPC Flow Logs, CloudWatch, S3, CloudTrail, IAM |
| Security monitoring | Wazuh 4.14.7 (manager, indexer, dashboard, agents), Suricata 8.0.3, Nginx, Ubuntu, OpenSSH, UFW / iptables |
| Data processing | Python 3.12, pandas, NumPy |
| ML (planned) | scikit-learn, PyTorch, Matplotlib |
| Dev environment | Windows, PowerShell, Python `venv`, vscode.dev |

## AWS infrastructure overview

A small cybersecurity lab: one public **bastion** that doubles as a NAT
instance (IP forwarding + iptables MASQUERADE, avoiding the recurring cost of a
managed NAT Gateway) and runs Suricata, plus two private instances (application
server and Wazuh server) that are not directly exposed to the internet. Access
to private hosts is via the bastion and an Instance Connect Endpoint; the
private Wazuh dashboard is reached through an SSH tunnel.

Hardening includes SSH key-only authentication, restricted root login, Security
Groups plus NACLs, S3 Block Public Access / SSE-S3 / versioning / HTTPS-only
policy, a least-privilege IAM role for backups, and CloudTrail.

> The infrastructure is documented from the author's build notes. **No
> infrastructure-as-code or configuration files are in this repository**, and
> account identifiers, resource IDs and public IPs are deliberately omitted.

Details and design rationale: [`docs/aws-infrastructure.md`](docs/aws-infrastructure.md).

## Data collection and preprocessing pipeline

VPC Flow Logs (all traffic, one-minute aggregation) are exported from
CloudWatch Logs Insights and processed in three stages:

| Stage | Script | Output |
|---|---|---|
| 1. Parse | `src/ingestion/Flow_log_parser.py` | `data/processed/vpc_flow_logs_parsed.csv` |
| 2. Clean | `src/preprocessing/clean_flow_logs.py` | `data/processed/vpc_flow_logs_clean.csv` |
| 3. Features | `src/preprocessing/feature_extraction.py` | `data/processed/vpc_flow_features.csv` |

Key results from the export that has been processed so far:

| Measure | Value |
|---|---:|
| Records exported | 9,458 |
| `NODATA` (no traffic; excluded) | 7,228 |
| `OK` (usable flows) | 2,223 |
| `SKIPDATA` (missing coverage; not a flow) | 7 |
| `ACCEPT` / `REJECT` (within `OK`) | 1,125 / 1,098 |
| Feature rows | 96 (32 one-minute windows × 3 hosts) |

Two honest caveats:

- **The usable data covers only ~32 minutes** (2026-11-23 01:45–02:16 UTC). The
  ~24-hour span of the raw export comes entirely from `NODATA` placeholder
  rows. 96 rows is far too few to train a reliable model.
- `avg_flow_duration` clusters around ~30 s and has **not** been validated; it
  should not be used as an ML feature until investigated.

All 1,098 `REJECT` records are inbound to the bastion's network interface;
no successful malicious access has been established from them.
Details: [`docs/data-pipeline.md`](docs/data-pipeline.md).

## Security testing performed

Controlled traffic generators were run against the author's own lab to see what
Suricata and Wazuh do and do not catch, and to produce labelled data.

| Script | Scenario | Label | Observed in lab (per author's notes) |
|---|---|---|---|
| `normal_traffic.py` | Sequential HTTP GETs, 2–5 s apart | normal | Baseline |
| `http_burst.py` | Rapid HTTP GETs (default 50) | unusual | — |
| `failed_logins.py` | Invalid-user SSH attempts (public-key auth only) | unusual | Wazuh rule 5710 (level 5) fired |
| `port_scan.py` | Nmap TCP-connect scan of 7 ports, low-and-slow | unusual | Suricata/Wazuh scan alerts |
| `outbound_traffic.py` | Outbound HTTP: normal, burst, multi-destination, ~256 KB download | mixed | Some detected, some **not** |

A custom Suricata rule (SID 1000001) was also written to test SQL-injection-like
URIs; XSS-like and sensitive-file URI requests were tested too. Suricata alerted
and forwarded to Wazuh, but the action was `allowed` and Nginx returned 404 —
this demonstrates **detection and alert forwarding, not exploitation or
blocking**. That some outbound patterns went undetected is useful evidence that
signature-based rules alone do not cover every unusual pattern, which is the gap
the ML work is meant to explore.

> Only run these scripts against systems you own or are explicitly authorised
> to test. Details: [`docs/security-testing.md`](docs/security-testing.md).

## UNSW-NB15 dataset investigation

UNSW-NB15 (49 columns, 2,540,047 records, 4 headerless CSVs) was chosen for the
first ML experiments. Before any modelling, the dataset was investigated with
chunked, memory-safe scripts. **All numbers below were re-run against the
scripts in this repo.**

| Finding | Result |
|---|---|
| Normal / Attack | 2,218,764 (87.35%) / 321,283 (12.65%) |
| Unique full-row records | 2,059,417 |
| Record groups appearing more than once | 88,207 |
| Repeated occurrences (copies beyond the first) | 480,630 (18.9% of rows) |
| Rows belonging to repeated groups | 568,837 (22.4%) |
| Most repeated record | 60 copies (NetBIOS datagram traffic, normal) |
| Traffic hashes (first 47 columns) | 2,048,619 |
| Groups with conflicting **binary** label | **0** |
| Groups with conflicting **attack category** | 2,251 |

What this means:

- **Duplicates are real and unexplained.** Nothing has been deleted; the cause
  (dataset construction vs. export behaviour) is not established.
- **No identical traffic was labelled both normal and attack** — good news for
  binary anomaly detection, though it does not prove every label is correct.
- **Attack-*category* labels are not fully reliable at the feature level**:
  the same 47 measurements map to several categories in 2,251 groups, so
  per-family results must be interpreted cautiously.
- `Backdoor` and `Backdoors` are the same category: the official event list
  reports 2,329 backdoor events = 1,795 + 534. Merging them does not change
  the 2,251 conflict count.

Details and method: [`docs/dataset-investigation.md`](docs/dataset-investigation.md).

## ML development status

**No model has been trained.** The plan for the first experiment is an
**Isolation Forest** trained on normal UNSW-NB15 traffic, evaluated with a
confusion matrix, precision, recall, F1 and false-positive rate (accuracy alone
is misleading on 87/13 data). `label` and `attack_cat` are kept for evaluation
and are **never** model inputs. A provisional 17-feature set exists for
experimentation, but it is not final. UNSW-NB15 is treated as a separate
benchmark; it is **not** assumed to be suitable for AWS telemetry.
See [`docs/ml-development.md`](docs/ml-development.md).

## Roadmap

- [x] AWS lab, Wazuh, Suricata, VPC Flow Logs
- [x] Traffic simulators and security testing
- [x] VPC Flow Log parse → clean → feature pipeline
- [x] UNSW-NB15 overview, duplicate and label-consistency investigations
- [ ] Duplicate analysis by label / attack category
- [ ] Final UNSW-NB15 preprocessing (missing values, types, encoding, grouped split)
- [ ] Isolation Forest baseline + evaluation
- [ ] Feature ablation and per-category analysis
- [ ] Collect a longer, labelled AWS dataset
- [ ] AWS-compatible anomaly model
- [ ] Wazuh / Suricata correlation
- [ ] Dashboard
- [ ] PyTorch Autoencoder (LSTM only if temporal modelling proves useful)

## Repository layout

```text
OXCART-Sentinel/
├── README.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── docs/
│   ├── architecture.md
│   ├── aws-infrastructure.md
│   ├── data-pipeline.md
│   ├── dataset-investigation.md
│   ├── ml-development.md
│   ├── security-testing.md
│   └── samples/vpc_flow_features_sample.csv   # sanitised, derived
├── data/                                      # empty in git; see data/README.md
│   ├── raw/{unsw_nb15,vpc_flow_logs}/
│   ├── processed/
│   └── simulator/
├── src/
│   ├── ingestion/Flow_log_parser.py
│   ├── preprocessing/
│   │   ├── clean_flow_logs.py
│   │   ├── feature_extraction.py
│   │   └── analyze_unsw.py
│   ├── simulator/
│   │   ├── normal_traffic.py   http_burst.py   failed_logins.py
│   │   └── port_scan.py        outbound_traffic.py
│   └── models/                                # empty placeholder
├── tests/                                     # investigation scripts (not unit tests)
│   ├── Data_inspection.py
│   ├── Duplicates_handeling.py
│   └── investigate_label_consistency.py
└── notebooks/                                 # empty placeholder
```

> `tests/` holds **data-investigation scripts**, not an automated test suite.

## Installation

Requires Python 3.12 (developed on 3.12). Commands are run from the repository root.

**Windows (PowerShell)**

```powershell
git clone <your-repo-url> OXCART-Sentinel
cd OXCART-Sentinel
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

External tools are only needed for some simulators: `nmap` (port scan) and an
OpenSSH client (failed logins).

### Obtaining the data

- **UNSW-NB15:** download the four `UNSW-NB15_*.csv` files from the
  [official page](https://research.unsw.edu.au/projects/unsw-nb15-dataset) into
  `data/raw/unsw_nb15/`. The files have no header row; the scripts supply the
  49 column names. (The official supporting files — feature list, events list,
  ground truth — are optional and not used by any script.)
- **AWS VPC Flow Logs:** not published (they contain account identifiers and
  third-party IPs). To use the pipeline on your own VPC, export a CloudWatch
  Logs Insights result with `@timestamp` and `@message` columns, save it as
  `data/raw/vpc_flow_logs/vpc_flow_logs_full_week.csv`, and edit the interface
  and IP mappings in `src/preprocessing/feature_extraction.py` (see
  [Known issues](#known-issues-and-limitations)).

## Running the existing scripts

All commands from the repository root (several scripts use root-relative paths).

```powershell
# UNSW-NB15 investigation (each processes all 2.5M rows in chunks; allow a few minutes)
python src/preprocessing/analyze_unsw.py           # distributions, missing values, dtypes, stats
python tests/Data_inspection.py                    # quick look at the first 1,000 rows of each file
python tests/Duplicates_handeling.py               # exact-duplicate analysis (full 49 columns)
python tests/investigate_label_consistency.py      # label / category conflicts (first 47 columns)

# VPC Flow Log pipeline (run in order)
python src/ingestion/Flow_log_parser.py
python src/preprocessing/clean_flow_logs.py
python src/preprocessing/feature_extraction.py

# Simulators — ONLY against infrastructure you own or are authorised to test
python src/simulator/normal_traffic.py   --target http://<lab-endpoint> --count 20
python src/simulator/http_burst.py       --target http://<lab-endpoint> --count 50 --interval 0.2
python src/simulator/failed_logins.py    --target <lab-host> --count 5 --interval 3
python src/simulator/port_scan.py        --target <lab-host>
python src/simulator/outbound_traffic.py     # run from the bastion; no arguments
```

## Known issues and limitations

1. **Tiny AWS dataset.** 96 feature rows over ~32 minutes; unlabelled for ML purposes, and the simulator runs (16–19 Nov) do not overlap the flow-log window (23 Nov).
2. **`avg_flow_duration` unvalidated.** Median ≈ 29 s against a configured 60 s aggregation interval; do not use as a feature yet.
3. **Duplicates unexplained** in UNSW-NB15; handling strategy undecided.
4. **`feature_extraction.py` hard-codes** the author's interface IDs and private IPs; other users must edit it (planned: move to a config file).
5. **`outbound_traffic.py`** writes `outbound_ground_truth.csv` to the *current directory*, unlike the other simulators, which write to `data/simulator/`.
6. **Port-scan output is unexplained:** all 21 recorded results report ports (including 3306 and 3389) as `open`. This is unexpected for the documented lab and has not been investigated; it should not be read as exposed services.
7. **Script fixes applied while preparing this repo** (see [`docs/dataset-investigation.md`](docs/dataset-investigation.md#script-fixes-made-during-repository-preparation)):
   `analyze_unsw.py` previously computed its summary from only the last chunk of each file, and `Duplicates_handeling.py` resolved the wrong project root.
8. Infrastructure details come from build notes; no configuration files are included, so the lab is not reproducible from this repo alone.

## Dataset source and attribution

**UNSW-NB15** was created by the Cyber Range Lab of the Australian Centre for
Cyber Security (ACCS), UNSW Canberra. It is **not** redistributed here.

- Source: <https://research.unsw.edu.au/projects/unsw-nb15-dataset>
- Please cite:
  - Moustafa, N. and Slay, J. *UNSW-NB15: a comprehensive data set for network intrusion detection systems (UNSW-NB15 network data set).* Military Communications and Information Systems Conference (MilCIS), IEEE, 2015.
  - Moustafa, N. and Slay, J. *The evaluation of network anomaly detection systems: statistical analysis of the UNSW-NB15 data set and the comparison with the KDD99 data set.* Information Security Journal: A Global Perspective, 25(1–3), 2016, pp. 18–31.

Check the terms of use on the official page before using the data.

## Documentation index

| Document | Contents |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | Components, data flows, design decisions |
| [`docs/aws-infrastructure.md`](docs/aws-infrastructure.md) | Lab build, security controls, rationale |
| [`docs/data-pipeline.md`](docs/data-pipeline.md) | VPC Flow Log pipeline, data quality findings |
| [`docs/dataset-investigation.md`](docs/dataset-investigation.md) | UNSW-NB15 analysis, duplicates, label consistency |
| [`docs/ml-development.md`](docs/ml-development.md) | ML plan, leakage rules, evaluation, AWS compatibility |
| [`docs/security-testing.md`](docs/security-testing.md) | Simulators and detection results |
