# ML Development

> **Status: no model has been trained.** `src/models/` is an empty placeholder.
> This document records the *plan*, the decisions already made, and the
> constraints discovered during data investigation. Nothing here describes a
> result.

## 1. Objective

Build an anomaly detector that learns what normal network behaviour looks like
and flags deviations, eventually for the OxCart AWS environment. Two stages:

1. **Benchmark stage** — learn the workflow on UNSW-NB15, where labels allow proper evaluation.
2. **Deployment stage** — build an AWS-compatible model from features VPC Flow Logs actually provide.

The two datasets use different representations (see
[`architecture.md`](architecture.md#4-two-datasets-two-representations)), so
success on UNSW-NB15 is **not** evidence that a model will work on AWS
telemetry.

## 2. Planned workflow (first experiment)

```mermaid
flowchart LR
    A["Prepare data"] --> B["Handle duplicates"] --> C["Handle missing values"] --> D["Encode categoricals"]
    D --> E["Select features"] --> F["Grouped train / val / test split"]
    F --> G["Fit Isolation Forest<br/>on NORMAL training rows"]
    G --> H["Evaluate on held-out labels"] --> I["Tune &amp; ablate features"]
```

Preprocessing steps that learn from data (imputation, categorical encoding,
scaling if used) are to be **fitted on the training split only**.

## 3. Model plan

| Order | Model | Purpose | Status |
|---|---|---|---|
| 1 | **Isolation Forest** | Unsupervised baseline; train on normal traffic | Planned |
| 2 | Random Forest | Supervised attack-classification experiments | Planned |
| 3 | **PyTorch Autoencoder** | First deep-learning model; reconstruction-error anomaly score | Planned |
| 4 | LSTM | Only if temporal modelling proves useful | Possible, later |

### Isolation Forest notes

- scikit-learn convention: `predict` returns `1` for inliers and `-1` for outliers; convert to binary (attack = 1) for evaluation.
- `contamination` is an estimate of the outlier proportion **in the training data**. It is not automatically the attack proportion of the whole dataset (12.65%), and if the model is trained on normal rows only it should be set deliberately rather than by default.
- Alternatively an anomaly score threshold can be chosen on a validation set.

## 4. Evaluation plan

Accuracy alone is insufficient on 87/13 data. Planned metrics:

- Confusion matrix
- Precision, recall, F1
- **False-positive rate** (the practical cost of an alerting system)
- Per-`attack_cat` detection rate, interpreted cautiously because identical traffic maps to several categories in 2,251 groups (see [`dataset-investigation.md`](dataset-investigation.md#5-label-consistency-investigation))

## 5. Feature selection

**Not final.** The following 17 features are a provisional starting point:

| Group | Features |
|---|---|
| Context | `proto`, `state`, `service`, `dsport` |
| Volume | `sbytes`, `dbytes`, `Spkts`, `Dpkts`, `smeansz`, `dmeansz` |
| Rate | `Sload`, `Dload` |
| Time | `dur` |
| Network behaviour | `sttl`, `dttl`, `sloss`, `dloss` |

Reasoning recorded so far:

- `sbytes` measures traffic volume and `Sload` measures rate. Both are kept because large total traffic does not imply a high transmission rate.
- `dsport` may expose unusual destination services. `sport` was excluded because it is usually an ephemeral client port.
- `proto`, `state` and `service` give complementary context but are partly correlated.

Eight further features are candidates for later testing: `swin`, `dwin`,
`trans_depth`, `res_bdy_len`, `Sjit`, `Djit`, `ct_dst_ltm`, `Sintpkt`.
`ct_dst_ltm` and `Sintpkt` need particular care: high connection counts and short
inter-packet times occur during *legitimate* busy periods and must not be read
as malicious by default.

### Rules

- `label` and `attack_cat` are **never** model inputs.
- Raw source/destination IPs are not used as ordinary numeric features in the general detector.
- Redundant features are not assumed to help — each feature set is tested empirically (ablation).
- Missing values and dtypes are investigated before training.

### Data issues that affect these features

| Issue | Affects | Status |
|---|---|---|
| Mixed int/string values | `dsport` | To clean |
| 135 distinct values | `proto` | Encoding choice needed (one-hot would be very wide) |
| `-` as a value meaning "no service" | `service` | Decide whether to keep as its own category |
| Heavy-tailed numeric ranges (e.g. `sbytes` max ≈ 14.4 M, mean ≈ 4.3 k) | Volume / rate features | Scaling/transform decision needed |
| Duplicates (22.4% of rows are in repeated groups) | All | Strategy undecided |

## 6. AWS compatibility

*This section is preliminary analysis, not a result.* The AWS data uses the
default VPC Flow Log fields (addresses, ports, protocol, packets, bytes,
start/end, action). Comparing that with the provisional UNSW features:

| UNSW-NB15 feature | Obtainable from default VPC Flow Logs? |
|---|---|
| `proto` | Yes (numeric protocol) |
| `dsport` | Yes (`dstport`) |
| `dur` | Approximately (`end − start`; see the duration caveat in [`data-pipeline.md`](data-pipeline.md#6-limitations-and-open-issues)) |
| `sbytes`, `dbytes`, `Spkts`, `Dpkts` | Yes, but each direction is a **separate record** that would have to be paired |
| `smeansz`, `dmeansz` | Derivable (bytes ÷ packets) |
| `Sload`, `Dload` | Derivable (bytes ÷ duration), inheriting the duration caveat |
| `state`, `service` | No (`state` is a TCP state machine; `service` needs deep inspection) |
| `sttl`, `dttl`, `sloss`, `dloss` | No |

Consequently the 17-feature UNSW model cannot be applied to AWS flow logs as is.
Options for the deployment stage: (a) train a UNSW model only on the subset of
features that VPC Flow Logs can supply; (b) train on per-host/minute aggregates
like `vpc_flow_features.csv`, which requires a **much larger, ideally labelled**
AWS dataset; or (c) enrich the AWS telemetry (e.g. a newer Flow Log format with
TCP flags, or Suricata flow records). This decision is open.

## 7. Risks and constraints

| Risk | Mitigation |
|---|---|
| **Leakage** via `label`/`attack_cat` | Excluded from inputs by rule |
| **Leakage** via duplicates split across train/test | Grouped split; decide duplicate handling first |
| **Leakage** via preprocessing fitted on all data | Fit on training split only |
| **Optimistic metrics** from class imbalance | Report FPR, precision, recall, F1, not accuracy |
| **Unreliable category analysis** | Treat per-family numbers as indicative only |
| **Domain gap** UNSW → AWS | Treat UNSW as a benchmark; build an AWS-specific model separately |
| **AWS dataset too small** (96 rows, ~32 min) | Collect a longer capture before modelling |
| **Anomaly ≠ attack** | Present detections as investigation leads, correlate with Wazuh/Suricata |

## 8. Roadmap

1. Duplicates by label/category → decide handling and split strategy.
2. Final UNSW preprocessing (types, missing values, encoding).
3. Isolation Forest baseline and evaluation.
4. Feature ablation (17 → subsets; add the 8 candidates).
5. Per-category analysis.
6. Longer AWS capture with labelled simulator activity inside the window.
7. AWS-compatible model.
8. Correlation with Wazuh and Suricata alerts; dashboard.
9. PyTorch Autoencoder; LSTM if justified.
