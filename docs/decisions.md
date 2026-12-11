**English** · [Magyar](decisions.hu.md)

# Architecture Decisions

The project keeps Architecture Decision Records (ADRs). Each section below summarises one ADR in three parts. Status values follow the ADR log.

| ADR | Title | Status |
| --- | --- | --- |
| ADR-001 | Authentication model | Accepted |
| ADR-002 | Secret storage | Accepted |
| ADR-003 | Multi-tenancy | Accepted |
| ADR-004 | Deployment architecture | Accepted |
| ADR-005 | Per-VM disk encryption | Accepted (revised) |
| ADR-006 | Instance provisioning secret bootstrap | Proposed |

## ADR-001: Authentication model

**Context.** The system needs a local administrator that works even when single sign-on is misconfigured, and it also needs enterprise single sign-on. It should not store long-lived passwords for SSO users, it should support MFA for local accounts, and it should use short-lived access tokens with rotating refresh tokens.

**Decision.** Two modes that end in the same session type. Local accounts use argon2 password hashes and optional TOTP. SSO users sign in through Keycloak (OIDC) and are created or linked to a local user record. Both receive access tokens in httpOnly cookies, and refresh tokens are stored hashed in PostgreSQL. MFA is a separate step: after the password check the user gets a restricted token that can only reach the MFA verification endpoint.

**Consequence.** Local credentials remain, protected by rate limiting, a breached-password check and MFA that organisations can make mandatory. Linking SSO users by verified email means the identity provider must guarantee email integrity. Cookies keep tokens out of URLs and logs.

## ADR-002: Secret storage

**Context.** The system handles database passwords, API tokens, TLS keys and cloud credentials. Plain environment files or unencrypted database columns would turn one compromise into a total loss. The store must encrypt at rest, support scoped access and run without cloud dependencies.

**Decision.** Runtime secrets live in OpenBao KV v2. The orchestrator uses a scoped token, never the root token, and downscopes it automatically on first use. Each service VM gets its own AppRole that reads only its own path. Sensitive configuration values in the database are encrypted with OpenBao Transit.

**Consequence.** Secret store availability becomes a dependency, so the readiness probe checks it. A previous static encryption key was removed entirely; the remaining bootstrap secrets are provided as container secret files. Access logging and rotation rules are handled by OpenBao policies and audit devices. Details: [secrets.md](secrets.md).

## ADR-003: Multi-tenancy

**Context.** The platform started with a single administrator. Serving several organisations requires data isolation per organisation, role-based access control, and authorisation that is applied the same way in routes and in job handlers.

**Decision.** One shared database with row-level organisation scoping. Every organisation-scoped table has an organisation foreign key. Reusable middleware resolves the active organisation and role (owner, admin, member, viewer). Bulk actions check every referenced resource. Platform administrators manage global configuration but see organisation data only within their active organisation. A repository layer centralises queries.

**Consequence.** Isolation is enforced in the application layer, backed by middleware, repository helpers and authorisation tests, and it requires careful query review. Operations stay simple with one database. Database-per-tenant or schema-per-tenant remain options if isolation needs grow.

## ADR-004: Deployment architecture

**Context.** The orchestrator began as a single-VM compose stack for personal use. Production use and a future high-availability setup needed a documented, reproducible architecture.

**Decision.** The single-VM compose stack is the supported production baseline. A target HA architecture is documented: replicated PostgreSQL, Redis Sentinel or Cluster, several stateless API instances behind a load balancer, shared state in Redis and a remote infrastructure state backend with locking. Images are pinned by digest and built with a checksum-verified OpenTofu binary. CI runs lint, typecheck, unit tests, SBOM generation, container builds and security scans.

**Consequence.** Operators can deploy on one VM today and know the migration path. Remaining in-memory state has to move to Redis before horizontal scaling, and local infrastructure state has to move to a remote backend for team use.

## ADR-005: Per-VM disk encryption

**Context.** VM disks on the hypervisor are ordinary volumes, so anyone with access to the host storage or its backups could read them offline. The threat model covers both a compromised host and exposure of storage or backups. VMs must restart unattended, so a passphrase at every boot is not acceptable.

**Decision.** Opt-in, per-VM full-disk encryption with LUKS2, unlocked automatically through a per-VM virtual TPM. The first version converted running VMs after creation. It was revised to install-time encryption: the OS installer installs the VM onto LUKS from a kickstart file, then a finalize step verifies the encryption, switches the boot order, deletes the install media that held the passphrase, proves an unattended reboot and escrows a random recovery passphrase in the secret store. The revision was made because the conversion approach kept surfacing new defects in a hand-built boot chain, while the installer path is the standard, tested one.

**Consequence.** Kickstart installs take longer per VM than the conversion did. In-guest backups are unaffected. Host-level snapshots of encrypted disks are ciphertext and need the matching virtual TPM state to restore. Destroy flows remove the TPM state together with the disks. Host-level storage encryption is a separate, later step.

## ADR-006: Instance provisioning secret bootstrap (proposed)

**Context.** The project is moving toward a multi-customer model with hosted and on-premises instances. Manual onboarding of secrets through the operator's password manager does not scale, and on-premises customers cannot accept their bootstrap secrets passing through the vendor's cloud password manager. Per-instance secrets are already generated inside each instance.

**Decision (proposed).** Instance secrets never leave the instance's trust boundary. Several secret backends stay supported side by side. Hosted instances are provisioned programmatically through the chosen backend's API with no manual steps. On-premises instances generate their secrets at first boot and hand them over once, with no third party involved. Every new secret class uses the standard rotation lifecycle: preflight, generate, verify, distribute, revoke, post-verify.

**Consequence.** A build list of separate changes (the hosted provisioning pipeline, the sealed on-premises bootstrap, per-instance parameters for the rotators). The existing homelab operator flow stays as the reference implementation. Open questions remain about running one secret store per instance at scale. Details: [provisioning.md](provisioning.md).
