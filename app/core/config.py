from dataclasses import dataclass, field
from os import environ, getenv
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)

# Entornos donde se publica la documentación de la API (/docs, /redoc, /openapi.json),
# se permite el eco de SQL y se aceptan los valores por defecto de desarrollo
# (orígenes CORS de localhost, Keycloak por http). En cualquier otro valor, incluido
# "production", todo eso queda desactivado o es obligatorio configurarlo.
LOCAL_ENVIRONMENTS = ("development", "local")
DEFAULT_ENVIRONMENT = "production"

DEFAULT_APP_SUBPATH = "/api"
DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://localhost:3000"

# Valores válidos de sslmode en PostgreSQL.
VALID_DB_SSLMODES = ("disable", "allow", "prefer", "require", "verify-ca", "verify-full")

DEFAULT_MAX_FILES_PER_REQUEST = 10
DEFAULT_MAX_TOTAL_UPLOAD_MB = 50
DEFAULT_AUDIT_RETENTION_DAYS = 365
DEFAULT_JWKS_TIMEOUT_SECONDS = 3.0


def _normalize_subpath(raw: str | None) -> str:
    """Devuelve "" o "/xxx". Sin definir usa "/api"; definido y vacío, la raíz."""
    if raw is None:
        return DEFAULT_APP_SUBPATH
    cleaned = raw.strip().strip("/")
    return f"/{cleaned}" if cleaned else ""


def _split_csv(raw: str | None) -> list[str]:
    return [item.strip() for item in (raw or "").split(",") if item.strip()]


def _is_local(environment: str | None) -> bool:
    return (environment or DEFAULT_ENVIRONMENT).strip().lower() in LOCAL_ENVIRONMENTS


def _read_cors_origins() -> list[str]:
    """CORS_ORIGINS definida se respeta tal cual. Sin definir, los orígenes de
    localhost solo aplican en development o local; en otros entornos es obligatoria."""
    raw = getenv("CORS_ORIGINS")
    if raw is not None:
        return _split_csv(raw)
    return _split_csv(DEFAULT_CORS_ORIGINS) if _is_local(getenv("ENVIRONMENT")) else []


def _is_true(raw: str | None) -> bool:
    return (raw or "").strip().lower() in ("1", "true", "yes", "si", "sí")


def _read_number(name: str, default: int | float, cast, minimum: int | float = 1):
    """Lee un número positivo del entorno; si es inválido el arranque falla."""
    raw = (getenv(name) or "").strip()
    if not raw:
        return default
    try:
        value = cast(raw)
    except ValueError:
        raise RuntimeError(f"{name} debe ser un número (valor recibido: '{raw}').") from None
    if value < minimum:
        raise RuntimeError(f"{name} debe ser mayor o igual que {minimum}.")
    return value


@dataclass(frozen=True)
class Settings:
    """Configuración cargada desde las variables en .env"""

    environment: str = getenv("ENVIRONMENT") or DEFAULT_ENVIRONMENT
    db_user: str = getenv("DB_USER", "")
    db_password: str = field(default=getenv("DB_PASSWORD", ""), repr=False)
    db_host: str = getenv("DB_HOST") or "localhost"
    db_port: int = int(getenv("DB_PORT") or "5432")
    db_name: str = getenv("DB_NAME", "")
    # Opcional. Sin valor no se agrega sslmode a la conexión (se usa el de libpq).
    db_sslmode: str = field(
        default_factory=lambda: (getenv("DB_SSLMODE") or "").strip().lower()
    )
    storage_root: Path = field(
        default_factory=lambda: PROJECT_ROOT / (getenv("STORAGE_ROOT") or "storages")
    )
    audit_logs_root: Path = field(
        default_factory=lambda: PROJECT_ROOT / (getenv("AUDIT_LOGS_ROOT") or "logs")
    )
    audit_retention_days: int = field(
        default_factory=lambda: _read_number(
            "AUDIT_RETENTION_DAYS", DEFAULT_AUDIT_RETENTION_DAYS, int
        )
    )
    max_upload_size_mb: int = int(getenv("MAX_UPLOAD_SIZE_MB") or "10")
    max_files_per_request: int = field(
        default_factory=lambda: _read_number(
            "MAX_FILES_PER_REQUEST", DEFAULT_MAX_FILES_PER_REQUEST, int
        )
    )
    max_total_upload_mb: int = field(
        default_factory=lambda: _read_number(
            "MAX_TOTAL_UPLOAD_MB", DEFAULT_MAX_TOTAL_UPLOAD_MB, int
        )
    )
    app_subpath: str = field(
        default_factory=lambda: _normalize_subpath(getenv("APP_SUBPATH"))
    )
    cors_origins: list[str] = field(default_factory=_read_cors_origins)
    keycloak_url: str = field(
        default_factory=lambda: (getenv("KEYCLOAK_URL") or "").strip().rstrip("/")
    )
    keycloak_realm: str = field(
        default_factory=lambda: (getenv("KEYCLOAK_REALM") or "").strip()
    )
    keycloak_audiences: list[str] = field(
        default_factory=lambda: _split_csv(getenv("KEYCLOAK_AUDIENCE"))
    )
    keycloak_jwks_timeout_seconds: float = field(
        default_factory=lambda: _read_number(
            "KEYCLOAK_JWKS_TIMEOUT_SECONDS", DEFAULT_JWKS_TIMEOUT_SECONDS, float, 0.1
        )
    )
    sql_echo_requested: bool = field(
        default_factory=lambda: _is_true(getenv("SQL_ECHO"))
    )
    # AUTH_MODE ya no existe; si el entorno aún lo define, main.py avisa una vez.
    legacy_auth_mode_defined: bool = field(
        default_factory=lambda: "AUTH_MODE" in environ
    )

    def __post_init__(self) -> None:
        required_values = {
            "KEYCLOAK_URL": self.keycloak_url,
            "KEYCLOAK_REALM": self.keycloak_realm,
            "KEYCLOAK_AUDIENCE": self.keycloak_audiences,
        }
        missing = [name for name, value in required_values.items() if not value]
        if missing:
            raise RuntimeError(
                f"Faltan variables de Keycloak: {', '.join(missing)}. "
                "Completa estas variables en .env o en el entorno."
            )

        if not self.is_local_environment and not self.keycloak_url.lower().startswith(
            "https://"
        ):
            raise RuntimeError(
                "KEYCLOAK_URL debe empezar por https:// cuando ENVIRONMENT no es "
                f"development ni local (ENVIRONMENT='{self.environment}'). "
                "Con http el JWKS y los tokens viajarían sin cifrar."
            )

        if "*" in self.cors_origins:
            raise RuntimeError(
                "CORS_ORIGINS no admite '*' porque la API responde con credenciales "
                "(allow_credentials=True). Indica los orígenes exactos, separados por coma."
            )
        if not self.is_local_environment and not self.cors_origins:
            raise RuntimeError(
                "CORS_ORIGINS es obligatoria cuando ENVIRONMENT no es development ni "
                f"local (ENVIRONMENT='{self.environment}'). Indica los orígenes "
                "permitidos, separados por coma."
            )

        if self.db_sslmode and self.db_sslmode not in VALID_DB_SSLMODES:
            raise RuntimeError(
                f"DB_SSLMODE='{self.db_sslmode}' no es válido. "
                f"Valores permitidos: {', '.join(VALID_DB_SSLMODES)}."
            )

    @property
    def is_local_environment(self) -> bool:
        return _is_local(self.environment)

    @property
    def docs_enabled(self) -> bool:
        """La documentación de la API solo se publica en development o local."""
        return self.is_local_environment

    @property
    def sql_echo(self) -> bool:
        """El eco de SQL (incluye parámetros) exige entorno local y SQL_ECHO=true."""
        return self.sql_echo_requested and self.is_local_environment

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_total_upload_bytes(self) -> int:
        return self.max_total_upload_mb * 1024 * 1024

    @property
    def keycloak_issuer(self) -> str:
        return f"{self.keycloak_url}/realms/{self.keycloak_realm}"

    @property
    def keycloak_jwks_url(self) -> str:
        return f"{self.keycloak_issuer}/protocol/openid-connect/certs"

    def get_database_url(self) -> URL:

        required_values = {
            "DB_USER": self.db_user,
            "DB_PASSWORD": self.db_password,
            "DB_NAME": self.db_name,
        }

        # verificar si hacen falta datos para la conexión
        missing_values = [name for name, value in required_values.items() if not value]
        if missing_values:
            missing = ", ".join(missing_values)
            raise RuntimeError(
                f"Faltan variables de conexión a PostgreSQL: {missing}. "
                "Completa las variables DB_* en .env o en el entorno."
            )

        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"sslmode": self.db_sslmode} if self.db_sslmode else {},
        )


settings = Settings()
