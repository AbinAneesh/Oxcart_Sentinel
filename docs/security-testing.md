# Security Testing and Traffic Simulation

Five Python simulators generate controlled activity in the OxCart lab. They
serve two purposes:

1. **Detection testing** — do Suricata and Wazuh notice this behaviour?
2. **Ground truth** — each run writes a labelled CSV so future ML experiments know what was normal and what was deliberately unusual.

> **Authorisation.** These tools generate scan-like and burst traffic. Run them
> **only** against infrastructure you own or have explicit written permission to
> test. They contain deliberate rate and count limits, but that does not make
> them safe to point at someone else's systems.

> **Source of detection results.** The "observed" columns come from the
> author's notes; the alerts themselves are not stored in this repository. The
> simulator *outputs* (ground-truth CSVs) were inspected and summarised below.

## 1. Simulators

| Script | Scenario / label | Behaviour | Guard rails | Output |
|---|---|---|---|---|
| `normal_traffic.py` | `normal_browsing` / `normal` | Sequential HTTP GETs, random 2–5 s delay | 1–100 requests (default 20); `http(s)://` target required | `data/simulator/ground_truth.csv` (append) |
| `http_burst.py` | `http_burst` / `unusual` | Rapid HTTP GETs | 1–100 requests (default 50); interval 0.1–5 s (default 0.2) | `data/simulator/ground_truth.csv` (append) |
| `failed_logins.py` | `failed_ssh_logins` / `unusual` | SSH attempts as `sentinel_invalid_user` | 1–10 attempts (default 5); interval 2–10 s (default 3) | `data/simulator/ssh_attempts.csv` (append) |
| `port_scan.py` | `port_scan` / `unusual` | Nmap TCP-connect scan of 7 ports | Fixed port list, slow timing, 60 s host timeout | `data/simulator/port_scan.csv` (append) |
| `outbound_traffic.py` | four scenarios, mixed labels | Outbound HTTP(S) from the machine it runs on | Fixed list of public test endpoints | `outbound_ground_truth.csv` in the **current directory** |

All HTTP requests identify themselves with an `OxCart-Sentinel-…` user agent.
Each row is flushed to disk as it is made, so partial runs are still recorded.

### Details and design reasoning

**Normal traffic.** Provides the "boring" baseline: human-paced, one request at
a time. Recorded: 20 requests, all HTTP 200.

**HTTP burst.** Tests volume/rate-based detection. Recorded: two runs of 50
requests, all HTTP 200 — the first over ~51 s, the second over ~16 s (a faster
interval). The notes mention a 100-request test as well; no single 100-request
run appears in the ground-truth file.

**Failed SSH logins.** Uses an invalid username with `BatchMode=yes` and
**public-key authentication only** (password and keyboard-interactive disabled).
It therefore tests detection of *invalid-user authentication attempts*, **not a
password brute-force attack**. Recorded: 5 attempts, each exit code 255,
"Permission denied (publickey)". **Wazuh detected this activity** (rule 5710,
level 5). Requires an OpenSSH client; the script's error message refers to the
Windows client because it was developed on Windows.

**Port scan.** Nmap flags: `--unprivileged -sT -Pn -n -T2 --max-retries 1
--scan-delay 300ms --host-timeout 60s`, ports `22, 80, 443, 3306, 3389, 8080,
8443`. The scan is deliberately slow ("low and slow") so it tests whether
detection survives reduced intensity, and uses a connect scan so it needs no
elevated privileges. Per the notes, Suricata/Wazuh produced scan-related
alerts. Recorded: three scans × 7 ports = 21 rows. ⚠️ **All 21 rows report the
port as `open`, including 3306 and 3389.** That is unexpected for the
documented lab and has not been explained (candidates include something
between the scanner and target answering connections, or Security Group
rules that differ from what is documented). Do not read it as evidence that
those services are exposed.

**Outbound traffic.** Run from the bastion to test *egress* visibility, which
inbound-focused signature rules tend to miss:

| Scenario | Label | Behaviour | Recorded |
|---|---|---|---|
| `normal_outbound` | normal | 5 requests, 8–12 s apart | 5 |
| `connection_burst` | unusual | 12 requests to one endpoint, 1 s apart | 12 |
| `destination_diversity` | unusual | 1 request to each of 3 different hosts | 3 |
| `large_download` | unusual | One download of 262,144 bytes (256 KB) | 1 |

All 21 requests succeeded (no errors). **Some of this traffic was detected and
some was not**; which scenarios fall into which group is not recorded in the
repository. That mixed outcome is the key finding: existing IDS rules do not
automatically catch every unusual traffic pattern.

### About the labels

`normal` / `unusual` are labels the author assigned **by scenario**. "Unusual"
means "deliberately different from the baseline", not "malicious" and not "a
confirmed detection". For example, three requests to three different hosts is
labelled `unusual` because it tests destination diversity, although it is
benign in isolation.

## 2. Custom Suricata rule and web-request tests

A custom rule (SID 1000001, revision 5) was added to Suricata on the bastion to
check that a simple SQL-injection pattern is detected and forwarded to Wazuh:

```text
alert http any any -> any any (msg:"OxCart SQL Injection test"; flow:established,to_server; http.uri.raw; content:"%27%20OR%20%27"; nocase; sid:1000001; rev:5;)
```

The rule matches the URL-encoded sequence `' OR '` in the raw request URI on
established, client-to-server HTTP flows.

Requests tested: SQL-injection-like URIs, XSS-like URIs and sensitive-file
URIs. Observed (per notes):

- Suricata detected the tested requests and forwarded the alerts to Wazuh.
- The Suricata action was `allowed` — the rule alerts but does not block.
- Nginx returned **HTTP 404**.

**What this demonstrates:** detection and alert forwarding through the
Suricata → Wazuh pipeline. **What it does not:** successful exploitation,
vulnerability in the application, or automatic blocking. No script for these
web-request tests is stored in this repository, and the rule file itself is not
included.

## 3. Ground-truth files (summary)

| File | Rows | Contents | Dates (UTC) |
|---|---:|---|---|
| `ground_truth.csv` | 120 | 20 `normal_browsing`, 100 `http_burst` | 2026-11-16 |
| `ssh_attempts.csv` | 5 | `failed_ssh_logins` | 2026-11-16 |
| `port_scan.csv` | 21 | `port_scan`, 3 runs × 7 ports | 2026-11-16 and 2026-11-19 |
| `outbound_ground_truth.csv` | 21 | outbound scenarios (table above) | 2026-11-19 |

These files contain the lab's **public IP address** and are therefore not
committed.

**Important limitation:** the VPC Flow Log data processed so far was captured on
2026-11-23, after all of these runs. **None of this labelled activity appears in
the current feature table**, so the simulators have not yet produced labelled
AWS training data. Re-running them *inside* a longer Flow Log capture window is
a prerequisite for supervised use of this ground truth.

## 4. What was learned

- A signature IDS and a host-based detector see different things: invalid-user SSH attempts were caught by Wazuh's log analysis, while scan and web patterns came from Suricata.
- Detection depends on the rules in place. Egress patterns in particular were only partly detected, which motivates behavioural (ML) detection.
- Slowing a scan down (T2, 300 ms delay) did not prevent alerts in this lab, but one configuration is not a general result.
- Ground truth must overlap the telemetry window in time, or it is unusable for labelling.

## 5. Suggested improvements

1. Record, per scenario, whether Suricata, Wazuh, both or neither alerted (rule/SID and level), in a results table committed to the repo.
2. Make `outbound_traffic.py` write to `data/simulator/` like the others.
3. Save the web-request test script and the Suricata rule file (sanitised).
4. Investigate the all-`open` port-scan result.
5. Run simulators during the next Flow Log capture, with start/stop times logged.
