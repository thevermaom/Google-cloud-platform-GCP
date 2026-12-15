# remote.tf: reads values (outputs) that other folders saved in their state files. Read-only.

# Values from the cloudrun/ folder
data "terraform_remote_state" "cloudrun" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/cloudrun"                # The cloudrun/ folder's sub-folder in the bucket
  }
}
