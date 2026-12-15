# remote.tf: reads values (outputs) that other folders saved in their state files. Read-only.

# Values from the bucket/ folder
data "terraform_remote_state" "bucket" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/bucket"                  # The bucket/ folder's sub-folder in the bucket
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
