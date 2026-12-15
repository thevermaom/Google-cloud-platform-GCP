# Terraform + provider setup for the github-actions/ folder, and where its state is stored.

terraform {
  required_version = ">= 1.6"

  required_providers {
    # Plugin that creates GCP resources
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  # Remote state: same bucket for every folder, a different prefix for each.
  backend "gcs" {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/github-actions"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
