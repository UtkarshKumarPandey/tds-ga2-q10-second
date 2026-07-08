import time
import uuid
from collections import defaultdict, deque
from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

app = FastAPI()

EMAIL = "23f3003796@ds.study.iitm.ac.in"     
B = 14                                     
ALLOWED_ORIGINS = {
    "https://app-djdund.example.com",
    "https://exam.sanand.workers.dev",  
}

rate_buckets = defaultdict(deque)

def is_rate_limited(client_id: str) -> bool:
    now = time.time()
    q = rate_buckets[client_id]
    while q and now - q[0] > 10:
        q.popleft()
    if len(q) >= B:
        return True
    q.append(now)
    return False


class ContextAndCORSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        origin = request.headers.get("origin")

        if request.method == "OPTIONS":
            resp = JSONResponse(content={})
            if origin in ALLOWED_ORIGINS:
                resp.headers["Access-Control-Allow-Origin"] = origin
                resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
                resp.headers["Access-Control-Allow-Headers"] = "*"
                resp.headers["Vary"] = "Origin"
            return resp

        incoming_id = request.headers.get("x-request-id")
        request_id = incoming_id if incoming_id else str(uuid.uuid4())
        request.state.request_id = request_id

        client_id = request.headers.get("x-client-id", "anonymous")
        if is_rate_limited(client_id):
            resp = JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded"},
            )
        else:
            response = await call_next(request)
            resp = response

        resp.headers["X-Request-ID"] = request_id

        if origin in ALLOWED_ORIGINS:
            resp.headers["Access-Control-Allow-Origin"] = origin
            resp.headers["Vary"] = "Origin"
            resp.headers["Access-Control-Expose-Headers"] = "X-Request-ID, Retry-After"

        return resp


app.add_middleware(ContextAndCORSMiddleware)


@app.get("/ping")
async def ping(request: Request):
    return {"email": EMAIL, "request_id": request.state.request_id}
