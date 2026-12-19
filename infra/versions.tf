terraform {
  required_version = ">= 1.5.0"

  required_providers {
    hcloud = {
      source  = "hetznercloud/hcloud"
      version = "~> 1.45"
    }
  }
}

variable "hcloud_token" {
  type        = string
  sensitive   = true
  description = "Hetzner Cloud API token (Read-only). Loaded from .env as TF_VAR_hcloud_token; never commit it."
}

provider "hcloud" {
  token = var.hcloud_token
}
