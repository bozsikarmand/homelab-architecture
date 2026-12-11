**English** · [Magyar](supply-chain.hu.md)

# Supply Chain: CI Pipeline

CI runs on a self-hosted GitLab instance with self-hosted runners. The GitHub repository is a mirror. This document lists the pipeline stages and jobs as they exist in the pipeline definition.

## Stages and jobs

| Stage | Job | Purpose |
| --- | --- | --- |
| validate | lint | ESLint for the API and web workspaces |
| validate | script-lint | Repository script lint (project lint script) |
| validate | deploy-chain-check | Checks that the deployment phase graph matches the phase functions, enforces the VM memory floor and runs the chain in dry-run mode |
| validate | typecheck | TypeScript type check |
| validate | supply-chain-pinning | No floating tags in the service catalog, no piped remote install scripts without checksum verification |
| validate | malware-scan | Malware scan with YARA rules |
| validate | openapi-sync | Checks that the OpenAPI description is in sync |
| validate | check-circular | Circular import detection (madge) |
| validate | check-boundaries | Module boundary rules (dependency-cruiser) |
| validate | check-deadcode | Unused files and dependencies (knip) |
| test | unit-tests | Vitest suites with coverage thresholds |
| test | e2e-tests | Playwright end-to-end tests |
| test | migration-test | Applies all Prisma migrations to a throwaway database and checks that the result matches the schema |
| test | oracle-tests | utPLSQL suites for the Oracle APEX modules; informational by default |
| test | apex-e2e | Playwright UI smoke tests for APEX; manual |
| test | sonarqube | SonarQube analysis; manual, optional, never blocks |
| build | build-api, build-web | Build the API and web workspaces |
| build | provenance | Produce SLSA provenance |
| container | container-api, container-web | Build and push images, sign with cosign; the API job also attaches the provenance attestation |
| security | verify-provenance | Proves that the provenance attestation can be verified |
| security | sbom | Generate a software bill of materials (CycloneDX tooling) and run a license check |
| security | trivy-api, trivy-web | Trivy image scans |
| security | sast | Static application security testing with Semgrep |
| security | secret-scan | Secret scan with TruffleHog |
| security | secret-scan-history | Secret scan of the git history; scheduled |
| security | dependency-audit | pnpm dependency audit at high severity |
| security | renovate | Dependency update bot; scheduled weekly |
| release | release | Release on tags |

Container, provenance, signing, SBOM and image scan jobs run on the main branch. The release job runs on tags. Some scans also run on a schedule.

```mermaid
flowchart LR
    subgraph validate
        v1[lint, script-lint]
        v2[typecheck]
        v3[supply-chain-pinning]
        v4[malware-scan]
        v5[openapi-sync]
        v6[check-circular,<br/>check-boundaries,<br/>check-deadcode]
        v7[deploy-chain-check]
    end
    subgraph test
        t1[unit-tests<br/>with coverage]
        t2[e2e-tests]
        t3[migration-test]
        t4[oracle-tests,<br/>apex-e2e, sonarqube<br/>non-blocking]
    end
    subgraph build
        b1[build-api, build-web]
        b2[provenance]
    end
    subgraph container
        c1[container-api,<br/>container-web<br/>push + cosign sign]
    end
    subgraph security
        s1[verify-provenance]
        s2[sbom]
        s3[trivy-api, trivy-web]
        s4[sast]
        s5[secret-scan,<br/>secret-scan-history]
        s6[dependency-audit]
        s7[renovate]
    end
    subgraph release
        r1[release on tag]
    end
    validate --> test --> build --> container --> security --> release
```

## Image signing and provenance

- Images are signed with **cosign** using a static key pair. The private key is available only to protected branch pipelines. The public key is committed to the repository for verification.
- Keyless signing is not used because the public signing certificate authority does not accept identity tokens from self-hosted GitLab instances. Keyless signing would require self-hosting the signing infrastructure.
- The API image carries an **SLSA provenance** attestation. A separate job verifies that the attestation can be consumed before a deploy trusts it, and provenance failures are treated as a hard gate.
- Verification works offline, with no calls to public transparency services.
- Key rotation: generate a new pair, replace the protected CI values, commit the new public key, and keep old public keys until no deployed image refers to them.

## Pinning

- Container images used by deployments are pinned by digest (ADR-004).
- The OpenTofu binary in the API image is checksum-verified (ADR-004).
- The service catalog must not use floating tags, enforced by the pinning check.

## Runner separation

Container build, signing, provenance verification and image scan jobs run on a dedicated build runner. All other jobs run on a general runner. Job tags keep the two sets disjoint, so dependency installation in validation jobs does not run on the machine that builds and signs images.

## Quality ratchets

Coverage thresholds, the circular dependency allowlist, module boundary rules and dead-code checks only ever tighten. Lowering a gate needs a written reason.
