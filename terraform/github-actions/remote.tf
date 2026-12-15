# Reads outputs from other folders' state files (read-only).

# Outputs of the artifact-registry/ folder
data "terraform_remote_state" "artifact_registry" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/artifact-registry"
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

# Outputs of the cloudrun/ folder
data "terraform_remote_state" "cloudrun" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/cloudrun"
  }
}

# Outputs of the load-balancer/ folder
data "terraform_remote_state" "load_balancer" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/load-balancer"
  }
}
