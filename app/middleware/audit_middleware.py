"""Middleware para registrar las peticiones HTTP en archivos diarios."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

# Evita conservar en memoria archivos completos o cuerpos multipart grandes. Los
# nombres de archivo normalmente aparecen al comienzo de cada parte multipart.
MAX_CAPTURED_BODY_BYTES = 256 * 1024
FILENAME_PATTERN = re.compile(rb"filename(?:\*0)?=(?:\"([^\"]*)\"|([^;\r\n]*))")


class AuditMiddleware:
    """Registra cada petición HTTP cuando termina de procesarse.

    El cuerpo se observa mientras la aplicación lo consume, sin leerlo por
    adelantado. Así no se interrumpe el procesamiento de JSON ni de multipart.
    Los archivos se representan por su nombre, nunca por su contenido binario.
    """

    def __init__(
        self,
        app: Any,
        logs_directory: Path | None = None,
    ) -> None:
        self.app = app
        self.logs_directory = logs_directory or PROJECT_ROOT / "logs"
        self.logs_directory.mkdir(parents=True, exist_ok=True)

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http" or scope.get("method") in {"GET", "OPTIONS"}:
            await self.app(scope, receive, send)
            return

        scope.setdefault("state", {})
        captured_body = bytearray()
        body_truncated = False
        response_status = 500

        async def audit_receive() -> dict[str, Any]:
            nonlocal body_truncated
            message = await receive()
            if message.get("type") == "http.request":
                body = message.get("body", b"")
                remaining = MAX_CAPTURED_BODY_BYTES - len(captured_body)
                if remaining > 0:
                    captured_body.extend(body[:remaining])
                if len(body) > max(remaining, 0):
                    body_truncated = True
            return message

        async def audit_send(message: dict[str, Any]) -> None:
            nonlocal response_status
            if message.get("type") == "http.response.start":
                response_status = int(message.get("status", 500))
            await send(message)

        try:
            await self.app(scope, audit_receive, audit_send)
        except Exception:
            # La excepción debe continuar hacia el manejador de errores de ASGI,
            # pero la petición también debe quedar auditada como error 500.
            response_status = response_status or 500
            raise
        finally:
            try:
                self._write_entry(
                    timestamp=datetime.now(),
                    user=scope["state"].get("audit_user_email", "ANONYMOUS"),
                    action=str(scope.get("method", "UNKNOWN")),
                    resource=str(scope.get("path", "/")),
                    status=response_status,
                    payload=self._format_payload(
                        content_type=self._content_type(scope),
                        body=bytes(captured_body),
                        truncated=body_truncated,
                    ),
                )
            except Exception:
                # La auditoría no debe convertir una respuesta válida en un error.
                logger.exception("No se pudo escribir el registro de auditoría HTTP.")

    def _write_entry(
        self,
        *,
        timestamp: datetime,
        user: str,
        action: str,
        resource: str,
        status: int,
        payload: str,
    ) -> None:
        filename = f"audit_{timestamp:%Y-%m-%d}.log"
        entry = (
            f"[{timestamp:%Y-%m-%d %H:%M:%S},{timestamp.microsecond // 1000:03d}] "
            f"- USER: {self._single_line(user)} "
            f"- ACTION: {self._single_line(action)} "
            f"- RESOURCE: {self._single_line(resource)} "
            f"- STATUS: {status} "
            f"- PAYLOAD: {self._single_line(payload)}\n"
        )
        path = self.logs_directory / filename
        with path.open("a", encoding="utf-8") as audit_file:
            audit_file.write(entry)

    @staticmethod
    def _content_type(scope: dict[str, Any]) -> str:
        headers = dict(scope.get("headers", []))
        return headers.get(b"content-type", b"").decode("latin-1")

    @classmethod
    def _format_payload(
        cls,
        *,
        content_type: str,
        body: bytes,
        truncated: bool,
    ) -> str:
        if not body:
            return "-"

        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type == "multipart/form-data":
            filenames = cls._multipart_filenames(body)
            if filenames:
                suffix = " [truncated]" if truncated else ""
                return f"File Upload: {', '.join(filenames)}{suffix}"
            return "Multipart form data [truncated]" if truncated else "Multipart form data"

        if media_type == "application/json" or media_type.endswith("+json"):
            try:
                parsed = json.loads(body.decode("utf-8"))
                payload = json.dumps(parsed, ensure_ascii=False, separators=(",", ":"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload = body.decode("utf-8", errors="replace")
        else:
            payload = body.decode("utf-8", errors="replace")

        if truncated:
            payload += " [truncated]"
        return cls._single_line(payload)

    @staticmethod
    def _multipart_filenames(body: bytes) -> list[str]:
        filenames: list[str] = []
        for match in FILENAME_PATTERN.finditer(body):
            raw_name = match.group(1) or match.group(2) or b""
            name = raw_name.decode("utf-8", errors="replace").strip()
            if name:
                filenames.append(AuditMiddleware._single_line(name))
        return filenames

    @staticmethod
    def _single_line(value: Any) -> str:
        return str(value).replace("\r", r"\r").replace("\n", r"\n")
