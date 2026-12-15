# Reads outputs from other folders' state files (read-only).

# Outputs of the vpc/ folder
data "terraform_remote_state" "vpc" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/vpc"
  }
}

# Outputs of the bucket/ folder
data "terraform_remote_state" "bucket" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/bucket"
  }
}

# Outputs of the secrets/ folder
data "terraform_remote_state" "secrets" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/secrets"
  }
}

# Outputs of the sql/ folder
data "terraform_remote_state" "sql" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/sql"
  }
}

# Outputs of the redis/ folder
data "terraform_remote_state" "redis" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/redis"
  }
}

# Outputs of the iam/ folder
data "terraform_remote_state" "iam" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/iam"
  }
}
