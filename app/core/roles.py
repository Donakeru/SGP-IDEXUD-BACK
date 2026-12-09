"""Códigos de rol usados para autorizar endpoints.

Los roles viven en la base de datos (tsgp_rol.codigo), no en el token.
"""

try:
    from enum import StrEnum
except ImportError:  # pragma: no cover - compatibilidad con Python < 3.11
    from enum import Enum

    class StrEnum(str, Enum):
        """Implementación compatible de StrEnum para Python anteriores."""


class RolCodigo(StrEnum):
    ADMINISTRADOR = "administrador"
    DIRECCION = "direccion"
    ASISTENTE_DIRECCION = "asistente_direccion"
    EQUIPO_MULTIDISCIPLINAR = "equipo_multidisciplinar"
    JURIDICA= "juridica"
    LICITACIONES = "licitaciones"


# Los seis roles que operan el sistema: administrador, direccion,
# asistente_direccion, equipo_multidisciplinar, juridica y licitaciones.
# Todos pasan los endpoints de "cualquier rol operativo". Pendiente de confirmar con el
# negocio si juridica y licitaciones deben ver todas las propuestas (SEC-04).
ROLES_OPERATIVOS: tuple[RolCodigo, ...] = tuple(RolCodigo)
