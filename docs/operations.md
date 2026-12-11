**English** · [Magyar](operations.hu.md)

# Operations

A summary of the operational model: targets, backups, recovery, high availability and incident response.

## Service level targets

The SLO document sets these targets:

| Target | Value |
| --- | --- |
| Availability SLO | 99.5 % monthly uptime |
| Error budget | About 3.6 hours per month |
| RPO (maximum data loss) | 24 hours |
| RTO (maximum time to restore) | 4 hours |

The incident response runbooks add detection and repair objectives:

| Objective | Value | Basis |
| --- | --- | --- |
| MTTD | 5 minutes | Health checks and monitoring alerts |
| MTTR | 30 minutes | Single-service failures such as an API or Redis restart |

The targets are reviewed quarterly or after significant architecture changes. Changes that affect the deployment model or backup strategy are recorded as an ADR.

## Monitoring and alerts

- The API exposes liveness and readiness endpoints. Readiness includes the health of the secret store.
- Prometheus alert rules cover three conditions: the newest successful backup of a schedule is older than its interval plus a grace period; PostgreSQL, Redis or OpenBao is unreachable from the orchestrator for more than two minutes; the API 5xx rate exceeds 1 % over five minutes.
- Monthly error budget use is reviewed in an operations retrospective.

## Backups

- Scheduled backups run as jobs in the orchestrator and are written with restic, encrypted.
- Daily schedules cover the orchestrator database, infrastructure state and the secret store.
- Other backup types cover VM snapshots, service data and application-specific backups.
- A daily cleanup job prunes snapshots using each schedule's retention (default 28 days).
- Job handlers also exist for backup verification, restore drills, integrity reports and replication.

## Point-in-time recovery (PITR)

The orchestrator database supports point-in-time recovery:

- A weekly base backup taken with `pg_basebackup`.
- Continuous WAL archiving to a dedicated volume. The archive is included in each base backup snapshot.
- Restore: stop the API, restore the base backup snapshot, configure a recovery target time, start PostgreSQL, let it replay WAL and promote, then restart the stack.

PITR covers only the orchestrator's own database. Service VM data uses the VM snapshot, service data and application-specific backups.

## Database migrations

- Schema changes are Prisma migrations. The container entrypoint applies pending migrations before the server starts.
- Prisma does not produce down migrations, so every migration needs a hand-written rollback script, tested in staging before release.
- CI applies all migrations to a throwaway database and checks that the result matches the schema.
- Already applied migrations are never edited; changes go into new migrations.

## High availability

- The baseline is a single-VM compose stack (ADR-004).
- An HA compose overlay runs two or more API and web replicas behind an nginx load balancer. API replicas are stateless and BullMQ job locks prevent two replicas from running the same job.
- In production, PostgreSQL and Redis run as separate datastore VMs. A multi-node Redis cluster is deployed.

## Incident response

**Severity levels**

| Level | Meaning |
| --- | --- |
| SEV-1 | Complete unavailability or risk of data loss |
| SEV-2 | Major feature degradation |
| SEV-3 | Minor degradation or a security investigation |

**Process:** detect (readiness checks, alerts, user reports), triage and assign a severity, communicate in the incident channel, mitigate first and investigate after, resolve. SEV-1 and SEV-2 incidents get a post-mortem within 48 hours.

**Runbooks exist for:**

- database corruption, restored through PITR
- total loss of the orchestrator VM, rebuilt from backups
- secret store unseal failure
- a compromised administrator account
- a failed migration
- suspicious API activity, investigated through the audit log

**Drills:** a tabletop or staging exercise at least quarterly for database point-in-time restore, full rebuild from backup and secret store unseal. The runbooks are updated after each drill or real incident.

## Access model

- Public web interfaces are reached only through Cloudflare Tunnel, behind Cloudflare Access with MFA. No inbound ports are opened on the network edge.
- Internal services are reachable only through a VPN or SSH through a jump host.
- SSH is key-only.
