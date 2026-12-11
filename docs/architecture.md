**English** · [Magyar](architecture.hu.md)

# Architecture

This document describes the components of the orchestrator and how they communicate. It covers the supported production baseline and the high-availability overlay.

## Components

| Component | Role |
| --- | --- |
| Web UI | React single-page application built with Vite. Dashboard, server management, service marketplace, job history and logs, settings. Deploy forms are rendered from the service catalog schemas. Three locales: English, Hungarian formal and Hungarian informal. |
| API | Express application in TypeScript. REST endpoints, WebSocket for live job progress, request validation with Zod, an audit log for security-relevant actions, an OpenAPI description. |
| Job workers | BullMQ workers that run inside the API process. They execute deployments, destroys, start and stop, server adoption and hardening, backups and restore drills, secret and key rotation, scans and other scheduled tasks. |
| PostgreSQL | System of record: users, organisations, servers, services, jobs, settings, audit log. Accessed through Prisma. Schema changes are Prisma migrations. |
| Redis | Job queue for BullMQ and shared state between API replicas. |
| OpenBao | Secret store. KV v2 holds service and platform secrets. Transit encrypts sensitive configuration values stored in PostgreSQL. |
| Keycloak | Identity provider for OIDC sign-in, alongside local bootstrap accounts. |
| Proxmox VE | Hypervisor. The API drives it through OpenTofu modules and the Proxmox API. |
| Service catalog | A package of declarative service definitions (YAML plus an optional OpenTofu module each) and an application catalog. |
| Ansible playbooks | Hardening playbooks for the hypervisor host and the guest operating system. |
| Cloudflare | DNS records, tunnel ingress and Access applications, configured by the API after deployments. |

The API source also contains provider modules for Proxmox, Hetzner, DigitalOcean and bare-metal servers behind a common provider registry.

## Communication

```mermaid
flowchart TB
    browser([Browser])
    subgraph edge[Ingress]
        tunnel[Cloudflare Tunnel<br/>and Access]
        proxy[Reverse proxy]
    end
    subgraph stack[Orchestrator compose stack]
        web[Web container]
        api[API container<br/>routes, services, repositories]
        workers[BullMQ workers<br/>same process as API]
    end
    pg[(PostgreSQL)]
    redis[(Redis)]
    bao[OpenBao]
    kc[Keycloak]
    tofu[OpenTofu workspaces]
    pve[Proxmox API]
    vm[Service VM]
    agent[OpenBao Agent<br/>on the VM]

    browser --> tunnel --> proxy --> web
    web -->|REST, WebSocket| api
    api -->|enqueue| redis
    redis -->|dequeue| workers
    api -->|Prisma| pg
    workers -->|Prisma| pg
    api -->|OIDC token validation| kc
    api -->|read secrets, Transit| bao
    workers -->|write generated credentials| bao
    workers -->|init, apply, destroy| tofu --> pve --> vm
    workers -->|SSH with short-lived key| vm
    workers -->|DNS, tunnel ingress| tunnel
    agent -->|AppRole, own path only| bao
    agent --> vm
```

Main paths:

1. **User requests.** The browser reaches the web UI through the ingress. The UI calls the API over REST and receives live job progress over WebSocket.
2. **Jobs.** A request that changes infrastructure creates a job row in PostgreSQL and enqueues it in Redis. A worker picks it up, streams log lines and progress to the job logger, and records the result. Jobs can be cancelled; cancellation is wired to the running OpenTofu process.
3. **Provisioning.** Workers run OpenTofu against the Proxmox API in a per-organisation, per-service workspace, then connect to the new VM over SSH to collect credentials and run post-deploy steps. See [provisioning.md](provisioning.md).
4. **Secrets.** The API reads platform secrets from the configured secret backend at container start, and stores generated service credentials there after deployments. VMs read their own secrets through an agent. See [secrets.md](secrets.md).
5. **Identity.** Local accounts and Keycloak (OIDC) users both end up with the same cookie-based session. See ADR-001 in [decisions.md](decisions.md).

## Layering inside the API

The API is split into layers, and the dependency rules are enforced in CI with dependency-cruiser:

| Layer | Rule |
| --- | --- |
| providers | Leaf layer, no imports from application layers |
| repositories | Data access only, no imports from services, routes, jobs or middleware |
| services | Must not import routes or middleware |
| routes | Must not call jobs directly |
| lib | Must not import application layers |

In the web app, shared components, hooks and library code must not import page modules.

## Multi-tenancy and access control

All organisation-scoped tables carry an organisation foreign key. Route middleware resolves the caller's active organisation and role (owner, admin, member, viewer). Bulk actions verify that every referenced resource belongs to the active organisation. A repository layer centralises database queries so authorisation logic is not repeated in each route.

## Deployment topologies

**Baseline (supported production).** One API container and one web container run as a compose stack on a single VM. In the production setup, PostgreSQL and Redis run as external datastores on their own VMs. A development compose file runs PostgreSQL and Redis as local containers.

**HA overlay.** An additional compose file removes fixed container names, scales API and web to two or more replicas each, and adds an nginx load balancer. API replicas are stateless; every replica runs job workers, and BullMQ job locks ensure that one replica runs a given job at a time.

```mermaid
flowchart LR
    lb[nginx load balancer]
    lb --> w1[web replica]
    lb --> w2[web replica]
    lb --> a1[API replica + workers]
    lb --> a2[API replica + workers]
    a1 --> pg[(PostgreSQL)]
    a2 --> pg
    a1 --> r[(Redis)]
    a2 --> r
```

See [operations.md](operations.md) for backup, recovery and availability targets.
