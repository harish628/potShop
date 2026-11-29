#!/usr/bin/env bash
# Usage: ./deploy.sh dev|staging|prod
set -euo pipefail
ENV=${1:?usage: ./deploy.sh dev|staging|prod}
kubectl apply -k overlays/$ENV
kubectl -n potshop rollout status statefulset/mysql --timeout=180s
for d in user product order gateway frontend; do
  kubectl -n potshop rollout status deployment/$d --timeout=180s
done
kubectl -n potshop get pods,svc,ingress
