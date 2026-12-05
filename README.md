# Homelab Orchestrator: Architecture Overview

Homelab Orchestrator is a self-hosted web application for running infrastructure on your own hardware. An operator adds a hypervisor host, the system hardens it, and services are then deployed from a catalog in the web UI. Each deployment creates virtual machines or containers, wires up DNS and ingress, and stores the generated credentials in a secret store.

The system is a TypeScript monorepo. A React web UI talks to an Express API. Long-running work (deployments, backups, rotations, scans) runs as queued jobs on Redis, and all state lives in PostgreSQL. Infrastructure is provisioned with OpenTofu against the Proxmox API, configured with cloud-init and Ansible, and exposed through Cloudflare Tunnel. Secrets live in OpenBao, and users sign in locally or through Keycloak (OIDC).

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

- **Control plane design:** a stateless API with queued, cancellable jobs and a catalog of declarative service definitions (349 definitions at the time of writing).
- **Infrastructure as code from a web UI:** each deployment runs OpenTofu in its own workspace, then completes configuration over SSH with short-lived keys.
- **Secret handling as a first-class concern:** secrets are generated, not typed in; they are stored in a secret store with scoped access, and service VMs read only their own secrets through an agent.
- **Multi-tenancy:** organisation-scoped data and role-based access enforced by shared middleware and a repository layer.
- **Supply chain controls:** pinned dependencies and images, SBOM generation, image scanning, signed images and provenance attestations.
- **Operations:** written SLO, RPO and RTO targets, point-in-time recovery for the database, incident runbooks and an Architecture Decision Record (ADR) log.

## Source code and reviewer quick starts

The code is public. Each repository has a **Reviewer quick start** section that runs on a laptop without the Proxmox, OpenBao, Keycloak or Cloudflare infrastructure, and marks what requires real infrastructure.

| Repository | What it is | What a reviewer can run locally |
| --- | --- | --- |
| [homelab-orchestrator](https://github.com/bozsikarmand/homelab-orchestrator#reviewer-quick-start) | API, web UI, job workers, service catalog | All Vitest suites (about 1,650 cases), typecheck and lint; a Docker demo stack with stubbed Proxmox and OpenBao and a seeded demo admin; migration parity; deploy-chain dry run; OpenTofu validate; Playwright end-to-end tests against the stubs |
| [homelab-core](https://github.com/bozsikarmand/homelab-core#reviewer-quick-start) | Shared OpenTofu modules, cloud-init and provisioner scripts | Python unit tests for the provisioners (about 330 cases), OpenTofu fmt and validate, script lint |
| [homelab-docs](https://github.com/bozsikarmand/homelab-docs#reviewer-quick-start) | User and operations guide (VitePress, English and Hungarian) | Site build with dead-link check |
| homelab-architecture (this repository) | Design documentation | The publication gate: `python3 scripts/publish-gate.py` |

Not runnable without real infrastructure: deploying services (Proxmox API, OpenTofu apply, SSH), production secret handling in OpenBao, Keycloak sign-in, Cloudflare DNS and tunnels, and the container build, signing and scanning jobs that run on self-hosted GitLab runners. The public repositories mirror the GitLab originals; GitHub Actions runs the infrastructure-free checks listed above.

## Documentation

- [Architecture](docs/architecture.md): components and how they communicate
- [Provisioning](docs/provisioning.md): how a service instance is created
- [Secrets](docs/secrets.md): storage, access and rotation model
- [Supply chain](docs/supply-chain.md): the CI pipeline
- [Decisions](docs/decisions.md): summary of the ADRs
- [Operations](docs/operations.md): SLOs, backup, HA and incident response
- [Testing](docs/testing.md): test strategy and measured test counts

Before every publication `scripts/publish-gate.py` checks all files for IP addresses, ports, domain names, IDs, variable names and secret-store paths, and against a deny list built at run time from the private repositories. It must report zero findings.

Documentation license: [CC BY 4.0](LICENSE).

Built with AI assistance (Claude Code); I designed the architecture and reviewed every change. This repository documents the design; the code is in the repositories listed above.
