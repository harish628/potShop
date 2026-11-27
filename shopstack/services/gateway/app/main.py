import os
import httpx
from fastapi import FastAPI, Request, Response
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="gateway")
Instrumentator().instrument(app).expose(app)

TARGETS = {
    "users": os.getenv("USER_URL", "http://user:8000"),
    "products": os.getenv("PRODUCT_URL", "http://product:8000"),
    "orders": os.getenv("ORDER_URL", "http://order:8000"),
}
FORWARD = {"authorization", "content-type", "x-admin-key"}
client = httpx.AsyncClient(timeout=10)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.api_route("/api/{service}", methods=["GET", "POST", "PUT", "DELETE"])
@app.api_route("/api/{service}/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def proxy(service: str, request: Request, path: str = ""):
    base = TARGETS.get(service)
    if not base:
        return Response('{"detail":"unknown service"}', 404, media_type="application/json")
    url = f"{base}/{service}" + (f"/{path}" if path else "")
    headers = {k: v for k, v in request.headers.items() if k.lower() in FORWARD}
    try:
        r = await client.request(request.method, url, params=request.query_params,
                                 content=await request.body(), headers=headers)
    except httpx.HTTPError:
        return Response('{"detail":"upstream unavailable"}', 502, media_type="application/json")
    return Response(r.content, r.status_code, media_type=r.headers.get("content-type"))
