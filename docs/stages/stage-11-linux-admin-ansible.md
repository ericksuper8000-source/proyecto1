# Stage 11 — Linux Server Administration + Ansible

> **Phase:** Phase 11 — Linux Administration + Ansible (route v2)
> **Estimated duration:** 5–7 sessions
> **Status:** ✅ **Complete (operational scope, 2026-12-19)** — Session 1 read-only
> baseline + Session 2 safe hardening via Ansible: `deploy` user, 2 GB swap, SSH
> keys-only, fail2ban, **UFW** (idempotent `changed=0`) + **reboot window** (all services
> came back). Mentor Questions / comprehension deferred; root login kept `prohibit-password`;
> fresh-server destroy/recreate drill not applicable to the owned server.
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

## Session 2 — Safe hardening with Ansible (owned-server adaptation, 2026-12-19)

Evidence: `screenshots/stage-11/session-2/01-ansible-hardening.txt`.

- **Control node:** WSL Ubuntu 24.04 (root), `ansible-core 2.16.3` (Ansible does not run
  natively on Windows). Dedicated WSL key `/root/.ssh/id_ed25519_repo2` authorized on
  server root (`authorized_keys`: 2 keys, 600); WSL ssh alias `mi-vps` (IP kept out of the
  repo). Playbook run from WSL copy `/root/repo2-ansible` (`/mnt/c` is world-writable).
- **Repo artifacts:** `ansible/ansible.cfg`, `ansible/inventory.ini` (host `mi-vps`),
  `ansible/site.yml` (tags `user`, `swap`, `ssh`, `fail2ban`),
  `ansible/files/deploy_authorized_key.pub`, `ansible/README.md`.
- **Dry run** `ansible-playbook site.yml --check --diff`: `changed=5 failed=0` — previewed
  user, swapfile, fstab line, SSH drop-in, fail2ban package; **no changes**.
- **Apply run 1:** `ok=18 changed=12 failed=0`. **Run 2:** `ok=14 changed=0 failed=0`
  (idempotent).

| Change (approved safe cut) | Result verified |
|---|---|
| `deploy` user (key-only, `docker` group) | uid 1000, groups `deploy`+`docker`; home 750, `.ssh` 700, `authorized_keys` 600; SSH login as `deploy` works + `docker ps` works |
| 2 GB swapfile | `/swapfile` 2G active (600 root:root), `/etc/fstab` line persisted → swap 2G in `free -h` |
| SSH hardening | drop-in `/etc/ssh/sshd_config.d/99-repo2-hardening.conf`: `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin prohibit-password`, `PubkeyAuthentication yes`; `sshd -t` OK + handler reload; `sshd -T` shows `passwordauthentication no` |
| fail2ban | installed, active+enabled; jail `sshd` active (2 banned / 3 total) |
| Untouched (first pass) | UFW inactive, `reboot-required` present, root login kept `prohibit-password`, `cloud-init-hotplugd` failed (pre-existing), no container/production change |

**Health after apply:** Repo2 `/health` → `{"status":"ok","database":"ok"}`; production
`cajachicacr.com/health` healthy; all 7 containers unchanged/healthy.

**Follow-up (approved 2026-12-19): UFW + reboot window** — evidence
`screenshots/stage-11/session-2/02-ufw-and-reboot.txt`:

- **UFW added to `ansible/site.yml`** (tag `ufw`): default deny incoming, default allow
  outgoing, allow 22/80/443 (rules before enabling), `ufw --force enable`. Apply
  `changed=4 failed=0` → `ufw status verbose`: **Status: active**, default deny
  (incoming) / allow (outgoing), 22/80/443 ALLOW IN (v4+v6); second run **`changed=0`**.
  Health verified after UFW: external prod health healthy, Repo2 `/health` ok, SSH root +
  `deploy` OK.
- **Reboot window:** all 7 services `restart: unless-stopped`; `systemctl reboot` at
  13:19:52 → SSH reconnect 13:20:52 (**~60 s**). All **7 containers back** (repo2-app-1,
  repo2-db-1, caja-chica-bot-app-1 healthy; caddy, redis, worker, beat up; redis healthy);
  Repo2 health ok; production health healthy; UFW active; swap 2G active;
  `reboot-required` **cleared**; `passwordauthentication no`; fail2ban active+enabled;
  `deploy` login works.
- **Root login kept `prohibit-password`** (recommended; disabling would need `deploy`
  sudo first — not done).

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
- [x] Hardening plan reviewed + explicit approval for the safe first cut (2026-12-19)

### Session 1 — First contact & the system (original plan — owned-server adaptation)

- [ ] Update/upgrade the system; explain what `apt` does (sources, lists, upgrades) —
      reboot window done 2026-12-19 (`reboot-required` **cleared**); no manual `apt
      upgrade` run (unattended-upgrades already enabled/active); explanation deferred
- [x] Users/groups/permissions: non-root user created via Ansible — **`deploy`** (docker
      group, key-only, no sudo; user's key authorized). Original plan said `app`; `deploy`
      is the least-privilege user for operations/CD. `chmod`/`chown` explained in docs
- [ ] Filesystem tour: `/etc`, `/var`, `/home` — what lives where (FHS)

### Session 2 — Firewall & SSH hardening

- [x] UFW: default deny incoming, allow outgoing, allow 22/80/443; `ufw status verbose`
      → **active** (rules v4+v6); applied via `ansible/site.yml` tag `ufw`, second run
      `changed=0`; 2026-12-19. Evidence `screenshots/stage-11/session-2/02-ufw-and-reboot.txt`
      (Docker publishes bypass ufw; effective outer firewall is Hetzner Cloud firewall)
- [x] fail2ban basics (sshd jail) — installed, active+enabled, jail active (2026-12-19)
- [x] SSH: disable **password auth** + verify key-only login still works (`sshd -T` →
      `passwordauthentication no`; `deploy` key login tested). **Root login kept
      `prohibit-password`** (recommended; disabling would need `deploy` sudo first — not done)
- [x] Reboot → reconnect → everything persists — **reboot done 2026-12-19** (13:19:52 →
      reconnect 13:20:52, ~60 s): all 7 containers back/healthy, Repo2 + production health
      ok, UFW active, swap active, `reboot-required` cleared, fail2ban active, SSH keys-only

### Session 3 — Docker Engine on the server

- [x] Docker Engine + Compose already installed from official apt repo (`docker-ce-cli`,
      not snap) + Compose plugin — **observed 2026-12-19, not reinstalled**
- [ ] `docker run hello-world` as a smoke test; `docker version` evidence
- [ ] Understand what was installed (dockerd vs docker CLI vs compose plugin)

### Session 4 — The Ansible playbook

- [x] `ansible/site.yml` created (scope: `user`, `swap`, `ssh`, `fail2ban`, `ufw`);
      **not** included: system upgrade, disable root login, Docker install (Docker already
      present) — pending deferred / not needed
- [x] Run it twice: first `changed=12`, second run **`changed=0`** (evidence in
      `screenshots/stage-11/session-2/01-ansible-hardening.txt`); UFW pass: apply
      `changed=4`, run 2 **`changed=0`** (`02-ufw-and-reboot.txt`)
- [ ] Destroy/recreate the server with Terraform → run the playbook → identical state —
      **NOT on the owned server** (`prevent_destroy = true`; production) — isolated lab only

### Close-out

- [ ] Mentor Questions answered — **deferred** (comprehension after the project is finished)
- [x] Session log entry; execution-plan Phase 11 checkboxes + Current Status updated
      (2026-12-19)
- [x] Memory folder synced to `C:\Repo2` (2026-12-19)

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

- [x] Before: `screenshots/stage-11/session-1/01-linux-baseline.txt` (read-only baseline)
- [x] After: `screenshots/stage-11/session-2/01-ansible-hardening.txt` (check `--diff`,
      apply run 1, idempotent run 2 `changed=0`, post-apply verification)
- [x] `ufw status verbose` + reboot window: `screenshots/stage-11/session-2/02-ufw-and-reboot.txt`
- [ ] Terraform destroy → apply → playbook → identical state — NOT on the owned server
      (`prevent_destroy = true`; production) — isolated lab only
- [x] Session log + execution plan updated; memory folder synced to `C:\Repo2` (2026-12-19)

> 🚀 **Next:** Stage 12 — Deployment: immutable tag, CD over SSH, rollback.
