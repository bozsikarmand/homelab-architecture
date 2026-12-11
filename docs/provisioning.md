**English** · [Magyar](provisioning.hu.md)

# Instance Provisioning

This document covers three levels of provisioning:

1. **Service deployment:** how one catalog service becomes a running VM (implemented).
2. **Full stack deployment:** how a complete environment is brought up from an empty hypervisor (implemented as operator scripts).
3. **Instance secret bootstrap at product scale:** how new customer instances get their first secrets (ADR-006, status: proposed).

## 1. Service deployment

A service is described by a YAML definition in the catalog: variables shown in the deploy form, resource requirements, dependencies, the OpenTofu module to run, the outputs to capture and post-deploy actions. Form fields marked as passwords are routed to the secret store and are generated when the definition asks for it.

When a user confirms a deployment, the API creates a job and a worker runs these steps:

1. Prepare a dedicated OpenTofu workspace for the organisation and service, the state backend, the provider configuration and an ephemeral SSH key pair.
2. Resolve the effective service configuration (global and organisation defaults, dependencies).
3. Build the OpenTofu variables and write them as JSON. JSON is used instead of HCL so that user-supplied strings cannot inject configuration.
4. Run `init` and `apply` against the Proxmox API. The VM boots with cloud-init.
5. Remove provider credential files from the workspace as soon as OpenTofu is done.
6. Read outputs and store the VM address and ID on the service record.
7. Collect generated credentials over SSH and store them in the secret backend.
8. Run post-deploy hooks: install the secret agent, register dynamic database credentials where applicable, configure Keycloak, OpenBao or Traefik integration when those services are deployed, and create Cloudflare DNS and tunnel ingress.
9. Destroy the ephemeral SSH key pair.

Two alternative paths exist: adopting an existing VM without recreating it, and deploying a service as a container on a shared container host.

```mermaid
sequenceDiagram
    autonumber
    actor U as Operator
    participant W as Web UI
    participant A as API
    participant Q as Redis queue
    participant J as Job worker
    participant T as OpenTofu
    participant P as Proxmox
    participant V as Service VM
    participant S as Secret store
    participant C as Cloudflare

    U->>W: Choose service, fill deploy form
    W->>A: Create deployment
    A->>Q: Enqueue job
    Q->>J: Deliver job
    J->>J: Prepare workspace, ephemeral SSH key
    J->>T: Write variables (JSON), init, apply
    T->>P: Create VM from module
    P->>V: Boot with cloud-init
    V->>V: Create agent user and directories, install agent binary
    T-->>J: Outputs (address, VM ID)
    J->>J: Delete provider credential files
    J->>V: SSH: collect generated credentials
    J->>S: Store service credentials
    J->>V: SSH: deliver agent credentials and config
    V->>S: Agent authenticates, reads own secrets
    J->>C: DNS record and tunnel ingress
    J->>J: Destroy ephemeral SSH key
    J-->>W: Progress and logs over WebSocket
```

**How the agent credentials reach the VM.** For modules prepared through cloud-init, cloud-init only sets the VM up for the secret agent (a system user, directories and the binary). The agent credential and configuration are then delivered by the deploy engine over SSH after the VM is up, so that credential is not placed in the hypervisor's cloud-init user data or in the OpenTofu state. Some service modules install the agent during the OpenTofu run instead.

## 2. Full stack deployment

A complete environment is deployed by an operator script from a workstation:

1. The script creates a temporary bootstrap VM on the hypervisor.
2. It syncs the infrastructure module repository and the orchestrator repository to the bootstrap VM.
3. The bootstrap VM runs the deployment phases as tiered parallel batches (foundation, then the source control stack, then consumers). A failed phase stops later tiers.
4. OpenTofu workspace states are backed up into an encrypted restic repository on the workstation.
5. The bootstrap VM is destroyed at the end.

A CI gate checks that the declared phase graph matches the phase functions and runs the whole chain in a dry-run mode, with every remote operation stubbed.

**Optional install-time disk encryption (ADR-005).** VMs can opt in to full-disk encryption. Such a VM is created stopped with a virtual TPM, installed onto LUKS by the OS installer from a kickstart file, and then finalized: the encryption is verified, the boot order is switched to the disk, the install media that carried the passphrase is deleted, an unattended reboot is proven and the recovery key is escrowed in the secret store. The per-service cloud-init flow is unchanged.

## 3. Instance secret bootstrap at product scale (ADR-006, proposed)

ADR-006 addresses a future multi-customer model. It is **proposed, not implemented**. The parts that already exist are noted.

Already in place:

- Per-instance secrets (secret store root and unseal material, database passwords, token signing secrets, disk recovery keys, CI variables) are generated inside each instance during each deploy cycle.
- Per-tenant secrets are kept per organisation inside the instance, in the instance's own secret backend.
- Secret rotation follows one lifecycle: preflight the old credential, generate, verify against the real consumer, distribute, revoke, post-verify.

Proposed:

- **Boundary rule:** instance secrets never leave the instance's trust boundary. The operator's password manager holds only operator cold-start material.
- **Backend matrix:** OpenBao, Infisical and Bitwarden Secrets Manager stay supported side by side behind one store and fetch contract.
- **Profile A, hosted instances:** a provisioning pipeline creates the per-instance project and items through the chosen backend's API, generates bootstrap secrets, seeds the instance and gives the workstation a scoped token. No manual steps.
- **Profile B, on-premises instances:** the instance generates all its secrets at first boot. The workstation receives them over a one-time channel with no third party, for example an encrypted file per customer. After bootstrap the instance's own store is authoritative.

```mermaid
sequenceDiagram
    autonumber
    participant O as Operator workstation
    participant B as Operator secret backend
    participant I as New instance
    participant IS as Instance secret store

    rect rgb(235, 242, 250)
    Note over O,IS: Profile A, hosted (proposed)
    O->>B: Create per-instance project via API
    O->>O: Generate instance bootstrap secrets
    O->>I: Seed instance
    I->>IS: Instance secrets stored locally
    B-->>O: Scoped token for this instance
    end

    rect rgb(245, 245, 235)
    Note over O,IS: Profile B, on-premises (proposed)
    I->>IS: Generate all secrets at first boot
    I-->>O: One-time sealed handover, no third party
    O->>O: Keep break-glass material only
    end
```

Open questions recorded in the ADR: the cost of one secret store per instance at scale, the shape of per-instance projects in the operator backend, and break-glass ergonomics for on-premises customers.
