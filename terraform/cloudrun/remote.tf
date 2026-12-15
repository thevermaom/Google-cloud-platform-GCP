# Reads values (outputs) saved by other folders. Read-only.

# Values from the vpc/ folder
data "terraform_remote_state" "vpc" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/vpc"
  }
}

# Values from the bucket/ folder
data "terraform_remote_state" "bucket" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/bucket"
  }
}

# Values from the secrets/ folder
data "terraform_remote_state" "secrets" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/secrets"
  }
}

# Values from the sql/ folder
data "terraform_remote_state" "sql" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/sql"
  }
}

# Values from the redis/ folder
data "terraform_remote_state" "redis" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/redis"
  }
}

# Values from the iam/ folder
data "terraform_remote_state" "iam" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/iam"
  }
}
