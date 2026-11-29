# Potshop Kubernetes manifests (Kustomize)

## Services and ports (assumed - adjust if yours differ)
| Service  | Port | Type        |
|----------|------|-------------|
| frontend | 80   | Deployment  |
| gateway  | 8080 | Deployment  |
| user     | 8081 | Deployment  |
| product  | 8082 | Deployment  |
| order    | 8083 | Deployment  |
| mysql    | 3306 | StatefulSet |

Routing: `/` -> frontend, `/api` -> gateway -> user/product/order -> mysql.

## Before deploying
1. Edit `base/secrets.yaml` (replace CHANGE_ME values) or switch to External Secrets.
2. Edit the host in `base/ingress.yaml` (and ingressClassName if using ALB).
3. Make sure the cluster can pull from ECR:
   - EKS: attach AmazonEC2ContainerRegistryReadOnly to the node role (or use IRSA).
   - Other clusters: create an imagePullSecret from `aws ecr get-login-password` (expires every 12h).
4. Env var names in `base/configmap.yaml` are guesses; align them with what your apps read.
5. ECR tags are mutable: push unique tags (git SHA / semver) and set them in `overlays/*/kustomization.yaml`.

## Deploy
```
kubectl kustomize overlays/dev      # preview
./deploy.sh dev                     # apply
```
Prod includes HPAs (requires metrics-server).

## Layout
```
base/       shared manifests (namespace, config, secrets, mysql, 5 services, ingress)
overlays/   dev (1 replica) | staging (2) | prod (3 + HPA)
```
