# Masala Corner on Google Cloud

A restaurant website (menu + orders) running on Google Cloud in Mumbai.
**Live:** http://136.68.160.178.nip.io

## How it works

```
Visitor
  │  http://136.68.160.178.nip.io
  ▼
Load balancer ──► Cloud Run (the app) ──► Cloud SQL    menu + orders
                       │                ├─► Redis        menu cache, "popular today"
                       │                └─► Bucket       receipts
                       └─ inside a private network (VPC), Mumbai
```

| GCP service | AWS equivalent | Used for |
|---|---|---|
| Cloud Run | ECS / Fargate | runs the app |
| Cloud SQL (PostgreSQL) | RDS | menu and orders |
| Memorystore (Redis) | ElastiCache | menu cache, popular dishes, spam limits |
| Cloud Storage | S3 | order receipts |
| Load balancer | ALB | public address + HTTPS |
| Secret Manager | Secrets Manager | DB password, kitchen PIN |

## Folders

```
app/                      the website (Python + HTML/CSS/JS)
terraform/                the infrastructure, one folder per service
.github/workflows/        automatic deploy when app/ changes
```

- **Infrastructure** is changed only with Terraform, from your laptop.
- **The app** is deployed only by GitHub Actions: push a change under `app/` to `main`.

## Terraform

Each folder has its own state and these files:

| File | What's in it |
|---|---|
| `main.tf` | the resources |
| `provider.tf` | plugins + where the state is saved |
| `variables.tf` | settings (project, region…) |
| `outputs.tf` | values other folders can use |
| `remote.tf` | reads other folders' values (only where needed) |

**Create everything:** run the folders in this order. Each one uses values from the ones before it.

```bash
cd terraform
for f in apis vpc artifact-registry bucket secrets sql redis iam cloudrun load-balancer github-actions; do
  (cd $f && terraform init && terraform apply)
done
```

**Change one thing:** go into its folder, e.g. `cd terraform/redis && terraform plan && terraform apply`.

**Delete everything:** same loop, in reverse order, with `terraform destroy`.

## First-time setup

1. Install the tools: `gcloud`, `terraform`, `gh`.
2. Log in: `gcloud auth login` and `gcloud auth application-default login`.
3. Create the state bucket (once): `gcloud storage buckets create gs://gold-gadget-457322-s4-app-tfstate --location=asia-south1`
4. Run Terraform (see above).
5. Give GitHub the values it needs:
   ```bash
   cd terraform/github-actions
   terraform output -json github_actions_variables | jq -r 'to_entries[] | "\(.key) \(.value)"' |
     while read k v; do gh variable set "$k" --body "$v"; done
   ```
6. Push to `main`. GitHub Actions builds and deploys the app.

## Using the website

- **Menu:** add dishes, pick a table, place the order.
- **My orders:** live status (Received → Preparing → Ready → Served) and a receipt.
- **Kitchen:** staff only. Get the PIN with `cd terraform/secrets && terraform output -raw kitchen_pin`.

## Checks

```bash
curl http://136.68.160.178.nip.io/healthz   # app is running
curl http://136.68.160.178.nip.io/e2e       # Cloud SQL + Redis + bucket all work ("ok": true)
```

## Cost

About ₹200–300 a day while running (mostly Redis, the load balancer and Cloud SQL). Cloud Run costs nearly nothing when idle.



# application in GCP (how it is working ) and what each files does

https://claude.ai/artifact/5LHuFByg9ubjwbr8afr2E4#console





