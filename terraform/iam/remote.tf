# Reads outputs from other folders' state files (read-only).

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
