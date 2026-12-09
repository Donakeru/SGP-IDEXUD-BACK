"""Middleware de auditoría: registra las peticiones relevantes en archivos diarios.

Qué se registra, una línea por petición:

- Todo POST, PUT, PATCH y DELETE.
- La descarga de documentos (GET /proposal/documents/{uuid}).
- Cualquier respuesta 401 o 403, sea cual sea el método.

Qué contiene cada línea: fecha UTC, id de petición (el mismo que se devuelve en la
cabecera X-Request-ID), id de usuario y sub de Keycloak, IP del cliente, método, ruta,
estado, bytes del cuerpo, nombres y tamaños de los campos enviados y, en el cambio de
estado, el estadoDestino. NO se guarda el cuerpo ni el texto de comentarios o motivos,
ni nombres de archivo, ni el correo del usuario.

La IP sale de ``scope["client"]``; la aplicación no lee X-Forwarded-For. Detrás de un
proxy inverso, uvicorn la reemplaza solo si se inicia con --proxy-headers y
--forwarded-allow-ips con las IP del proxy de confianza.

La escritura se hace en un hilo aparte para no bloquear el bucle de eventos. Los
archivos se rotan por día (UTC) y se borran pasados AUDIT_RETENTION_DAYS días.
"""

from __future__ import annotations

import atexit
import json
import logging
import os
import queue
import re
import threading
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from starlette.datastructures import MutableHeaders

from app.core.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"

# Se observa solo el comienzo del cuerpo: basta para nombres y tamaños de campos y evita
# conservar archivos completos en memoria.
MAX_CAPTURED_BODY_BYTES = 256 * 1024
MAX_LOGGED_FIELDS = 30
MAX_FIELD_NAME_LENGTH = 40
MAX_LOGGED_VALUE_LENGTH = 100

BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
AUDITED_STATUSES = frozenset({401, 403})
DOWNLOAD_PATH = re.compile(r"/proposal/documents/[0-9a-fA-F-]{36}/?$")
STATUS_PATH = re.compile(r"/proposal/[0-9a-fA-F-]{36}/status/?$")
LOG_FILE_PATTERN = re.compile(r"^audit_(\d{4}-\d{2}-\d{2})\.log$")
BOUNDARY_PATTERN = re.compile(r"boundary=(?:\"([^\"]+)\"|([^;\s]+))", re.IGNORECASE)
PART_NAME_PATTERN = re.compile(rb"\bname=\"([^\"]*)\"")
UNSAFE_CHARACTERS = re.compile(r"[\s\x00-\x1f\x7f]+")


def _clean(value: Any, max_length: int = MAX_LOGGED_VALUE_LENGTH) -> str:
    """Una sola palabra, sin espacios ni saltos de línea, acotada."""
    return UNSAFE_CHARACTERS.sub("_", str(value))[:max_length]


class _AuditWriter:
    """Escribe líneas de auditoría desde un hilo, con rotación diaria y retención."""

    def __init__(self, directory: Path, retention_days: int) -> None:
        self.directory = directory
        self.retention_days = retention_days
        self._queue: queue.SimpleQueue[str | None] = queue.SimpleQueue()
        self._last_prune: date | None = None

        directory.mkdir(parents=True, exist_ok=True)
        self._restrict(directory, 0o700)

        self._thread = threading.Thread(target=self._run, name="audit-writer", daemon=True)
        self._thread.start()
        atexit.register(self.close)

    def write(self, line: str) -> None:
        self._queue.put(line)

    def close(self) -> None:
        """Vacía la cola y detiene el hilo (se llama al terminar el proceso)."""
        if self._thread.is_alive():
            self._queue.put(None)
            self._thread.join(timeout=2)

    def _run(self) -> None:
        while True:
            line = self._queue.get()
            if line is None:
                return
            try:
                self._append(line)
            except Exception:
                logger.exception("No se pudo escribir el registro de auditoría HTTP.")

    def _append(self, line: str) -> None:
        today = datetime.now(timezone.utc).date()
        path = self.directory / f"audit_{today:%Y-%m-%d}.log"
        is_new = not path.exists()
        with path.open("a", encoding="utf-8") as audit_file:
            audit_file.write(line + "\n")
        if is_new:
            self._restrict(path, 0o600)
        if self._last_prune != today:
            self._last_prune = today
            self._prune(today)

    def _prune(self, today: date) -> None:
        limit = today - timedelta(days=self.retention_days)
        for path in self.directory.glob("audit_*.log"):
            match = LOG_FILE_PATTERN.match(path.name)
            if not match:
                continue
            try:
                if date.fromisoformat(match.group(1)) < limit:
                    path.unlink()
            except (ValueError, OSError):
                logger.warning("No se pudo depurar el archivo de auditoría %s.", path.name)

    @staticmethod
    def _restrict(path: Path, mode: int) -> None:
        """Permisos lo más restrictivos posible (en Windows el efecto es limitado)."""
        try:
            os.chmod(path, mode)
        except OSError:
            pass


class AuditMiddleware:
    """Registra las peticiones relevantes cuando terminan de procesarse.

    El cuerpo se observa mientras la aplicación lo consume, sin leerlo por adelantado,
    así que no se interrumpe el procesamiento de JSON ni de multipart.
    """

    def __init__(
        self,
        app: Any,
        logs_directory: Path | None = None,
        retention_days: int = 365,
    ) -> None:
        self.app = app
        self.writer = _AuditWriter(
            logs_directory or PROJECT_ROOT / "logs",
            retention_days,
        )

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid.uuid4())
        method = str(scope.get("method", "UNKNOWN")).upper()
        state = scope.setdefault("state", {})
        state["request_id"] = request_id

        captured_body = bytearray()
        total_body_bytes = 0
        body_truncated = False
        response_status = 500

        async def audit_receive() -> dict[str, Any]:
            nonlocal total_body_bytes, body_truncated
            message = await receive()
            if message.get("type") == "http.request":
                body = message.get("body", b"")
                total_body_bytes += len(body)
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
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(
                scope,
                audit_receive if method in BODY_METHODS else receive,
                audit_send,
            )
        except Exception:
            # La excepción sigue hacia el manejador de errores de ASGI, pero la
            # petición queda auditada como error 500.
            raise
        finally:
            try:
                path = str(scope.get("path", "/"))
                if self._should_audit(method, path, response_status):
                    self.writer.write(
                        self._build_entry(
                            request_id=request_id,
                            method=method,
                            path=path,
                            status=response_status,
                            scope=scope,
                            body=bytes(captured_body),
                            body_truncated=body_truncated,
                            total_body_bytes=total_body_bytes,
                        )
                    )
            except Exception:
                # La auditoría no debe convertir una respuesta válida en un error.
                logger.exception("No se pudo preparar el registro de auditoría HTTP.")

    @staticmethod
    def _should_audit(method: str, path: str, status: int) -> bool:
        return (
            method in BODY_METHODS
            or bool(DOWNLOAD_PATH.search(path))
            or status in AUDITED_STATUSES
        )

    def _build_entry(
        self,
        *,
        request_id: str,
        method: str,
        path: str,
        status: int,
        scope: dict[str, Any],
        body: bytes,
        body_truncated: bool,
        total_body_bytes: int,
    ) -> str:
        state = scope.get("state") or {}
        client = scope.get("client")
        ip = client[0] if isinstance(client, (tuple, list)) and client else "-"
        content_type = self._content_type(scope)

        timestamp = datetime.now(timezone.utc)
        parts = [
            f"ts={timestamp:%Y-%m-%dT%H:%M:%S}.{timestamp.microsecond // 1000:03d}Z",
            f"request_id={request_id}",
            f"user_id={_clean(state.get('audit_user_id', '-'))}",
            f"sub={_clean(state.get('audit_user_sub', '-'))}",
            f"ip={_clean(ip)}",
            f"method={_clean(method)}",
            f"path={_clean(path, 300)}",
            f"status={status}",
        ]

        if method in BODY_METHODS:
            parts.append(f"body_bytes={total_body_bytes}")
            parts.append(
                "fields="
                + self._describe_fields(content_type, body, body_truncated)
            )
            destination = self._state_destination(method, path, content_type, body)
            if destination:
                parts.append(f"estadoDestino={destination}")

        return " ".join(parts)

    @staticmethod
    def _content_type(scope: dict[str, Any]) -> str:
        headers = dict(scope.get("headers", []))
        return headers.get(b"content-type", b"").decode("latin-1")

    @classmethod
    def _describe_fields(cls, content_type: str, body: bytes, truncated: bool) -> str:
        """Nombres de campo y tamaños (en bytes); nunca los valores."""
        if not body:
            return "-"

        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type == "multipart/form-data":
            fields = cls._multipart_fields(content_type, body, truncated)
        elif media_type == "application/json" or media_type.endswith("+json"):
            fields = cls._json_fields(body)
        else:
            return f"({_clean(media_type or 'desconocido', 60)}:{len(body)})"

        if not fields:
            return "?"
        text = ",".join(f"{_clean(name, MAX_FIELD_NAME_LENGTH)}:{size}" for name, size in fields[:MAX_LOGGED_FIELDS])
        return text + ("+" if truncated else "")

    @staticmethod
    def _json_fields(body: bytes) -> list[tuple[str, str]]:
        try:
            parsed = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return []
        if not isinstance(parsed, dict):
            return []
        fields: list[tuple[str, str]] = []
        for name, value in parsed.items():
            serialized = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            fields.append((str(name), str(len(serialized.encode("utf-8")))))
        return fields

    @staticmethod
    def _multipart_fields(
        content_type: str, body: bytes, truncated: bool
    ) -> list[tuple[str, str]]:
        match = BOUNDARY_PATTERN.search(content_type)
        if not match:
            return []
        boundary = (match.group(1) or match.group(2)).encode("latin-1", errors="replace")
        segments = body.split(b"--" + boundary)
        fields: list[tuple[str, str]] = []
        # El primer segmento es el preámbulo y el último, el cierre ("--").
        for index, segment in enumerate(segments[1:], start=1):
            header_block, separator, content = segment.partition(b"\r\n\r\n")
            if not separator:
                continue
            name_match = PART_NAME_PATTERN.search(header_block)
            if not name_match:
                continue
            size = len(content.removesuffix(b"\r\n"))
            is_last_captured = index == len(segments) - 1
            marker = ">" if truncated and is_last_captured else ""
            fields.append(
                (name_match.group(1).decode("utf-8", errors="replace"), f"{marker}{size}")
            )
        return fields

    @classmethod
    def _state_destination(
        cls, method: str, path: str, content_type: str, body: bytes
    ) -> str:
        if method != "PATCH" or not STATUS_PATH.search(path) or not body:
            return ""
        media_type = content_type.split(";", 1)[0].strip().lower()
        if not (media_type == "application/json" or media_type.endswith("+json")):
            return ""
        try:
            parsed = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return ""
        value = parsed.get("estadoDestino") if isinstance(parsed, dict) else None
        return _clean(value) if isinstance(value, str) else ""
