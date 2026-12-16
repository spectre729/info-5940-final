"""Run the authenticated U01 backend on a trusted loopback HTTPS listener."""

import json
import logging
from contextlib import asynccontextmanager
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates
from starlette.types import ASGIApp, Receive, Scope, Send

from app.contracts.types import AppError, ErrorCode, Principal, PrincipalId
from app.delivery.service import DeliveryService
from app.delivery.smtp import SmtpTransport
from app.discovery.sources import SEARCH_URLS, SourceClient
from app.foundation.access import CredentialPurpose, PrivateVolume, attest_macos_volume, local_tls_context, macos_credential
from app.foundation.audit import UnixAuditSink
from app.foundation.recovery import BackupManager, DeletionLedger
from app.foundation.storage import Store
from app.model_gateway.client import Gemini, ModelGateway
from app.web.routes import Backend, router

logger = logging.getLogger(__name__)
MAX_REQUEST_BYTES = 12 * 1024 * 1024
STATUS = {
    ErrorCode.VALIDATION: 422,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.CONFLICT: 409,
    ErrorCode.TIMEOUT: 504,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.UNAVAILABLE: 503,
    ErrorCode.PARTIAL: 503,
}


class BrowserJSON(JSONResponse):
    def render(self, content) -> bytes:
        # Escapes malformed Unicode from older persisted listings as well as
        # ordinary Unicode, so a listing is still readable through the API.
        return json.dumps(content, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()


class LocalBoundary:
    """Reject foreign origins and cap the body before JSON or Base64 parsing."""

    def __init__(self, app: ASGIApp, *, origin: str):
        self.app = app
        self.origin = origin
        self.host = urlsplit(origin).netloc

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        request_id = uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        sent = False

        async def secured_send(message):
            nonlocal sent
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                response_headers["Content-Security-Policy"] = (
                    "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
                )
                response_headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
                response_headers["X-Content-Type-Options"] = "nosniff"
                response_headers["X-Frame-Options"] = "DENY"
                response_headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
                response_headers["Cache-Control"] = "no-store"
                response_headers["X-Request-ID"] = request_id
                sent = True
            await send(message)

        async def reject(code: str, status: int):
            await BrowserJSON(
                {"error": code, "request_id": request_id}, status_code=status,
            )(scope, receive, secured_send)

        if scope["scheme"] != "https" or headers.getlist("host") != [self.host]:
            await reject("forbidden", 403)
            return
        if scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            if headers.getlist("origin") != [self.origin]:
                await reject("forbidden", 403)
                return
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(chunk) > MAX_REQUEST_BYTES - len(body):
                    await reject("request_too_large", 413)
                    return
                body.extend(chunk)
                if not message.get("more_body"):
                    break
            if body and headers.get("content-type", "").split(";")[0].lower() != "application/json":
                await reject("unsupported_media_type", 415)
                return
            reread = False

            async def receive_buffered():
                nonlocal reread
                if reread:
                    return await receive()
                reread = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            app_receive = receive_buffered
        else:
            app_receive = receive
        try:
            await self.app(scope, app_receive, secured_send)
        except Exception:
            if sent:
                raise
            # Avoid writing exceptions containing provider responses or private text.
            logger.error("Local web request failed", extra={"request_id": request_id})
            await reject("unavailable", 503)


def create_app(backend: Backend, *, origin: str) -> FastAPI:
    parsed = urlsplit(origin)
    if (
        parsed.scheme != "https" or not parsed.hostname
        or not ip_address(parsed.hostname).is_loopback or parsed.username is not None
        or origin != f"https://{parsed.netloc}"
    ):
        raise ValueError("Expected an HTTPS loopback origin")

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        backend.start()
        try:
            yield
        finally:
            await backend.stop()

    app = FastAPI(
        lifespan=lifespan, default_response_class=BrowserJSON,
        docs_url=None, redoc_url=None, openapi_url=None,
    )
    app.add_middleware(LocalBoundary, origin=origin)

    @app.exception_handler(AppError)
    async def app_error(request: Request, error: AppError):
        request_id = request.state.request_id
        if error.code in (ErrorCode.UNAUTHORIZED, ErrorCode.FORBIDDEN):
            logger.warning("Local request denied", extra={"request_id": request_id, "error_code": error.code.value})
        payload = {"error": error.code.value, "request_id": request_id}
        if error.operation_id is not None:
            payload["operation_id"] = error.operation_id
        return BrowserJSON(payload, status_code=STATUS[error.code])

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, _: RequestValidationError):
        return BrowserJSON({"error": "validation", "request_id": request.state.request_id}, status_code=422)

    app.include_router(router(backend))
    root = Path(__file__).parent
    templates = Jinja2Templates(directory=root / "templates")
    app.mount("/static", StaticFiles(directory=root / "static"), name="static")

    @app.get("/")
    def screens(request: Request):
        # Public shell only. All private content comes from the authenticated API.
        return templates.TemplateResponse(request, "index.html")

    return app


class DisabledModel:
    async def generate(self, instruction: str, data: str) -> bytes:
        raise AppError(ErrorCode.UNAVAILABLE)


def _read_fixture(filename: str | None) -> bytes | None:
    if filename is None:
        return None
    with Path(filename).open("rb") as file:
        data = file.read(1_048_577)
    if len(data) > 1_048_576:
        raise ValueError("Fixture exceeds the size limit")
    return data


def _smtp(config: dict, *, credential=macos_credential) -> SmtpTransport | None:
    enabled = config.get("enabled", False)
    if type(enabled) is not bool:
        raise ValueError("Expected an explicit boolean SMTP setting")
    if not enabled:
        return None
    username = config.get("username")
    if username is not None and (not isinstance(username, str) or not username or not username.isascii()):
        raise ValueError("Invalid SMTP username")

    def login() -> tuple[str, str]:
        assert username is not None
        password = credential(CredentialPurpose.SMTP_PASSWORD).decode("ascii")
        return username, password

    return SmtpTransport(
        config["host"], config["sender"], login if username is not None else None,
        port=config.get("port", 465),
    )


def main() -> int:
    from argparse import ArgumentParser
    from tomllib import load

    import uvicorn

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--initialize", action="store_true", help="Initialize new private stores")
    options = parser.parse_args()
    try:
        with options.config.open("rb") as file:
            config = load(file)
        server = config["server"]
        paths = config["local"]
        host, port = server.get("host", "127.0.0.1"), server.get("port", 8443)
        if host != "127.0.0.1" or type(port) is not int or not 1 <= port <= 65535 or server.get("workers", 1) != 1:
            raise ValueError("Expected one worker on IPv4 loopback")
        certificate, private_key = Path(server["certificate"]), Path(server["private_key"])
        tls = local_tls_context(host, certificate, private_key)
        checkout = Path.cwd()
        if private_key.resolve().is_relative_to(checkout.resolve()):
            raise ValueError("TLS key must stay outside the checkout")
        primary, recovery, checkpoint = (
            PrivateVolume.open(Path(paths[key]), checkout, attest_macos_volume)
            for key in ("primary_volume", "recovery_volume", "checkpoint_volume")
        )
        if len({primary.identity, recovery.identity, checkpoint.identity}) != 3:
            raise ValueError("Storage paths must use independent encrypted volumes")
        audit_uid = paths["audit_uid"]
        if type(audit_uid) is not int or audit_uid < 0:
            raise ValueError("Invalid audit collector UID")
        collector = UnixAuditSink(Path(paths["audit_socket"]), audit_uid)
        model = config.get("model", {}).get("gemini_model")
        provider = Gemini(model, lambda: macos_credential(CredentialPurpose.MODEL_KEY)) if model else DisabledModel()
        enabled = frozenset(config.get("discovery", {}).get("live_sources", ()))
        if not enabled <= SEARCH_URLS.keys():
            raise ValueError("Unknown live source")
        transport = _smtp(config.get("smtp", {}))
        fixture = _read_fixture(config.get("discovery", {}).get("fixture_path"))
        if options.initialize and (primary.root / "app.sqlite3").exists():
            raise ValueError("Primary database already exists")

        ledger = DeletionLedger(recovery, checkpoint, initialize=options.initialize)
        store = Store(primary, collector, ledger, initialize=options.initialize)
        if not options.initialize:
            backups = BackupManager(ledger, macos_credential(CredentialPurpose.BACKUP_INTEGRITY_KEY))
            backups.upgrade_delivery_schema(store)
            backups.upgrade_discovery_schema(store)
            backups.upgrade_bullet_schema(store)
        backend = Backend(
            store, ModelGateway(provider), DeliveryService(store, transport),
            Principal(PrincipalId("local-student")),
            sources=SourceClient(macos_credential) if enabled else None, enabled=enabled,
            fixture=fixture, model_mode="live" if model else "disabled",
        )
        origin = f"https://{host}:{port}"
        app = create_app(backend, origin=origin)
        run = uvicorn.Config(
            app, host=host, port=port, workers=1, proxy_headers=False, access_log=False,
            ssl_certfile=str(certificate), ssl_keyfile=str(private_key),
        )
        run.load()
        run.ssl = tls
    except (AppError, OSError, ValueError, KeyError, TypeError, AttributeError):
        logger.error("Local startup failed. Check the TLS, storage, audit and provider configuration.")
        return 1
    print(f"U01 backend at {origin}. One-time bootstrap token: {backend.sessions.issue_bootstrap()}", flush=True)
    uvicorn.Server(run).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
