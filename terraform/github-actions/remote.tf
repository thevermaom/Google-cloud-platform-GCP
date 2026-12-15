# Reads values (outputs) saved by other folders. Read-only.

# Values from the artifact-registry/ folder
data "terraform_remote_state" "artifact_registry" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/artifact-registry"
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

# Values from the cloudrun/ folder
data "terraform_remote_state" "cloudrun" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/cloudrun"
  }
}

# Values from the load-balancer/ folder
data "terraform_remote_state" "load_balancer" {
  backend = "gcs"
  config = {
    bucket = "gold-gadget-457322-s4-app-tfstate"
    prefix = "terraform/load-balancer"
  }
}
