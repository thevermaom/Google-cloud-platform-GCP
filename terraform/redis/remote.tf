# Reads values (outputs) saved by other folders. Read-only.

# Values from the vpc/ folder
data "terraform_remote_state" "vpc" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/vpc"
  }
}
