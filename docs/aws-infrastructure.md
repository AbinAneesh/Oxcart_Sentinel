# AWS Infrastructure

> **Source of this document.** Everything here is taken from the author's build
> notes. This repository contains **no Terraform, CloudFormation, security-group
> exports, Suricata/Wazuh configuration or IAM policy files**, so none of this
> can be verified from the repo itself. The *data* produced by the
> infrastructure (VPC Flow Logs) is in the pipeline and was checked — see
> [`data-pipeline.md`](data-pipeline.md).
>
> Account IDs, resource IDs, CIDR ranges, public IPs and key names are
> intentionally omitted.

**Region:** `ap-southeast-1` (Singapore)

## 1. Purpose

A small, low-cost cybersecurity lab that serves three goals:

1. A realistic target for controlled attack-style traffic (see [`security-testing.md`](security-testing.md)).
2. A source of real network telemetry (VPC Flow Logs, Suricata, Wazuh).
3. The eventual deployment environment for the OxCart Sentinel model.

## 2. Network topology

```mermaid
flowchart TB
    NET(("Internet")) --> IGW["Internet Gateway"]
    IGW --> BAS

    subgraph VPC["VPC"]
        subgraph PUB["Public subnet"]
            BAS["Bastion<br/>SSH · NAT · Suricata · Wazuh agent"]
        end
        subgraph PRIV["Private subnet"]
            APP["Application server"]
            WAZ["Wazuh server"]
        end
        ICE["Instance Connect Endpoint"]
    end

    BAS -- "SSH" --> APP
    BAS -- "SSH" --> WAZ
    APP -. "outbound via NAT" .-> BAS
    WAZ -. "outbound via NAT" .-> BAS
    ICE -. "managed SSH access" .-> APP
    ICE -.-> WAZ
```

| Component | Role | Notes |
|---|---|---|
| **Public subnet / Internet Gateway** | Internet-facing edge | Hosts only the bastion |
| **Private subnet** | Application and monitoring servers | Not directly exposed to the internet |
| **Bastion host** | Controlled SSH entry point; NAT for private hosts; Suricata sensor | NAT is IPv4 forwarding + iptables `MASQUERADE` |
| **Instance Connect Endpoint** | Additional managed route to private instances | Included in the VPC |
| **Security Groups + NACLs** | Layered traffic filtering | Rules not exported to this repo |

### Why NAT through the bastion?

A managed NAT Gateway has a recurring hourly and data-processing cost that is
disproportionate for a lab. Letting the bastion forward and masquerade traffic
gives the private servers outbound access for package updates and agent
traffic at no extra service cost. The trade-offs: the bastion becomes a single
point of failure, and it carries all forwarded traffic — which also happens to
make it a convenient single place to run Suricata.

## 3. Instances

### Bastion host

- SSH access point to the private instances.
- NAT/forwarding for the private subnet.
- **Suricata 8.0.3** IDS monitoring interface `ens5`; EVE JSON output is forwarded to Wazuh.
- Wazuh agent.

### Application server (private)

- **Nginx** on port 80 reverse-proxying to **Flask** bound to `127.0.0.1:5000` (not reachable except through Nginx).
- **SQLite** database.
- Wazuh agent.
- IAM role `OxCart-S3-Backup-Role` for backups (see §5).

### Wazuh server (private)

- **Wazuh 4.14.7**: Manager, Indexer and Dashboard on one host.
- Agents on the bastion and application server report to it.
- The dashboard is private and reached through an **SSH tunnel**.

## 4. Telemetry configuration

### VPC Flow Logs

| Setting | Value |
|---|---|
| Traffic type | All (accepted and rejected) |
| Maximum aggregation interval | 1 minute |
| Destination | CloudWatch Logs, log group `/oxcart/vpc-flow-logs` |
| Delivery | Dedicated IAM role for log delivery |
| Format | Default (14-field, version 2) |

Why these choices: recording **rejected** traffic is the only way to see
blocked probes (the processed data shows 1,098 of them); the one-minute
interval gives usable time resolution for per-minute behavioural features.

### Suricata → Wazuh

Suricata writes EVE JSON; the Wazuh agent on the bastion forwards it, so IDS
alerts appear in the same dashboard as host alerts. A custom test rule
(SID 1000001) was added for SQL-injection-like URIs — see
[`security-testing.md`](security-testing.md).

## 5. Security controls

| Area | Control |
|---|---|
| Network | Public/private separation; Security Groups and NACLs; private servers not internet-exposed |
| SSH | Public-key authentication only; password authentication disabled; root login restricted |
| Host firewall | UFW / iptables |
| S3 | Block Public Access; bucket-owner-enforced ACLs; SSE-S3 encryption; versioning; HTTPS-only bucket policy |
| IAM | Application-server role limited to the backup path rather than broad S3 access; separate role for Flow Log delivery |
| Audit | CloudTrail enabled |

These are baseline lab controls. They have **not** been independently audited
or penetration-tested beyond the controlled tests in
[`security-testing.md`](security-testing.md).

## 6. Observations from the first Flow Log export

These come from the data, not the notes:

- The bastion's interface is the only one with `REJECT` records — all 1,098 are inbound to it.
- **512 of the 1,098 rejects are internal** (all TCP to the bastion): 270 from the Wazuh server and 242 from the application server. Almost all target ports 443 (396) and 4460 (96). The *cause has not been established* — it may reflect Security Group / NACL rules for host-to-bastion traffic. This is an open item.
- **The other 586 rejects come from 414 distinct external addresses** and are spread across many destination ports; the most frequent is 23 (Telnet, 27 records), followed by "port 0" (12 records: 11 ICMP and 1 GRE, protocols that have no ports), 8080 (9) and assorted high ports. This is typical internet background probing. Rejected probes are not evidence of successful access.
- Note: ports 443 and 4460 dominate the *overall* reject counts only because of the internal traffic above; they are not an external scanning signal.

## 7. Open questions to document

These are gaps in the current write-up, not known faults:

1. How HTTP traffic from the simulators reaches Nginx on a private instance (the simulators target a public address) — the forwarding path is not described in the notes.
2. Why the internal host-to-bastion connections in §6 are rejected.
3. Security Group and NACL rule sets (consider exporting a sanitised summary).
4. Whether a longer Flow Log retention/export routine will be set up (the current export is manual).

## 8. Cost and cleanup note

Running costs come from the three EC2 instances, CloudWatch log ingestion/storage
and S3. Stop instances and review the CloudWatch retention period when the lab
is idle. (Reminder to self; no cost figures are recorded in the project files.)
