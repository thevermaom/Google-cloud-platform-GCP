# Reads outputs from other folders' state files (read-only).

# Outputs of the cloudrun/ folder
data "terraform_remote_state" "cloudrun" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/cloudrun"
  }
}
