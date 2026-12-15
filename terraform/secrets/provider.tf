# Which plugins this folder uses, and where its state file is kept.

terraform {
  required_version = ">= 1.6" # Minimum Terraform version

  required_providers {
    google = {
      source  = "hashicorp/google" # Plugin that creates GCP resources
      version = "~> 6.0"           # Any 6.x version
    }
    random = {
      source  = "hashicorp/random" # Plugin that makes random passwords / names
      version = "~> 3.6"
    }
  }

  # State file = Terraform's memory of what it created.
  # Every folder uses the same bucket, each with its own prefix.
  backend "gcs" {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/secrets"
  }
}

# Default project and region for everything in this folder
provider "google" {
  project = var.project_id
  region  = var.region
}
