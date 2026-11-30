# UNSW-NB15 Dataset Investigation

UNSW-NB15 was chosen as the first dataset for ML experimentation because it
combines normal traffic with several categories of synthetic attack traffic
and carries both binary and category labels. Before modelling anything, the
dataset was investigated for size, balance, missing values, types, duplicates
and label consistency.

> **All figures in this document were reproduced by re-running the scripts in
> this repository.** Where a statement is a hypothesis rather than a result, it
> is labelled as one.

**Source:** <https://research.unsw.edu.au/projects/unsw-nb15-dataset> — see the
root README for citations. The dataset is not redistributed here.

## 1. Files

Used by the scripts (in `data/raw/unsw_nb15/`, **headerless**):

`UNSW-NB15_1.csv`, `UNSW-NB15_2.csv`, `UNSW-NB15_3.csv`, `UNSW-NB15_4.csv`
(≈ 590 MB in total). The 49 column names are supplied at import time.

Also present in the author's working copy but **not used by any script**:
`NUSW-NB15_features.csv` (feature descriptions), `UNSW-NB15_LIST_EVENTS.csv`
(official event counts per category) and `NUSW-NB15_GT.csv` (ground-truth
attack records, ≈ 86 MB).

**Not downloaded:** the official partitioned training/testing sets
(`UNSW_NB15_training-set.csv` / `UNSW_NB15_testing-set.csv`). The official
feature-name list matches the script's `COLUMNS` (apart from small spelling
differences: `Label` vs `label`, `ct_src_ ltm` vs `ct_src_ltm`).

## 2. Scripts

| Script | Purpose | Reads |
|---|---|---|
| `src/preprocessing/analyze_unsw.py` | Overview: counts, label/category distribution, missing values, dtypes, categorical uniques, numeric statistics, constant-feature check | All rows, chunked |
| `tests/Data_inspection.py` | Quick look: shape, dtypes, label/category counts and missing values on the **first 1,000 rows** of each file | 4,000 rows |
| `tests/Duplicates_handeling.py` | Exact-duplicate analysis over all 49 columns; inspects the 10 most repeated records | All rows, chunked, 2 passes |
| `tests/investigate_label_consistency.py` | Looks for identical traffic with different labels, using the first 47 columns | All rows, chunked, 2 passes |

All use `pd.read_csv(..., chunksize=100_000)` so the full dataset is never held
in memory. The duplicate and consistency scripts hash rows with
`pd.util.hash_pandas_object(chunk, index=False)` and keep only a dictionary of
hashes. The scripts are kept separate on purpose: overview logic does not
belong in the duplicate analysis, and vice versa.

## 3. General dataset analysis

2,540,047 records, 49 columns.

| Label | Records | Share |
|---|---:|---:|
| Normal (0) | 2,218,764 | 87.35% |
| Attack (1) | 321,283 | 12.65% |

| Attack category | Records |
|---|---:|
| Analysis | 2,677 |
| Backdoor | 1,795 |
| Backdoors | 534 |
| DoS | 16,353 |
| Exploits | 44,525 |
| Fuzzers | 24,246 |
| Generic | 215,481 |
| Reconnaissance | 13,987 |
| Shellcode | 1,511 |
| Worms | 174 |

Because of the 87/13 imbalance, accuracy alone would be misleading.
`Generic` makes up 67% of all attacks, so aggregate attack metrics will be
dominated by it.

### Backdoor vs. Backdoors

The two spellings are almost certainly one category. The official event list
(`UNSW-NB15_LIST_EVENTS.csv`) reports **2,329** Backdoors events, which equals
1,795 + 534 exactly. Re-running the label-consistency analysis with the two
spellings merged leaves the conflict count unchanged at 2,251, so the
conflicts are not a spelling artefact. Normalising the spelling before
modelling is supported by this evidence.

### Small mismatch with the official counts

The official list totals 2,540,044 events, with 2,218,761 normal; the CSVs
contain 2,540,047 rows, with 2,218,764 normal — a difference of 3 normal
rows. The cause is unknown and probably immaterial, but it is recorded here.

### Missing values

| Column | Missing | Comment |
|---|---:|---|
| `attack_cat` | 2,218,764 | Equals the number of normal rows — expected |
| `is_ftp_login` | 1,429,879 | Meaning of the missingness not yet understood |
| `ct_flw_http_mthd` | 1,348,145 | Meaning of the missingness not yet understood |

Missingness in the last two should be understood (e.g. "not applicable to this
protocol" vs. "not recorded") **before** any imputation.

### Type problems

Across chunks pandas inferred mixed types for several columns:

| Column | Observed dtypes | Note |
|---|---|---|
| `sport`, `dsport` | int64 and string | Some values are non-numeric strings; `dsport` is in the provisional feature set |
| `ct_ftp_cmd` | int64 and string | Needs inspection |
| `ct_flw_http_mthd`, `is_ftp_login` | float64 and int64 | Result of missing values |
| `attack_cat` | float64 and string | Chunks consisting only of normal rows read as `NaN` |

### Categorical values

`proto` has **135** distinct values (many rare protocols), `state` has 16,
`service` has 13 (including `-` for "none"). The high cardinality of `proto`
matters for the choice of categorical encoding.

## 4. Duplicate investigation

### Method

Every full 49-column row is hashed and the hashes are counted across all four
files. Terms are kept strictly distinct:

| Term | Meaning | Value |
|---|---|---:|
| Total records | Rows processed | 2,540,047 |
| **Unique record groups** | Number of different hashes | 2,059,417 |
| **Repeated groups** | Hashes appearing more than once | 88,207 |
| **Repeated occurrences** | Copies beyond the first, summed over all groups | 480,630 |
| **Rows belonging to repeated groups** | All rows whose hash appears more than once | 568,837 |

Relationships: unique groups = total − repeated occurrences; repeated
occurrences ÷ total = 18.9%; rows in repeated groups ÷ total = 22.4%. These
are different measurements and must not be used interchangeably.

Frequency shape: 1,971,210 groups occur once, 36,891 twice, 10,463 three times
… and a long tail up to 60 copies. A noticeable drop occurs after 25
occurrences (from 760 groups at 25 to 2 groups at 26), which may be worth a
closer look.

### The ten most frequent records

All ten are **normal** records with the same fixed characteristics:

| Field | Value |
|---|---|
| Source → destination | `10.40.182.6` → `10.40.182.255` (broadcast) |
| Protocol / ports | UDP, 138 → 138 |
| State | `INT` |
| `sbytes` / `Spkts` | 503 / 2 |
| `dbytes` / `Dpkts` | 0 / 0 |

This pattern is consistent with **NetBIOS Datagram Service** broadcast traffic.
The ten groups differ in their `dur` values, so they are ten distinct
records, each repeated 58–60 times. Eight groups occur 60 times and two occur
58 times.

| File | Groups |
|---|---:|
| `UNSW-NB15_1.csv` | 0 |
| `UNSW-NB15_2.csv` | 5 |
| `UNSW-NB15_3.csv` | 3 |
| `UNSW-NB15_4.csv` | 2 |

Each group appears in a single file, and the copies within a group are
identical in all 49 fields, including timestamps.

### What is and is not known

**Not established:** *why* the records are duplicated. Dataset construction,
the traffic generator, or export behaviour are **hypotheses**, not findings.
**Decision:** duplicates are **not** deleted automatically.

Why it matters for ML: if identical rows land in both the training and test
sets, evaluation is optimistic (leakage). A grouped split — keeping all copies
of a record together — may be needed. Still to do: break down duplicates by
`label` and `attack_cat`. A 64-bit hash collision is extremely unlikely, but
if a conclusion ever depends on exact equality the full records should be
compared.

## 5. Label-consistency investigation

### Method

To ask whether identical traffic can receive different classifications, only
the first **47** columns are hashed; `attack_cat` and `label` are excluded.
For each hash, the first classification seen is compared with every later one.

### Results

```text
Total rows examined: 2,540,047
Unique traffic hashes: 2,048,619

Groups with conflicting binary labels: 0
Groups with conflicting attack categories: 2,251
Groups with either type of conflict: 2,251
```

| Largest category-conflict combination | Groups |
|---|---:|
| Analysis, Backdoor, DoS, Exploits, Fuzzers, Generic, Reconnaissance | 1,234 |
| Analysis, DoS, Exploits, Fuzzers, Generic, Reconnaissance | 251 |
| Analysis, Backdoors, DoS, Exploits, Fuzzers | 243 |
| Backdoor, DoS, Exploits, Fuzzers, Generic, Reconnaissance | 143 |

These four combinations account for 1,871 of 2,251 groups (83%).

### Interpretation

- **Binary labels:** no identical traffic record is labelled both normal and attack. This is reassuring for binary anomaly detection, but it does not prove every individual label is correct.
- **Attack categories:** identical measurements are associated with several categories in 2,251 groups. Possible explanations — different attack scenarios producing indistinguishable recorded features, or limits of the feature representation — are hypotheses; the cause is not established.
- **Caveat on "identical":** the 47 hashed columns include IPs, ports and start/last times, so "identical" is a *strict* test. A model that excludes these fields will see many more records with identical feature vectors, and **label conflicts under the model's actual input features have not been tested yet.** Running this check on the final feature set is a planned next step.

### Impact on the project

The first model is a **binary** anomaly detector, not an attack-family
classifier. So `label` and `attack_cat` are retained for evaluation and
reporting only — neither is a model input. Per-category results (how well the
detector finds each attack family) will be reported but must be read with the
category inconsistencies in mind.

## 6. Script fixes made during repository preparation

Two scripts had bugs that were found while checking them before publication.
Original copies were preserved outside the repository.

| Script | Problem | Fix |
|---|---|---|
| `src/preprocessing/analyze_unsw.py` | The summary block (label/category counts, missing values, dtypes, numeric statistics) was indented *outside* the chunk loop, so it ran once per file on the **last chunk only**. The run printed 32,672 normal / 7,372 attack instead of the true 2,218,764 / 321,283, and a "Duplicate records detected: 0" line from a variable that was never updated. It also contained duplicate-detection code that belongs in `Duplicates_handeling.py`, and an f-string that is only valid syntax on Python 3.12+. | Summary operations moved inside the chunk loop; the duplicate-detection code and dead counter removed. The corrected script reproduces the full-dataset figures in §3. |
| `tests/Duplicates_handeling.py` | `PROJECT_ROOT` used `parents[2]`, which resolves *outside* the repository when the file lives in `tests/`; the script could not find the data. | Changed to `parents[1]`, consistent with the other scripts in `tests/`. |

Line endings were also normalised from Windows CRLF to LF in all Python files;
no other logic was changed. Two remaining quirks are documented but untouched:
`investigate_label_consistency.py` still has a stale comment referring to
`investigate_duplicates.py`, and `Duplicates_handeling.py` has a misspelt
file name.

## 7. Lessons so far

- Always sanity-check a "summary" script against an independent number (here, the label totals exposed the indentation bug).
- Distinguish *groups*, *occurrences* and *rows in repeated groups* — each tells a different story about the same duplicates.
- "No binary label conflicts" and "category conflicts exist" are both true, and both matter for different model objectives.
- A strict identity test (all 47 columns) can understate the redundancy a model will actually see.

## 8. Next steps

1. Duplicates broken down by label and attack category.
2. Investigate the missingness of `is_ftp_login` and `ct_flw_http_mthd`; clean `dsport` and `ct_ftp_cmd` types.
3. Decide a duplicate-handling and grouped-split strategy.
4. Re-run the consistency test on the final model feature set.
5. Normalise `Backdoors` → `Backdoor` (or vice versa) for reporting.
