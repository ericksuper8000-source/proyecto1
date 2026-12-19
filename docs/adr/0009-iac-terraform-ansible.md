# ADR-0009 — Infrastructure as Code: Terraform + cloud-init, Ansible for bootstrap

**Status:** Accepted
**Date:** 2026-10-29
**Context:** Audit 2026-10-29 — Phase 10 (VPS provisioning) is redefined from "manual Oracle console clicks" to infrastructure-as-code. Builds on ADR-0005 (zero cost). Renumbered by ADR-0016 (v2.1: product first, then infrastructure).

---

## Decision

The VPS is provisioned **with Terraform** (infrastructure as code) plus **cloud-init** for
first boot, and configured **with Ansible** (reproducible bootstrap). Everything is free
software. Provider rule: **Oracle Cloud Always Free is the default**; if a Hetzner VPS is
*already owned*, prefer it (no incremental cost, simpler provider, ARM/x86 choice).

## Context & Problem

The old plan created the server by clicking through the Oracle console. That produces a
server, but not a portfolio artifact: nothing is reproducible, reviewable, or re-creatable,
and "I clicked buttons" is not an interview answer. The audit (finding: IaC absent, 0/10)
identified Terraform/Ansible as the single biggest missing differentiator for a DevOps
Junior. The zero-cost rule (ADR-0005) stays absolute.

## Alternatives Considered

- **Manual console provisioning** — rejected: not reproducible, not versionable.
- **Pulumi / CDK** — rejected: smaller community, Terraform is the interview standard and
  the best-documented free option.
- **Ansible-only provisioning** — rejected: Ansible is weak at creating cloud VMs;
  Terraform + cloud-init is the standard split (infra vs config).
- **Terraform + Ansible both for everything** — rejected: cloud-init covers first boot
  cheaply; Ansible takes over the *configuration* work (users, firewall, Docker) in
  Phase 11.

## Why This Option

- `terraform plan/apply/destroy` makes the server reproducible, reviewable and free to
  recreate — the difference between a tutorial and an engineering project.
- cloud-init (built into Ubuntu images, free) installs the SSH key and basic hardening at
  first boot, no agent required.
- Ansible (free, agentless over SSH) turns Phase 10/11 server setup into one idempotent
  playbook — another interview-ready artifact.
- Both tools cost $0 and run on the student's Windows host.

## Consequences

- New repo structure: `infra/` (Terraform HCL files) + `ansible/` (playbook) added in
  Phase 9/11.
- Provider decision is a **documented gate** at the start of Stage 10 (Oracle needs card
  verification but no charge; Hetzner only if already owned). The server is sized from
  the product's known stack (ADR-0015/0016): app + PostgreSQL + Nginx + monitoring.
- Oracle ARM A1 shape forces multi-arch images → ADR-0010.
- New competencies: HCL, state files, providers, plan/apply lifecycle, idempotency.

## If It Disappeared

The server would exist only as long as nobody touches the console; the portfolio would
lose the artifact interviewers ask about first: "can you create your infrastructure from
code?"

---

## Implementation note (2026-12-19 — Stage 10 Session 0)

The provider gate was resolved in favour of the **already-owned Hetzner server**
(ADR-0005/0009 preferred path): CX23, 2 vCPU / 4 GB RAM / 40 GB disk, `x86_64`, Ubuntu
26.04.1 LTS, one node, with caja-chica-bot already in production. No incremental cost;
Oracle Always Free remains the fallback. A read-only SSH preflight and the isolated
`/opt/repo2` directory are recorded in `docs/stages/stage-10-vps-provisioning.md` and
evidenced in `screenshots/stage-10/session-0/01-hetzner-preflight.txt`.

Terraform CLI was verified installed on 2026-12-19 (`E:\Datos\tools\terraform\terraform.exe`
→ v1.17.2; `terraform -version`) and ADR-0009/0005/0016 were read in full, closing the
provider / resource / state / plan / apply / destroy vocabulary (session-log entry).
**`infra/` was created and the existing server adopted the same day:** one
`hcloud_server.owned` (`cx23`, `fsn1`, `ubuntu-26.04`) imported by ID 165029892, with
`prevent_destroy = true`, a **Read-only** API token (gitignored root `.env`) and a final
`terraform plan` = `No changes` — no second billable VM was created (ADR-0005). Terraform
continues to manage infrastructure from outside through the provider/API; Ansible still
handles in-server configuration over SSH in Phase 11.
