# Stage 11 — Linux Server Administration + Ansible

> **Phase:** Phase 11 — Linux Administration + Ansible (route v2)
> **Estimated duration:** 5–7 sessions
> **Status:** 🔄 In progress — Session 1 **read-only baseline done (2026-12-19)**; any
> change to production is pending explicit approval.
> **Prerequisites:** Stage 10 operational on the owned Hetzner server (Session 0 closed,
> Session 1 complete, Repo2 isolated stack deployed 2026-12-19); ADR-0009.

> **⚠️ Owned-server adaptation (2026-12-19):** this stage was written for a *new* VM.
> The work runs on the pre-existing production server (`/opt/caja-chica-bot` lives there).
> **Session 1 starts read-only** (inventory over SSH: `unattended-upgrades`, users,
> `sshd_config`, ufw/iptables, Docker apt origin) before changing anything; **do not**
> apply UFW/SSH changes or reboot/destroy drills on this server without explicit approval.
> The Ansible bootstrap is scoped so production is never disrupted.

---

## Objective

Administer the VPS like a professional — and finish with a **reproducible bootstrap**:
everything is done manually first to understand it, then encoded once in an idempotent
Ansible playbook that can rebuild the server state from zero.

## Scenario (real world)

*"Your server is ready. Now make it safe and make it repeatable: the next server must
be configured the same way without you remembering a single command."*

## Concepts (why first)

- **Why Ansible (ADR-0009):** agentless, runs over SSH, free. The playbook is another
  piece of versioned infrastructure — and another interview artifact.
- **Idempotency:** running the playbook twice must change nothing the second time.
  That is the proof the server is *declared*, not *described by hand*.
- **Users & permissions:** the app never runs as root; least privilege on the server,
  not only in the pipeline.
- **UFW:** default-deny; open only 22/80/443. fail2ban slows down brute force.
- **SSH hardening:** keys only, no root login, no password login.
- **Docker Engine (official apt repo, not snap):** what `apt` installs, why the Compose
  plugin is separate from the Engine.

## Session 1 — Read-only baseline (owned-server adaptation, 2026-12-19)

Evidence: `screenshots/stage-11/session-1/01-linux-baseline.txt`.

| Area | Finding |
|---|---|
| OS / kernel / uptime | Ubuntu 26.04.1 LTS (`resolute`), kernel `7.0.0-30-generic`, `x86_64`, up 102 days; **`/var/run/reboot-required` present** |
| Resources | 3.7 GiB RAM (2.4 GiB available), **swap 0**, disk 38G / 25G available (31% used) |
| Users / permissions | **no regular user** (UID ≥ 1000); root only; `passwd -S root` → `L` (password locked); sudo group empty; `/home` empty; **no `app` user** |
| unattended-upgrades | `2.12ubuntu9` installed, **enabled + active**; apt-daily timers enabled+active; `20auto-upgrades` both `1`; origins distro + security + ESM |
| SSH (`sshd -T`) | port 22; `permitrootlogin prohibit-password`; `pubkeyauthentication yes`; **`passwordauthentication yes`** (gap); `kbdinteractiveauthentication no`; `permitemptypasswords no`; `sshd_config.d/` empty; root `authorized_keys`: 1 `ssh-ed25519`, perms 700/600 |
| Firewall | `ufw` installed but **inactive**; iptables INPUT ACCEPT (1 rule); nftables Docker NAT 80/443→Caddy, `127.0.0.1:8001`→repo2; listeners 22, 80, 443 (+ loopback 8001, DNS 53) |
| Docker | 29.8.0 / Compose v5.5.1; `/usr/bin/docker` from **`docker-ce-cli` via apt** (`download.docker.com`, resolute stable), **not snap**; enabled+active |
| Compose projects | `caja-chica-bot running(5)`; `repo2 running(2)` — healthy |
| Other | `cloud-init-hotplugd.service` failed (pre-existing; observation only) |

**Gaps / observations (NOT changed):** SSH password auth still enabled; ufw inactive
(protection relies on Hetzner Cloud firewall); root-only user (no deploy user);
reboot-required marker (no reboot — production); no swap; failed cloud-init-hotplugd.
**No production change applied.**

**Next:** turn findings into a small hardening plan (explicit approval required) and
encode it in `ansible/` — run in check mode first. Do not modify UFW/SSH/reboot without
approval.

---

## Checklist

### Session 1 — Read-only baseline (owned-server adaptation, 2026-12-19)

- [x] OS/kernel/uptime, resources, swap, disk inventory
- [x] Users, groups, sudo, `/home`, `/opt`, app user presence
- [x] `unattended-upgrades` service/timers/config state
- [x] Effective `sshd -T` config, explicit directives, root key perms
- [x] `ufw` / iptables / nftables + listeners
- [x] Docker version, install origin (apt `docker-ce`, not snap), compose projects
- [x] Evidence saved: `screenshots/stage-11/session-1/01-linux-baseline.txt`
- [ ] Hardening plan reviewed + explicit approval before any production change

### Session 1 — First contact & the system (original plan — changes NOT applied yet)

- [ ] Update/upgrade the system; explain what `apt` does (sources, lists, upgrades) —
      **read-only finding:** `reboot-required` marker present; no update/reboot done
- [ ] Users/groups/permissions: create an `app` user; explain `chmod`/`chown` —
      **read-only finding:** only root exists; no user created
- [ ] Filesystem tour: `/etc`, `/var`, `/home` — what lives where (FHS)

### Session 2 — Firewall & SSH hardening

- [ ] UFW: default deny, allow 22/80/443; `ufw status` evidence
- [ ] fail2ban basics (ssh jail)
- [ ] SSH: disable root login + password auth; verify key-only login still works
- [ ] Reboot → reconnect → everything persists

### Session 3 — Docker Engine on the server

- [ ] Install Docker Engine from the official apt repo (not snap) + Compose plugin
- [ ] `docker run hello-world` as a smoke test; `docker version` evidence
- [ ] Understand what was installed (dockerd vs docker CLI vs compose plugin)

### Session 4 — The Ansible playbook

- [ ] `ansible/site.yml`: update system → users → UFW → SSH hardening → fail2ban →
      Docker Engine + Compose — all idempotent
- [ ] Run it twice: second run reports **0 changes** (evidence!)
- [ ] Destroy/recreate the server with Terraform → run the playbook → identical state

### Close-out

- [ ] Mentor Questions answered; evidence saved; session log; execution-plan updated
- [ ] Memory folder synced to `C:\Repo2`

---

## Mentor Questions

1. Why Ansible if cloud-init already configured first boot?
2. What does idempotency prove, and how did we demonstrate it?
3. Why must the firewall deny by default?
4. Why do we install Docker from the apt repo and not from snap?
5. What would happen if the playbook were deleted? Could you rebuild the server state?

## Report (student fills after the session)

### What I did

### How it works / why

### Commands I used

| Command | Why I used it |
|---|---|
| `apt update && apt upgrade` | Refresh + upgrade the system |
| `ufw allow 22/80/443` | Open only the needed ports |
| `ansible-playbook site.yml` | Apply the declared state |
| `ansible-playbook site.yml` (2nd run) | Prove idempotency (0 changes) |

### Problems encountered

| Problem | Investigation | Solution |
|---|---|---|
| … | … | … |

### Lessons learned / self-explanation

> In your own words: what changes in your thinking once the server is a playbook and
> not a memory of commands.

### Evidence

- [ ] `ufw status`, `sshd_config` diffs, playbook output (2 runs)
- [ ] Terraform destroy → apply → playbook → identical state
- [ ] Session log + execution plan updated
- [ ] Memory folder synced to `C:\Repo2`

> 🚀 **Next:** Stage 12 — Deployment: immutable tag, CD over SSH, rollback.
