# remote.tf: reads values (outputs) that other folders saved in their state files. Read-only.

# Values from the vpc/ folder
data "terraform_remote_state" "vpc" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/vpc"                     # The vpc/ folder's sub-folder in the bucket
  }
}

# Values from the secrets/ folder
data "terraform_remote_state" "secrets" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/secrets"                 # The secrets/ folder's sub-folder in the bucket
  }
}
