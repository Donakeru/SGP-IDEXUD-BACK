"""Mensajes de error internos: el detalle va al log, no al cliente."""

import logging

from app.core.config import settings

logger = logging.getLogger(__name__)

INTERNAL_ERROR_DETAIL = "Error interno del servidor"


def internal_error_detail(exc: BaseException) -> str:
    """Registra el detalle del error y devuelve el mensaje para el cliente.

    Fuera de development o local el cliente recibe solo el mensaje fijo. En local se
    agrega el detalle para facilitar el desarrollo.
    """
    logger.error("Error interno (%s): %s", type(exc).__name__, exc)
    if settings.is_local_environment:
        return f"{INTERNAL_ERROR_DETAIL}: {exc}"
    return INTERNAL_ERROR_DETAIL
