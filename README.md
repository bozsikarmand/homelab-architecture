**English** · [Magyar](README.hu.md)

# Homelab Orchestrator: Architecture Overview

This repository documents the design of Homelab Orchestrator. It holds documentation and diagrams only; the code lives in private repositories.

Homelab Orchestrator is a self-hosted web application for running infrastructure on your own hardware. An operator adds a hypervisor host, the system hardens it, and services are then deployed from a catalogue in the web UI. Each deployment creates virtual machines or containers, wires up DNS and ingress, and stores the generated credentials in a secret store.

The system is a TypeScript monorepo. A React web UI talks to an Express API. Long-running work (deployments, backups, rotations, scans) runs as queued jobs on Redis, and all state lives in PostgreSQL. Infrastructure is provisioned with OpenTofu against the Proxmox API, configured with cloud-init and Ansible, and exposed through Cloudflare Tunnel. Secrets live in OpenBao, and users sign in locally or through Keycloak (OIDC).

**Status:** active, 2026. Public, design documentation only.

```mermaid
flowchart LR
    user([Operator browser])
    subgraph orchestrator[Orchestrator stack]
        web[Web UI<br/>React + Vite]
        api[API<br/>Express + job workers]
    end
    pg[(PostgreSQL)]
    redis[(Redis<br/>job queue)]
    bao[OpenBao<br/>secret store]
    kc[Keycloak<br/>identity provider]
    pve[Proxmox VE<br/>hypervisor API]
    vms[Service VMs<br/>and containers]
    cf[Cloudflare<br/>DNS, Tunnel, Access]

    user --> cf --> web
    web -->|REST + WebSocket| api
    api --> pg
    api --> redis
    api -->|KV + Transit| bao
    api -->|OIDC| kc
    api -->|OpenTofu| pve
    pve --> vms
    api -->|SSH, post-deploy| vms
    api -->|DNS and tunnel config| cf
    vms -->|agent reads own secrets| bao
```

## Tech stack

| Layer | Technology |
| --- | --- |
| Runtime | Node.js, TypeScript |
| Monorepo | pnpm workspaces, Turborepo |
| Frontend | React, Vite, Tailwind CSS, React Router, TanStack Query, react-i18next, xterm.js |
| Backend | Express, Prisma, Zod, BullMQ, ioredis, pino, ssh2, openid-client, argon2 |
| Data | PostgreSQL, Redis |
| Secrets | OpenBao (KV v2 and Transit); Infisical and Bitwarden Secrets Manager as alternative backends |
| Identity | Local accounts with TOTP MFA, Keycloak (OIDC) |
| Infrastructure | Proxmox VE, OpenTofu, cloud-init, Ansible |
| Ingress | Cloudflare Tunnel and Access, Traefik |
| Containers | Podman / Docker Compose, nginx load balancer for the HA overlay |
| Testing | Vitest, Testing Library, Supertest, Playwright, utPLSQL (Oracle APEX modules) |
| CI/CD | GitLab CI, Trivy, cosign, CycloneDX SBOM, SLSA provenance, Renovate |
| Code quality | ESLint, Prettier, madge, dependency-cruiser, knip, SonarQube (optional) |

## What this shows

- **Control plane design:** a stateless API with queued, cancellable jobs and a catalogue of declarative service definitions (349 definitions at the time of writing).
- **Infrastructure as code from a web UI:** each deployment runs OpenTofu in its own workspace, then completes configuration over SSH with short-lived keys.
- **Secret handling as a first-class concern:** secrets are generated, not typed in. They are stored in a secret store with scoped access, and service VMs read only their own secrets through an agent.
- **Multi-tenancy:** organisation-scoped data and role-based access, enforced by shared middleware and a repository layer.
- **Supply chain controls:** pinned dependencies and images, SBOM generation, image scanning, signed images and provenance attestations.
- **Operations:** written SLO, RPO and RTO targets, point-in-time recovery for the database, incident runbooks and an Architecture Decision Record (ADR) log.

## Documentation

- [Architecture](docs/architecture.md): components and how they communicate
- [Provisioning](docs/provisioning.md): how a service instance is created
- [Secrets](docs/secrets.md): storage, access and rotation model
- [Supply chain](docs/supply-chain.md): the CI pipeline
- [Decisions](docs/decisions.md): summary of the ADRs (ADR-001 to ADR-006)
- [Operations](docs/operations.md): SLOs, backup, HA and incident response
- [Testing](docs/testing.md): test strategy and measured test counts

## Source code and reviewer quick starts

The code repositories are private, because the platform may become a product. Reviewers can get access on request. Each repository has a **Reviewer quick start** section that runs on a laptop without the Proxmox, OpenBao, Keycloak or Cloudflare infrastructure, and marks what needs real infrastructure.

| Repository | What it is | What a reviewer can run locally |
| --- | --- | --- |
| homelab-orchestrator (private) | API, web UI, job workers, service catalogue | All Vitest suites (about 1,650 tests), typecheck and lint; a Docker demo stack with stubbed Proxmox and OpenBao and a seeded demo admin; migration parity; deploy-chain dry run; OpenTofu validate; Playwright end-to-end tests against the stubs |
| homelab-core (private) | Shared OpenTofu modules, cloud-init and provisioner scripts | Python unit tests for the provisioners (about 330 tests), OpenTofu fmt and validate, script lint |
| homelab-docs (private) | User and operations guide (VitePress, English and Hungarian) | Site build with dead-link check |
| homelab-architecture (this repository) | Design documentation | The publication gate (below) |

Not runnable without real infrastructure: deploying services (Proxmox API, OpenTofu apply, SSH), production secret handling in OpenBao, Keycloak sign-in, Cloudflare DNS and tunnels, and the container build, signing and scanning jobs that run on self-hosted GitLab runners. The GitHub copies mirror the GitLab originals; GitHub Actions runs the infrastructure-free checks listed above.

## Publication gate

Decision: nothing environment-specific may reach this public repository. Reason: the design is meant to be shared, the environment is not.

`scripts/publish-gate.py` checks every text file for IP addresses and CIDR ranges, host and port pairs, domain names, UUIDs, long hex IDs, e-mail addresses, environment-style variable names and secret-store paths. Given paths to the private repositories, it also builds a deny list from them at run time and never writes that list to disk. It must report zero findings before every publication.

Requirements: Python 3 (CI uses 3.12), no third-party packages.

```bash
python3 scripts/publish-gate.py                      # generic patterns only (what CI runs)
python3 scripts/publish-gate.py ../homelab-core ...  # plus the deny list from the private repositories
```

`.github/workflows/publish-gate.yml` runs the generic check on every push to `main`, on pull requests and on demand.

## Layout

```
docs/                     design documents (see Documentation)
scripts/publish-gate.py   publication gate
.github/workflows/        CI for the publication gate
LICENSE                   all rights reserved
```

## Licence

All rights reserved ([LICENSE](LICENSE)). The documentation and diagrams are published for reference and review; copying or reuse needs the author's written consent. The source code of the system is private. Copies obtained before 11 December 2026 remain under CC BY 4.0, the licence they were published with.

## Author

Armand Viktor Bozsik. Built with AI assistance (Claude Code); I designed the architecture and reviewed every change.
