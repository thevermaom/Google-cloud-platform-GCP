# CLAUDE.md

## Project

- Restaurant website "Masala Corner" on GCP project `gold-gadget-457322-s4`, region `asia-south1` (Mumbai).
- Path: DNS (`<LB_IP>.nip.io`) → global HTTP(S) load balancer → Cloud Run `backoffice` (in VPC `app-vpc`) → Cloud SQL Postgres, Memorystore Redis, GCS bucket.
- The same project also holds someone else's `gcp-practice-*` stack. Never touch resources or state outside our own names and state bucket.

## Terraform structure (rule)

- One folder per GCP service inside `terraform/`: `apis/`, `vpc/`, `artifact-registry/`, `bucket/`, `secrets/`, `sql/`, `redis/`, `iam/`, `cloudrun/`, `load-balancer/`, `github-actions/`.
- Each folder has its own state: bucket `gold-gadget-457322-s4-app-tfstate`, prefix `terraform/<folder>`.
- Each folder has `main.tf`, `provider.tf`, `variables.tf`, `outputs.tf`, plus `remote.tf` if it reads other folders' outputs (`terraform_remote_state`).
- Run Terraform inside a service folder, never in `terraform/` itself.
- Apply order: apis → vpc, artifact-registry, bucket, secrets → sql, redis → iam → cloudrun → load-balancer → github-actions. Destroy in reverse.
- Pass values between folders through `outputs.tf` + `remote.tf`. Never hard-code another folder's resource IDs.

## Keep it simple (rule)

- The user is learning: keep every file short, with plain-English comments, one job per file.
- `app/`: `main.py` wires things up; one file per feature (`menu.py`, `orders.py`, `kitchen.py`, `health.py`); the page is `static/index.html` + `style.css` + `app.js`.

## App and deploys (rule)

- Infrastructure changes go through Terraform only. App code changes go through GitHub Actions only (push to `main` under `app/`).
- Terraform ignores the Cloud Run image (`ignore_changes`), so a Terraform apply never rolls back a deploy.
- Keep `/healthz` and `/e2e` in the app: the CI smoke test calls `/e2e` through the load balancer.
- Secrets (DB password, kitchen PIN) live in Secret Manager (`terraform/secrets/`). Never put them in code or in GitHub.
