# Terraform + provider setup for the secrets/ folder, and where its state is stored.

terraform {
  required_version = ">= 1.6"

  required_providers {
    # Plugin that creates GCP resources
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
    # Plugin that generates random values (passwords, name suffixes)
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # Remote state: same bucket for every folder, a different prefix for each.
  backend "gcs" {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/secrets"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
