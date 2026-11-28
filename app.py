import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import FastAPI, Header, HTTPException
from optimizer.solver import OptimizeRequest, optimize

app = FastAPI(
    title="TEACH-OPT Optimization API",
    version="2.0.0",
    description="Vercel-hosted FastAPI and OR-Tools CP-SAT optimizer",
)


def verify_supabase_access_token(authorization: str | None):
    """Validate the caller's Supabase access token through Supabase Auth."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Autentikasi diperlukan")

    supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    anon_key = os.environ.get("SUPABASE_ANON_KEY", "")
    if not supabase_url or not anon_key:
        raise HTTPException(
            status_code=503,
            detail="Konfigurasi autentikasi backend belum lengkap",
        )

    token = authorization.split(" ", 1)[1].strip()
    request = Request(
        f"{supabase_url}/auth/v1/user",
        headers={
            "apikey": anon_key,
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=8) as response:
            user = json.loads(response.read().decode("utf-8"))
            if not user.get("id"):
                raise HTTPException(status_code=401, detail="Token tidak valid")
            return user
    except HTTPError:
        raise HTTPException(status_code=401, detail="Sesi tidak valid atau kedaluwarsa")
    except (URLError, TimeoutError):
        raise HTTPException(status_code=503, detail="Layanan autentikasi sementara tidak tersedia")


@app.get("/api/health")
def health():
    return {"status": "ok", "application": "TEACH-OPT", "engine": "OR-Tools CP-SAT"}


@app.post("/api/optimize")
def optimize_endpoint(
    payload: OptimizeRequest,
    authorization: str | None = Header(default=None),
):
    verify_supabase_access_token(authorization)
    return optimize(payload)
