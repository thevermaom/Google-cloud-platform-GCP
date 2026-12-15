# remote.tf: reads values (outputs) that other folders saved in their state files. Read-only.

# Values from the artifact-registry/ folder
data "terraform_remote_state" "artifact_registry" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/artifact-registry"       # The artifact-registry/ folder's sub-folder in the bucket
  }
}

# Values from the iam/ folder
data "terraform_remote_state" "iam" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/iam"                     # The iam/ folder's sub-folder in the bucket
  }
}

# Values from the cloudrun/ folder
data "terraform_remote_state" "cloudrun" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/cloudrun"                # The cloudrun/ folder's sub-folder in the bucket
  }
}

# Values from the load-balancer/ folder
data "terraform_remote_state" "load_balancer" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/load-balancer"           # The load-balancer/ folder's sub-folder in the bucket
  }
}
