# Stage 10 — Session 0: ADOPT the already-owned Hetzner server.
# This module must NEVER create a second billable VM (ADR-0005).
#
# The API token is Read-only (GET only): Terraform can read/import/plan, but an
# `apply` that would change or delete anything is rejected by Hetzner itself.
# `prevent_destroy` is a second guardrail so a future mistake cannot delete the
# VM that hosts caja-chica-bot.

# Read-only verification of the real server before adoption.
data "hcloud_server" "owned" {
  id = 165029892 # dashboard ID of ubuntu-4gb-fsn1-1 (from Imagen3.odt transcription)
}

resource "hcloud_server" "owned" {
  name        = "ubuntu-4gb-fsn1-1"
  server_type = "cx23"
  location    = "fsn1"
  image       = "ubuntu-26.04"

  lifecycle {
    prevent_destroy = true

    # These are managed outside this module (production caja-chica-bot stack).
    # Ignoring them keeps `plan` honest: it must report "no changes" for an
    # adopted server, never a silent replacement.
    ignore_changes = [
      image,
      user_data,
      labels,
      backups,
      firewall_ids,
      network,
      ssh_keys,
      public_net,
    ]
  }
}
