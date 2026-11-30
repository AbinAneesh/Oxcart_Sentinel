# Data directory

No datasets are committed to this repository. The folder structure is kept so
the scripts run unchanged once you place data here.

| Path | What goes here | Why it is not committed |
|---|---|---|
| `data/raw/unsw_nb15/` | `UNSW-NB15_1.csv` … `UNSW-NB15_4.csv` (headerless) | ~590 MB; download from the official source (see root README) |
| `data/raw/vpc_flow_logs/` | CloudWatch Logs Insights CSV export (`@timestamp`, `@message`) | Contains the AWS account ID and third-party IP addresses |
| `data/processed/` | Output of the ingestion / preprocessing scripts | Generated; derived from the raw exports above |
| `data/simulator/` | Ground-truth CSVs written by `src/simulator/*` | Contains the lab's public IP address |

A small, sanitised example of the feature table is in
[`docs/samples/vpc_flow_features_sample.csv`](../docs/samples/vpc_flow_features_sample.csv)
(interface IDs removed).

Files that were present in the author's working copy but are **not used by any
script**: `NUSW-NB15_GT.csv`, `NUSW-NB15_features.csv`,
`UNSW-NB15_LIST_EVENTS.csv` (official UNSW supporting files) and
`vpc_flow_logs_Week1.csv` (an earlier, differently formatted CloudWatch export).
