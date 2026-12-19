# Stage 10 — VPS Provisioning with Terraform + cloud-init

> **Phase:** Phase 10 — VPS Provisioning (route v2.1, sized from the product)
> **Estimated duration:** 3–4 sessions
> **Status:** 🔄 Current — Session 0 **closed (2026-12-19)**: owned Hetzner verified by
> SSH and adopted in Terraform (`infra/`, read-only token, `prevent_destroy`, clean
> `plan`; write rejected 403). Session 1 **in progress**: quotas recorded, Hetzner Usage
> cost alert pending student console action. Next: isolated Repo2 Compose in `/opt/repo2`.
> **Prerequisites:** Stage 09 complete (Deploy Journal built, tested, containerized and
> published). ADR-0009 (IaC), ADR-0005 (zero cost), ADR-0010 (multi-arch),
> ADR-0016 (product-first: the product's stack sizes the server).

---

## Objective

Provision the **first real server from code** with Terraform + cloud-init —
reproducible, reviewable, free — sized from the known product stack (Deploy Journal +
PostgreSQL + Nginx + monitoring), and connect over SSH understanding every choice.

## Scenario (real world)

*"The product is ready and published. Now create the server it will run on — in a way
anyone on the team can review and recreate, and with exactly the resources the product
needs (no more, no less)."* Clicking through a console is not an answer.

## Concepts (why first)

- **Product-derived infrastructure (ADR-0016):** the stack is known (app + DB + proxy +
  monitoring) → the server shape is chosen from that fact, not guessed.
- **Infrastructure as Code:** the server is a set of versioned files (`infra/`).
  Provider, resources, state; `plan` shows, `apply` creates, `destroy` removes.
- **cloud-init:** first-boot hook built into Ubuntu images: user, SSH key, disabled
  password auth, unattended-upgrades.
- **Zero-cost decision (ADR-0005/0009):** Oracle Always Free (A1.Flex ARM — card for
  identity verification only, no charge) or an **already-owned Hetzner VPS** (no
  incremental cost). Decision gate at Session 0.
- **ARM consequence:** A1.Flex is ARM64; our images are multi-arch (ADR-0010), so they
  run there without `exec format error`.
- **Budget alert:** a free $0-threshold alert proves "nothing generates a bill" is
  watched, not hoped.

## Pre-flight

- [x] Stage 09 complete (product + images published, 2026-12-18).
- [x] Provider decision made and logged (2026-12-19): **owned Hetzner**, no incremental
      cost (ADR-0005/0009). Oracle card verification is not needed on this path.
- [x] ADR-0009 + ADR-0005 + ADR-0016 read in full during Session 0 (2026-12-19).
- [x] Terraform CLI verified locally (free): `terraform -version` → v1.17.2.
- [x] Zero-cost rule understood: **nothing that can generate a bill** (ADR-0005);
      no billable resource created — the existing server was adopted, not recreated.

---

## Session 0 progress — 2026-12-19

### Provider gate resolved: owned Hetzner (zero incremental cost)

| Fact | Verified value | Source |
|---|---|---|
| Hetzner project / server | `caja-chica-bot` / `ubuntu-4gb-fsn1-1` | Dashboard transcription on Desktop (`Imagen3.odt`) |
| Plan / location | CX23 (#165029892) · Falkenstein (fsn1) | Dashboard transcription |
| CPU / RAM / disk | 2 vCPU · 4 GB (3.7 GiB shown) / 40 GB (26 GB free) | `nproc`, `free -h`, `df -h /` |
| Architecture | **`x86_64` (amd64)** | `uname -m` |
| OS | **Ubuntu 26.04.1 LTS** (kernel 7.0.0-30-generic per local guide) | `cat /etc/os-release` |
| Docker / Compose | 29.8.0 / v5.5.1 per local guide | Local Hetzner guide |
| Node count | **1 server** — no real inter-server HA (ADR-0019) | Dashboard (`3 resources`) |
| Public networking | IPv4 + IPv6; ports **22, 80, 443** only | `ss -tlnp` |
| Existing production | `/opt/caja-chica-bot`; containers app, worker, beat, Caddy, Redis; internal 8000/6379; Caddy owns 80/443 | `docker ps`, local guide |
| Health | `https://cajachicacr.com/health` → `{"redis":"ok","celery":"ok","status":"healthy"}` | `curl -fsS` |
| Access key | `C:\Users\XPC\.ssh\id_ed25519` (already authorized; no password) | `ssh -o BatchMode=yes` |

The public IP is intentionally **not** recorded in repo docs; it lives in the local guide
`C:\Users\XPC\Desktop\HETZNER - GUIA DE CONEXION Y DESPLIEGUE SEGURO.md` (no secrets there).
The `id_ed25519_vps` key remains planned for a *new* provider; this owned server uses the
existing key.

### Only server change made

- `mkdir -p /opt/repo2` → isolated, empty directory for the Repo2 app. Nothing under
  `/opt/caja-chica-bot` was modified: no compose down/up, no Caddyfile edit, no
  `.env.production` read, no published port added, no volume/network reused.
- Planned exposure for Repo2: private `127.0.0.1:8001` + SSH tunnel (option A of the
  local guide), never 80/443.

### Concepts clarified with the student (2026-12-19)

- Terraform manages infrastructure **from outside** through the provider/API; Ansible
  configures **from inside** over SSH. `plan` is shown before `apply` (ADR-0009).
- `127.0.0.1` = calls born inside the server; `0.0.0.0` = all interfaces including the
  street. `IP:8001` cannot reach a service bound only to `127.0.0.1:8001` (and the
  firewall allows only 22/80/443 anyway).
- Caddy listens on both 80 and 443: 80 redirects HTTP→HTTPS and answers the Let's
  Encrypt renewal challenge; 443 serves HTTPS. Nginx would do the same explicitly.
- Free HTTPS = Let's Encrypt domain-validated certificates (90-day, auto-renewed);
  paid certificates/managed installs sell identity verification and convenience.
- SSH (22) is the technician door, not the app port; a tunnel transports
  `localhost:8001` → server `127.0.0.1:8001` through 22.

### Terraform adoption (2026-12-19)

`infra/` now holds the versioned IaC for the owned server (adopted, **not** recreated):

| File | Role |
|---|---|
| `infra/versions.tf` | `required_version >= 1.5`, pins `hetznercloud/hcloud ~> 1.45`, `hcloud_token` variable (`sensitive`, from `TF_VAR_hcloud_token`) |
| `infra/main.tf` | `data "hcloud_server" "owned"` (id 165029892) + `resource "hcloud_server" "owned"` (`cx23`, `fsn1`, `ubuntu-26.04`) with `prevent_destroy = true` and `ignore_changes` for production-managed attributes |
| `infra/outputs.tf` | read-only outputs: `owned_server_id`, `owned_server_name`, `owned_server_status` |
| `infra/.gitignore` | `*.tfstate*`, `.terraform/`, local `*.tfvars` never committed |
| `infra/.terraform.lock.hcl` | provider lock (v1.72.0) committed |

Flow: `fmt -check` clean → `init` (provider v1.72.0) → `validate` valid → `plan` before
import = `+ create` (red flag, **no apply**) → `import hcloud_server.owned 165029892` →
`plan` = `No changes. Your infrastructure matches the configuration.` Two guardrails:
the API token is **Read-only** (GET only) and `prevent_destroy = true`. Token lives only
in gitignored root `.env`; state and provider cache stay local. The `id_ed25519_vps`
key remains planned for a *new* provider; the owned server uses `id_ed25519`.

### Session 1 — Account & quotas (owned Hetzner path, 2026-12-19)

- **Account:** already owned — Hetzner project `caja-chica-bot` (no new account, no Oracle
  card/trial path).
- **Live limits recorded:** 1 server CX23 #165029892 in `fsn1` (2 vCPU / 4 GB / 40 GB,
  `x86_64`, Ubuntu 26.04.1 LTS), **$6.49/month already paid before this project**; no new
  billable resource; Read-only API token blocks any write (verified 403).
- **Budget/cost alert (pending student console action):** Hetzner per-project email cost
  alert in **Console → Usage** (`console.hetzner.com/usage`) — click the project's numbers
  and set a limit. Email-only notification, not a hard cap; no API for usage/costs.
  Evidence screenshot pending (`screenshots/stage-10/session-1/`).
- **Comprehension check:** the student deferred the six verification answers until the
  project is 100 % built (decision 2026-12-19); questions remain in `session-log.md`.

### Evidence

- `screenshots/stage-10/session-0/01-hetzner-preflight.txt` — full read-only output and
  the `/opt/repo2` verification.
- `screenshots/stage-10/session-0/02-terraform-adopt.txt` — fmt/init/validate, pre-import
  plan, import, post-import plan = `No changes` (token never printed).
- `screenshots/stage-10/session-0/03-token-readonly-check.txt` — Read-only token: write
  attempt `DELETE` → HTTP 403 `forbidden`; `GET` server → HTTP 200 `running`.

---

## Checklist

### Session 0 — Decision gate & Terraform

- [x] Decide provider + record reason (2026-12-19): **owned Hetzner**, zero incremental
      cost; inventory in the progress section above and in `session-log.md`.
- [x] Read ADR-0009 + ADR-0005 + ADR-0016 **in full** (2026-12-19).
- [x] Terraform CLI verified: `E:\Datos\tools\terraform\terraform.exe` → v1.17.2
      (`terraform -version`; upstream 1.17.3 available, no need to install).
- [x] Explain provider / resource / state / plan / apply / destroy (canonical analogies,
      connections and verification Qs in `docs/session-log.md`, 2026-12-19 continuation).
      **Student verification deferred** by decision 2026-12-19 (finish the project first;
      comprehension review afterwards).
- [x] **Session 0 completion (2026-12-19):** `infra/` created with pinned provider, one
      `hcloud_server` (`prevent_destroy`, `ignore_changes`), read-only API token from root
      `.env`; `init`/`validate` clean; `import` by ID 165029892; final `plan` =
      `No changes`. Evidence: `screenshots/stage-10/session-0/02-terraform-adopt.txt`.
- [x] Read-only token write-rejection check: `DELETE` → HTTP 403 `forbidden`; `GET` →
      HTTP 200 `running` (evidence 03). Session 0 fully closed.

### Session 1 — Account & quotas

- [x] Account: owned Hetzner project `caja-chica-bot` (already logged in; no new account
      or Oracle trial needed — 2026-12-19).
- [x] Live limits recorded: 1 server CX23 #165029892 in `fsn1`, $6.49/month already paid
      (pre-existing), no new billable resource; Read-only token blocks writes.
- [ ] Configure the Hetzner **cost alert** in Console → Usage (`console.hetzner.com/usage`)
      — per-project email alert, not a hard cap; evidence screenshot pending (student
      console action).

### Session 2 — The `infra/` module

- [ ] `infra/main.tf`: provider configuration
- [ ] Network: VCN/subnet (Oracle) or network/firewall (Hetzner): ingress 22/80/443
- [ ] Instance: Ubuntu LTS; shape sized from the product stack (A1.Flex ARM on Oracle)
- [ ] **cloud-init** user-data: `ubuntu` user, `id_ed25519_vps.pub`, disable password
      auth, unattended-upgrades
- [ ] Outputs: public IP
- [ ] `terraform plan` (review) → `terraform apply` → server Running

### Session 3 — First contact (read-only) + reproducibility drill

- [ ] `ssh mi-vps` works (alias in `~/.ssh/config`)
- [ ] Observe: `whoami`, `cat /etc/os-release`, `free -h`, `nproc`, `df -h`, `ip a`
- [ ] Reproducibility drill: `terraform destroy` → `terraform apply`
- [ ] Verify `unattended-upgrades` active (cloud-init did its job)

### Close-out

- [ ] Mentor Questions answered in the Report
- [x] Session 0 partial evidence: `screenshots/stage-10/session-0/01-hetzner-preflight.txt`.
      Still pending: plan/apply output, budget alert, SSH login screenshot.
- [ ] Session log entry; execution-plan Phase 10 checkboxes + Current Status updated
- [ ] Memory folder synced to `C:\Repo2`

---

## Mentor Questions

1. Why Terraform instead of clicking the console?
2. What does `terraform state` remember, and why is it stored?
3. How did the product's stack determine the server size (ADR-0016)?
4. What does cloud-init do before you ever log in?
5. Why did we choose this provider under the zero-cost rule? What would generate a bill?
6. Why does the ARM shape force multi-arch images (ADR-0010)?
7. What proves that our server is "code" and not a manual artifact?

---

## Report (student fills after the session)

### What I did

### How it works / why

### Commands I used

| Command | Why I used it |
|---|---|
| `terraform init` | Download the provider plugin |
| `terraform plan` | Preview changes before applying |
| `terraform apply` | Create the real infrastructure |
| `terraform destroy` | Prove the server is disposable code |
| `ssh mi-vps` | First real connection (Stage 08 in action) |
| `free -h` / `nproc` / `df -h` | Observe the free-tier resources |

### Problems encountered

| Problem | Investigation | Solution |
|---|---|---|
| … | … | … |

### Lessons learned / self-explanation

> 5–10 sentences: what a VPS is now that you have one *created from code*, and why the
> reproducibility drill matters.

### Evidence

- [ ] `terraform plan/apply/destroy` outputs saved
- [ ] Budget alert configured (screenshot)
- [ ] SSH first connection screenshot
- [ ] Private key stored securely, **not** committed
- [ ] Session log + execution plan updated
- [ ] Memory folder synced to `C:\Repo2`

> 🚀 **Next:** Stage 11 — Linux Server Administration + Ansible.
