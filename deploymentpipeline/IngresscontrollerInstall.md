Install NGINX Ingress Controller (one-time per cluster)
Run these once, before your first deploy of the Potshop overlay.
1. Connect to your cluster (EKS)
aws eks update-kubeconfig --name <your-cluster-name> --region ap-southeast-2
2. Add the Helm repo
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo update
3. Install the controller
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
  --namespace ingress-nginx \
  --create-namespace
4. Check it is running
kubectl get pods -n ingress-nginx
kubectl get ingressclass
You should see one controller pod in Running state and an ingress class named nginx.
5. Get the load balancer address
kubectl get svc -n ingress-nginx ingress-nginx-controller
The EXTERNAL-IP column shows an AWS load balancer hostname (it can take a minute or two to appear). Point your domain to it with a CNAME record.
6. Then deploy Potshop
kubectl apply -k overlays/dev
Notes
• Make sure the host in base/ingress.yaml matches your domain.
• To test before DNS is ready, call the load balancer address with a Host header, for example: curl -H "Host: potshop.example.com" http://<load-balancer-address>/
• Requires helm and kubectl installed on the machine where you run these.