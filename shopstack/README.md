# shopstack: a Python microservices shop for learning DevOps

Storefront ("Loam", a houseplant shop) backed by four FastAPI services and MySQL.

```
browser -> frontend (nginx) -> gateway -> user    -> mysql (db: users)
                                       -> product -> mysql (db: products)
                                       -> order   -> mysql (db: orders)
                                                  -> product (HTTP, reserves stock)
prometheus scrapes /metrics on every service; grafana reads prometheus
```

## Run it
```bash
docker compose up --build
```
This builds the six project-owned images (four APIs, frontend, and MySQL initialization image); Prometheus and Grafana use upstream images. Shop: http://localhost:8080 | Prometheus: :9090 | Grafana: :3000 (admin/admin)

## Publish images to ECR and run on EC2
The Jenkins pipeline at `../../imagePIpeline/jenkinsfile` creates one ECR repository per component under `REPOSITORY_NAME` and pushes an immutable tag equal to the Jenkins build number. It uses the AWS identity available to the Jenkins agent; attach an IAM role to that agent with STS identity and ECR repository, upload, and push permissions. No AWS access keys or credential ID are pipeline inputs.

On the EC2 instance, attach an instance role with ECR pull permissions. Create an untracked `.env` in this directory with `ECR_REGISTRY`, `REPOSITORY_NAME`, `IMAGE_TAG`, `SECRET_KEY`, `ADMIN_KEY`, `MYSQL_ROOT_PASSWORD`, and `MYSQL_PASSWORD`. Set `IMAGE_TAG` to the Jenkins build number printed in the build log, and use strong secrets; URL-encode special characters in `MYSQL_PASSWORD` because it is also used in database URLs. Then authenticate and start the published images:
```bash
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin "$ECR_REGISTRY"
docker compose pull
docker compose up -d --no-build
docker compose ps
```
The EC2 instance needs Docker Compose and outbound access to ECR. Do not put AWS access keys in `.env`; use the instance role.

## Run tests (per service, no Docker needed; uses SQLite)
```bash
cd services/user && pip install -r requirements-dev.txt && python -m pytest -q
```

## Try the API
```bash
curl localhost:8000/api/products
curl -XPOST localhost:8000/api/users/register -H 'content-type: application/json' -d '{"email":"a@b.co","password":"hunter2hunter2"}'
```

## Deploy to Kubernetes (kind/minikube/k3d)
```bash
# Set AWS_ACCOUNT_ID, AWS_REGION, REPOSITORY_NAME, and IMAGE_TAG in the shell.
# 1. Render the ECR image references and apply the manifests:
for file in k8s/*.yaml; do envsubst < "$file" | kubectl apply -f -; done
# 2. Ensure the cluster nodes can pull from ECR, then install ingress-nginx.
# 3. open http://shop.localtest.me
```

## DevOps learning path (do these in order)
1. **Docker**: read each Dockerfile; make images smaller (multi-stage, pin digests); add `.dockerignore`.
2. **Compose**: add a healthcheck to each service; add Redis and cache the product list.
3. **CI**: open a PR and watch `.github/workflows/ci.yml`; add `ruff` linting and a Trivy image scan.
4. **Kubernetes**: scale `order` to 5 replicas, break a probe on purpose, do a rolling update, add a HorizontalPodAutoscaler.
5. **Config and secrets**: move `k8s/00-namespace-secrets.yaml` to Sealed Secrets or External Secrets.
6. **Helm / Kustomize**: template the repeated k8s files (dev vs prod overlays).
7. **GitOps**: install Argo CD and point it at `k8s/`.
8. **Observability**: build a Grafana dashboard (request rate, p95 latency, 5xx); add Loki for logs and OpenTelemetry tracing.
9. **Infrastructure as code**: provision a cluster and managed MySQL (RDS/Cloud SQL) with Terraform.

## Known gaps (good exercises)
- Order creation is not transactional across services: if item 2 fails after item 1 is reserved, stock stays reserved. Implement a saga or a compensating "release" endpoint.
- Services share one MySQL server (separate databases). Production would use managed or separate instances.
- Add rate limiting and JWT verification at the gateway; add payments as a fifth service with a message queue (RabbitMQ/Redis streams).

## Before going anywhere real
- Replace every dev secret (`SECRET_KEY`, `ADMIN_KEY`, DB passwords); the code falls back to dev defaults if env vars are missing.
- The gateway forwards `X-Admin-Key` from the public internet. Put admin routes behind a separate internal path.
- Terminate TLS at the ingress (cert-manager + Let's Encrypt).
