# GCP: Cloud Run in a VPC behind a Load Balancer, with Cloud SQL, Redis and GCS

```
DNS (nip.io / Cloudflare) ─► Global HTTP(S) LB ─► Serverless NEG ─► Cloud Run "backoffice" (asia-south1)
                                                                        │  Direct VPC egress (app-vpc / 10.10.0.0/24)
                                                                        ├─► Cloud SQL Postgres (private IP)   ≈ RDS
                                                                        ├─► Memorystore Redis (private IP)    ≈ ElastiCache
                                                                        └─► GCS bucket                         ≈ S3
GitHub push ─► GitHub Actions ─► Artifact Registry ─► gcloud run deploy (new revision)
```

```
.github/workflows/deploy.yml   CI/CD: build image → Artifact Registry → Cloud Run
app/                           FastAPI app + Dockerfile (the Masala Corner website)
terraform/                     Infrastructure: one folder per GCP service, each with its own state
  apis/                        turns on the Google Cloud APIs
  vpc/                         VPC, Mumbai subnet, private services access
  artifact-registry/           Docker image registry
  bucket/                      GCS bucket for receipts
  secrets/                     DB password + kitchen PIN in Secret Manager
  sql/                         Cloud SQL Postgres (private IP)
  redis/                       Memorystore Redis (private IP)
  iam/                         Cloud Run runtime service account + its permissions
  cloudrun/                    Cloud Run service (settings; the image comes from CI)
  load-balancer/               static IP, serverless NEG, HTTP/HTTPS LB, managed cert
  github-actions/              keyless GitHub → GCP login + deployer account
```

Each `terraform/<folder>/` contains:
- `main.tf`: the resources.
- `provider.tf`: provider versions and state location. The bucket is `gold-gadget-457322-s4-app-tfstate` for every folder, and the prefix is `terraform/<folder>`.
- `variables.tf`: inputs, with defaults.
- `outputs.tf`: values other folders can read.
- `remote.tf`, only when the folder needs other folders' outputs: reads them with `terraform_remote_state`.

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
gcloud storage buckets create gs://$PROJECT_ID-app-tfstate --location=asia-south1 --uniform-bucket-level-access
```

If you use a different project, change the `project_id` default in each `variables.tf` and the `bucket` in each `provider.tf` and `remote.tf`.

Run Terraform **inside each folder, in this order**. Each folder reads the outputs of the folders before it.

```bash
cd terraform
for f in apis vpc artifact-registry bucket secrets sql redis iam cloudrun load-balancer github-actions; do
  (cd $f && terraform init && terraform apply)
done
```

| Order | Folder | Needs |
|---|---|---|
| 1 | `apis` | — |
| 2 | `vpc`, `artifact-registry`, `bucket`, `secrets` | apis |
| 3 | `sql` (~10 min), `redis` (~10 min) | vpc (+ secrets for sql) |
| 4 | `iam` | bucket, secrets |
| 5 | `cloudrun` | vpc, bucket, secrets, sql, redis, iam |
| 6 | `load-balancer` | cloudrun |
| 7 | `github-actions` | artifact-registry, iam, cloudrun, load-balancer |

This creates:
- **Step 2:** `app-vpc` (custom mode)
- **Step 3:** `app-subnet-asia-south1` (Mumbai), 10.10.0.0/24
- **Step 4:** Cloud Run `backoffice`, attached to the subnet through Direct VPC egress. Ingress is limited to the LB only. It starts on a placeholder "hello" image.
- **Step 5:** Global external Application LB with a static IP. It serves HTTP on :80 and HTTPS on :443 with a Google-managed certificate.
- **Step 6:** Cloud SQL Postgres 16 (private IP only), Memorystore Redis 1 GB, and a GCS bucket. The DB password is stored in Secret Manager. The connection details reach Cloud Run as env vars.
- Also: an Artifact Registry repo, plus a Workload Identity Federation pool and a deployer SA so GitHub can deploy without a JSON key.

**DNS:** by default the app is served at `http://<LB_IP>.nip.io`. nip.io is public DNS that resolves to the IP in the name. To use your own domain on Cloudflare:
1. In `terraform/load-balancer/`, run `terraform apply -var domain=app.yourdomain.com`, or change the `domain` default in `variables.tf`.
2. In Cloudflare, add an `A` record from `app` to `lb_ip`, with **DNS only (grey cloud)** set. The orange cloud blocks Google's certificate from being issued. You can switch to the orange cloud after the certificate is ACTIVE, with SSL mode = Full.
3. Check the certificate with `gcloud compute ssl-certificates list`. It takes 15–60 minutes to become ACTIVE. HTTP works right away.

## Step 7: Deploy the app with GitHub Actions

```bash
cd ..                       # repo root
git init && git add . && git commit -m "GCP cloud run e2e"
gh auth login
gh repo create <repo> --private --source=. --push      # must match github_repo in terraform/github-actions/variables.tf

# Copy the Terraform outputs into GitHub Actions variables:
cd terraform/github-actions
terraform output -json github_actions_variables | jq -r 'to_entries[] | "\(.key) \(.value)"' |
  while read k v; do gh variable set "$k" --body "$v"; done
cd ../..
```

Then push any change under `app/`, or start the workflow by hand: **Actions → Deploy app to Cloud Run → Run workflow**.
The workflow builds the image, pushes it to Artifact Registry, runs `gcloud run deploy`, and then calls `APP_URL/e2e` through the LB.

## Verify end to end

```bash
APP=$(cd terraform/load-balancer && terraform output -raw app_url_http)
curl -s $APP/            # the Masala Corner website
curl -s $APP/e2e | jq    # inserts a DB row, INCRs Redis, writes and reads a GCS object; "ok": true
curl -s $APP/api/menu | jq .source   # "sql" the first time, then "redis" for 60 s
gcloud storage ls gs://$PROJECT_ID-app-data/receipts/
curl -s https://<service>-<hash>.asia-south1.run.app/  # direct URL → 404/403 (ingress is LB-only), as intended
```

## The website: Masala Corner (restaurant menu & orders)

Open `http://<LB_IP>.nip.io/`. The page is [app/static/index.html](app/static/index.html) and the API is [app/web.py](app/web.py).

- **Menu:** browse dishes by category, add them to a cart, choose a table, and place an order.
- **My orders:** live status (Received → Preparing → Ready → Served) and a receipt.
- **Kitchen:** for staff, behind a PIN. An orders board moves orders along, and dishes can be marked sold out. To see the PIN: `cd terraform/secrets && terraform output -raw kitchen_pin`.

| Service | What it does here |
|---|---|
| Cloud SQL | `menu_items` (seeded on first start), `orders`, `order_items`. Totals are always computed on the server. |
| Redis | the menu cache `menu:v1` (60 s, cleared when the kitchen changes availability), the "Popular today" ranking `popular:<date>` (a sorted set), and rate limits |
| Cloud Storage | one receipt per order at `receipts/<code>.html`, served by the app from the private bucket |
| Secret Manager | the DB password and the kitchen PIN, passed to Cloud Run as env vars |

## Cost and cleanup

The approximate monthly cost while it runs is: Redis 1 GB basic about $35, LB about $18, Cloud SQL f1-micro about $10, and Cloud Run near $0 when idle.
To tear it all down, destroy the folders in **reverse** order:

```bash
cd terraform
for f in github-actions load-balancer cloudrun iam redis sql secrets bucket artifact-registry vpc apis; do
  (cd $f && terraform destroy)
done
```

Note: a destroyed Workload Identity pool stays soft-deleted for 30 days. To recreate it within that window, use a different `workload_identity_pool_id`.
