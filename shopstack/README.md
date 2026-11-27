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
Shop: http://localhost:8080 | API docs for one service: add `ports` in compose, then /docs | Prometheus: :9090 | Grafana: :3000 (admin/admin)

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
# 1. push to GitHub so CI publishes images to ghcr.io, then replace YOUR_GITHUB_USER in k8s/*.yaml
# 2. install an ingress controller (ingress-nginx), then:
kubectl apply -f k8s/
# 3. open http://shop.localtest.me
# NOTE: new ghcr.io packages are private. Make them public (GitHub > Packages > Settings)
#       or create an imagePullSecret, otherwise pods sit in ImagePullBackOff.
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
