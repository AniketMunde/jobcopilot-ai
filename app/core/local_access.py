"""Local single-user boundary, not authentication or tenant isolation."""
from ipaddress import ip_address
from urllib.parse import urlsplit
import logging

from starlette.responses import JSONResponse

from app.services.uploads import MAX_CV_BYTES


class LocalOnlyMiddleware:
    def __init__(self, app):
        self.app = app

    async def run_safely(self, scope, receive, send):
        started = False
        async def guarded_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)
        try:
            return await self.app(scope, receive, guarded_send)
        except Exception as exc:
            # Do not let server traceback logging include parser text or CV-bearing exceptions.
            logging.getLogger(__name__).error("processing_failed error_type=%s", type(exc).__name__)
            if not started:
                return await JSONResponse({"detail": "Processing failed."}, status_code=500)(scope, receive, send)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        try:
            peer_local = ip_address((scope.get("client") or ("", 0))[0]).is_loopback
        except ValueError:
            peer_local = False
        headers = dict(scope["headers"])
        try:
            raw_host = headers.get(b"host", b"").decode("ascii")
            host_url = urlsplit("http://" + raw_host)
            host_valid = (host_url.hostname in {"localhost", "127.0.0.1", "::1"}
                          and not host_url.username and not host_url.password
                          and not host_url.path and not host_url.query and not host_url.fragment)
            _ = host_url.port
            origin = headers.get(b"origin")
            parsed_origin = urlsplit(origin.decode("ascii")) if origin else None
            origin_valid = not origin or (parsed_origin.netloc == raw_host and parsed_origin.scheme == scope["scheme"])
            if sum(k == b"host" for k, v in scope["headers"]) != 1:
                host_valid = False
        except (ValueError, UnicodeError):
            host_valid = origin_valid = False
        if not peer_local or not host_valid or not origin_valid:
            return await JSONResponse({"detail": "Local single-user access only."}, status_code=403)(scope, receive, send)
        # Bound actual streamed bytes before multipart parsing, including requests without Content-Length.
        if scope["method"] in {"POST", "PUT", "PATCH"}:
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                body.extend(message.get("body", b""))
                if len(body) > MAX_CV_BYTES + 64 * 1024:
                    return await JSONResponse({"detail": "Request too large."}, status_code=413)(scope, receive, send)
                if not message.get("more_body", False):
                    break
            async def replay():
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await self.run_safely(scope, replay, send)
        return await self.run_safely(scope, receive, send)
