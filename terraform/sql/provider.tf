# provider.tf: which plugins this folder needs, and where its state file is kept.

# Settings for Terraform itself
terraform {
  required_version = ">= 1.6" # Terraform must be version 1.6 or newer

  # Plugins ("providers") that Terraform downloads when you run `terraform init`
  required_providers {

    # The "google" plugin: creates resources in Google Cloud
    google = {
      source  = "hashicorp/google" # Where Terraform downloads it from
      version = "~> 6.0"           # Any 6.x version
    }

    # The "random" plugin: makes random passwords and names
    random = {
      source  = "hashicorp/random" # Where Terraform downloads it from
      version = "~> 3.6"           # Any 3.x version from 3.6 up
    }
  }

  # The state file is Terraform's memory of what it has created.
  # It's stored in a GCS bucket, so it isn't lost if your laptop is.
  backend "gcs" {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds the state files of all folders
    prefix = "terraform/sql"                     # This folder's own sub-folder inside the bucket
  }
}

# Default settings for every Google resource in this folder
provider "google" {
  project = var.project_id # Which GCP project to create things in (from variables.tf)
  region  = var.region     # Which region to use when a resource needs one (from variables.tf)
}
