"""Optional FastAPI entrypoint for the enterprise read-only pilot.

Deploy only behind configured TLS ingress, request rate limits and trusted
OIDC issuer key lifecycle management. No OAuth flows or tokens are logged.
"""
from __future__ import annotations

import json
import sqlite3
from importlib.metadata import PackageNotFoundError, version as distribution_version
from collections.abc import Callable
from contextlib import asynccontextmanager
from fastapi import Request

from .enterprise_auth import AuthenticationDenied
from .enterprise_keysets import KeysetRejected
from .enterprise_audit import AuditIntegrityError
from .enterprise_gateway import AuthorizationDenied, EnterpriseGateway
from .enterprise_quota import AdmissionQuotaExceeded, AdmissionQuotaUnavailable


def create_app(gateway: EnterpriseGateway, *, max_body_bytes: int = 4096,
               cleanup: Callable[[], None] | None = None):
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import JSONResponse
    from starlette.concurrency import run_in_threadpool

    if not 256 <= max_body_bytes <= 65536:
        raise ValueError("HTTP body limit must be bounded")
    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            if cleanup is not None:
                cleanup()

    # Derive the running API version from the installed distribution rather
    # than hard-coding a stale alpha version in the HTTP entrypoint.
    try:
        api_version = distribution_version("neuralblitz-upaoi-mvp")
    except PackageNotFoundError:
        api_version = "uninstalled-source-checkout"
    app = FastAPI(title="UPAOI Read-only Enterprise Pilot", version=api_version, docs_url=None,
                  redoc_url=None, openapi_url=None, lifespan=lifespan)

    @app.middleware("http")
    async def do_not_cache(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.get("/health/live")
    async def liveness():
        return {"status": "up"}

    @app.get("/health/ready")
    async def readiness():
        try:
            await run_in_threadpool(gateway.check_ready)
        except Exception:
            raise HTTPException(status_code=503, detail="service not ready") from None
        return {"status": "ready"}

    @app.post("/v1/runs")
    async def run(request: Request):
        # Reject oversized bodies while streaming, before buffering entire payload.
        chunks, length = [], 0
        async for chunk in request.stream():
            length += len(chunk)
            if length > max_body_bytes:
                raise HTTPException(status_code=413, detail="request body too large")
            chunks.append(chunk)
        try:
            # RFC 9110 field duplication and duplicate JSON members can be
            # interpreted differently by intermediaries. Reject ambiguity
            # before any identity check, quota use, audit or adapter call.
            content_types = [v for k, v in request.scope.get("headers", [])
                             if k.lower() == b"content-type"]
            if (len(content_types) != 1 or
                    content_types[0].decode("latin-1").split(";")[0].strip().lower()
                    != "application/json"):
                raise ValueError("missing or ambiguous content type")

            def unique_members(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError("duplicate JSON field")
                    result[key] = value
                return result

            document = json.loads(b"".join(chunks).decode("utf-8"), object_pairs_hook=unique_members)
            if (not isinstance(document, dict) or set(document) != {"workflow_key", "request_id"}
                    or not all(isinstance(v, str) for v in document.values())):
                raise ValueError("unexpected request payload")
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise HTTPException(status_code=400, detail="invalid request payload") from None
        # A duplicate Authorization header creates ambiguous credentials.
        if sum(k.lower() == b"authorization" for k, _ in request.scope.get("headers", [])) != 1:
            raise HTTPException(status_code=401, detail="missing or ambiguous bearer credential")
        bearer = request.headers.get("authorization", "")
        if not bearer.startswith("Bearer ") or not 7 < len(bearer) <= 8200 or any(ch.isspace() for ch in bearer[7:]):
            raise HTTPException(status_code=401, detail="missing or invalid bearer token")
        try:
            result = await run_in_threadpool(
                gateway.execute, token=bearer[7:], workflow_key=document["workflow_key"],
                client_request_id=document["request_id"])
        except AuthenticationDenied:
            raise HTTPException(status_code=401, detail="invalid bearer token") from None
        except KeysetRejected:
            raise HTTPException(status_code=503, detail="identity verifier unavailable") from None
        except AuthorizationDenied:
            raise HTTPException(status_code=403, detail="not authorized") from None
        except AdmissionQuotaExceeded as exc:
            raise HTTPException(status_code=429, detail="request admission limit reached",
                                headers={"Retry-After": str(exc.retry_after_seconds)}) from None
        except AdmissionQuotaUnavailable:
            raise HTTPException(status_code=503, detail="service admission unavailable") from None
        except sqlite3.Error:
            raise HTTPException(status_code=503, detail="service storage unavailable") from None
        except AuditIntegrityError:
            # Audit rollback/missing checkpoints disable admission; no provider call.
            raise HTTPException(status_code=503, detail="service audit integrity unavailable") from None
        # A blocked run is not a successful execution. Avoid 200 on policy failures.
        status_code = {"COMPLETED": 200, "BLOCKED": 409, "FAILED": 424}[result["status"]]
        return JSONResponse(status_code=status_code, content=result)

    return app
