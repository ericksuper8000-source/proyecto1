# ansible/ — Stage 11 (Linux Server Administration, owned-server adaptation)

Safe hardening for the pre-existing Hetzner server (2026-12-19):
non-root `deploy` user, 2 GB swapfile, SSH keys-only, fail2ban, UFW
(default deny incoming; allow 22/80/443), and `/opt/repo2` owned by `deploy`
(tag `repo2`, so the CD job over SSH can manage the Repo2 stack).

**Out of scope** (need separate explicit approval): apt upgrade/reboot
(`reboot-required` marker — done as a one-off window, not automated here), disabling
root login (kept `prohibit-password`), and the Ansible "fresh server" bootstrap (the
owned server is production — no destroy/recreate drills).

## Control node (WSL Ubuntu)

Ansible runs from WSL (Linux control node); the Windows host only runs the repo.
The public IP is intentionally kept **out of the repo**: the inventory uses the ssh
alias `mi-vps`. Local `/root/.ssh/config` (or `~/.ssh/config`) on the control node:

```sshconfig
Host mi-vps
    HostName <server-ip>
    User root
    IdentityFile ~/.ssh/id_ed25519
```

## Run

```bash
cd ansible
ansible-playbook site.yml --check --diff   # dry-run: shows what would change
ansible-playbook site.yml                  # apply (approved scope only)
ansible-playbook site.yml                  # second run must report changed=0 (idempotent)
```

Tags: `user`, `swap`, `ssh`, `fail2ban`, `ufw`, `repo2` (e.g. `ansible-playbook site.yml --tags ufw`).

In `--check` mode, tasks that depend on a resource created earlier in the same run
(authorized key after the user, fail2ban jail/service after the package) are skipped
on purpose; handlers never run in check mode.

## What the playbook does

| Block | Change | Notes |
|---|---|---|
| `user` | creates `deploy` (bash, locked password, `docker` group) + authorized key | key pub file in `files/`; no sudo |
| `swap` | creates `/swapfile` (2 GB, 0600), `mkswap`, `swapon`, adds `/etc/fstab` line | skipped if `/swapfile` is already active |
| `ssh` | writes `/etc/ssh/sshd_config.d/99-repo2-hardening.conf` (`PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin prohibit-password`) | `sshd -t` validated before handler reloads `ssh` |
| `fail2ban` | installs package, writes `/etc/fail2ban/jail.local` (`[sshd] enabled = true`, 5 retries / 10 min / 1 h ban), enables service | |
| `ufw` | default deny incoming, allow outgoing, allow 22/80/443 (rules before enable), `ufw --force enable` | idempotent (skips existing rules; `changed=0` on re-run) |
| `repo2` | `chown -R deploy:deploy /opt/repo2` (`.env` stays 600) | lets the CD job over SSH manage the Repo2 stack |

Not touched by this playbook: apt upgrade/reboot, root authorized keys,
`/opt/caja-chica-bot`, Caddy, docker containers, secrets inside `/opt/repo2/.env`.
