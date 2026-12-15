# GCP: Cloud Run in a VPC behind a Load Balancer, with Cloud SQL, Redis and GCS

```
DNS (nip.io / Cloudflare) ─► Global HTTP(S) LB ─► Serverless NEG ─► Cloud Run "backoffice" (asia-south1)
                                                                        │  Direct VPC egress (app-vpc / 10.10.0.0/24)
                                                                        ├─► Cloud SQL Postgres (private IP)   ≈ RDS
                                                                        ├─► Memorystore Redis (private IP)    ≈ ElastiCache
                                                                        └─► GCS bucket                         ≈ S3
GitHub push ─► GitHub Actions ─► Artifact Registry ─► gcloud run deploy (new revision)
```

| Folder | What it holds | Who applies it |
|---|---|---|
| `infra/` | VPC, subnet, Cloud SQL, Redis, bucket, Cloud Run config, LB, IAM, GitHub OIDC trust | **Terraform** (from your laptop) |
| `app/` | FastAPI app + Dockerfile | **GitHub Actions** (`.github/workflows/deploy.yml`) |

AWS ↔ GCP: an AWS VPC is per region. A GCP VPC is **global**, and only its **subnets** are regional.

---

## Step 0: Tools (one time, on the Mac)

```bash
brew install --cask google-cloud-sdk
brew install terraform gh
gcloud auth login
gcloud auth application-default login      # credentials Terraform uses
```

## Step 1: GCP account ✅ (already done)

Find the **project ID**. This is not the name "My First Project". It looks like `my-first-project-123456`:

```bash
gcloud projects list
export PROJECT_ID=<your-project-id>
gcloud config set project $PROJECT_ID
```

Billing must be linked to the project. Check under Console → Billing.

## Steps 2–6: Infrastructure with Terraform

```bash
# Bucket for the Terraform state (one time)
gcloud storage buckets create gs://$PROJECT_ID-tfstate --location=asia-south1 --uniform-bucket-level-access

cd infra
cp terraform.tfvars.example terraform.tfvars   # set project_id and github_repo = "<gh-user>/<repo>"
terraform init -backend-config="bucket=$PROJECT_ID-tfstate"
terraform plan
terraform apply        # ~15–20 min; Cloud SQL and Redis are the slow parts
terraform output
```

This creates:
- **Step 2:** `app-vpc` (custom mode)
- **Step 3:** `app-subnet-asia-south1` (Mumbai), 10.10.0.0/24
- **Step 4:** Cloud Run `backoffice`, attached to the subnet through Direct VPC egress. Ingress is limited to the LB only. It starts on a placeholder "hello" image.
- **Step 5:** Global external Application LB with a static IP. It serves HTTP on :80 and HTTPS on :443 with a Google-managed certificate.
- **Step 6:** Cloud SQL Postgres 16 (private IP only), Memorystore Redis 1 GB, and a GCS bucket. The DB password is stored in Secret Manager. The connection details reach Cloud Run as env vars.
- Also: an Artifact Registry repo, plus a Workload Identity Federation pool and a deployer SA so GitHub can deploy without a JSON key.

**DNS:** by default the app is served at `http://<LB_IP>.nip.io`. nip.io is public DNS that resolves to the IP in the name. To use your own domain on Cloudflare:
1. Set `domain = "app.yourdomain.com"` in `terraform.tfvars` and run `terraform apply`.
2. In Cloudflare, add an `A` record from `app` to `lb_ip`, with **DNS only (grey cloud)** set. The orange cloud blocks Google's certificate from being issued. You can switch to the orange cloud after the certificate is ACTIVE, with SSL mode = Full.
3. Check the certificate with `gcloud compute ssl-certificates list`. It takes 15–60 minutes to become ACTIVE. HTTP works right away.

## Step 7: Deploy the app with GitHub Actions

```bash
cd ..                       # repo root
git init && git add . && git commit -m "GCP cloud run e2e"
gh auth login
gh repo create <repo> --private --source=. --push      # must match github_repo in tfvars

# Copy the Terraform outputs into GitHub Actions variables:
cd infra
terraform output -json github_actions_variables | jq -r 'to_entries[] | "\(.key) \(.value)"' |
  while read k v; do gh variable set "$k" --body "$v"; done
cd ..
```

Then push any change under `app/`, or start the workflow by hand: **Actions → Deploy app to Cloud Run → Run workflow**.
The workflow builds the image, pushes it to Artifact Registry, runs `gcloud run deploy`, and then calls `APP_URL/e2e` through the LB.

## Verify end to end

```bash
APP=$(cd infra && terraform output -raw app_url_http)
curl -s $APP/            # served by your revision, not "hello"
curl -s $APP/e2e | jq    # inserts a DB row, INCRs Redis, writes and reads a GCS object; "ok": true
curl -s $APP/visits | jq # last 10 DB rows, Redis counter, GCS objects
gcloud storage ls gs://$PROJECT_ID-app-data/visits/
curl -s https://<service>-<hash>.asia-south1.run.app/  # direct URL → 404/403 (ingress is LB-only), as intended
```

## The interactive website

Open `http://<LB_IP>.nip.io/`. It's written for non-technical visitors. Every button sends a real request, and the page animates the path that request takes on an architecture diagram. Each step is explained in plain words, with times measured on the server.

- Page: [app/static/index.html](app/static/index.html), with no build step and no external libraries.
- API: [app/web.py](app/web.py). Every response includes `steps`, the real backend calls this request made, each timed.

| Button | Cloud SQL | Redis | Cloud Storage |
|---|---|---|---|
| (page load) | `SELECT count(*)` | `INCR site:visitors` | — |
| Read messages | `SELECT … LIMIT 30`, only if the cache is empty | `GET guestbook:messages`; on a miss, `SET … EX 30` | — |
| Save my message | `INSERT INTO notes` | rate limit `INCR`; `DEL guestbook:messages` | — |
| Upload photo | `INSERT` (stores the object path) | rate limit `INCR` | upload to `uploads/<id>.<ext>` |
| Ask the server | — | — | — (reports the Cloud Run container and version) |

Writes are limited to 10 per minute per visitor. Only images (PNG, JPEG, GIF, WebP, up to 3 MB, checked by file signature) are accepted. Photos are served through the app from the private bucket.

## Cost and cleanup

The approximate monthly cost while it runs is: Redis 1 GB basic about $35, LB about $18, Cloud SQL f1-micro about $10, and Cloud Run near $0 when idle.
To tear it all down:

```bash
cd infra && terraform destroy
```

Note: a destroyed Workload Identity pool stays soft-deleted for 30 days. To recreate it within that window, use a different `workload_identity_pool_id`.
