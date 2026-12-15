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

# Values from the sql/ folder
data "terraform_remote_state" "sql" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/sql"                     # The sql/ folder's sub-folder in the bucket
  }
}

# Values from the redis/ folder
data "terraform_remote_state" "redis" {
  backend = "gcs" # That folder's state is stored in a GCS bucket

  # Where to find it
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate" # Bucket that holds all the state files
    prefix = "terraform/redis"                   # The redis/ folder's sub-folder in the bucket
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
