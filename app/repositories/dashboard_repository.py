"""Consultas de solo lectura para las cifras del dashboard."""

from datetime import datetime
from typing import Collection

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Comentario, HistorialEstado, Propuesta, PropuestaEstado


class DashboardRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def count_by_state_names(
        self,
        include: Collection[str] | None = None,
        exclude: Collection[str] | None = None,
    ) -> int:
        """Cuenta propuestas según el nombre de su estado actual."""
        statement = select(func.count(Propuesta.id_propuesta)).join(
            PropuestaEstado,
            Propuesta.id_propuesta_estado == PropuestaEstado.id_propuesta_estado,
        )
        if include is not None:
            statement = statement.where(PropuestaEstado.nombre.in_(include))
        if exclude is not None:
            statement = statement.where(PropuestaEstado.nombre.not_in(exclude))
        return self.db.scalar(statement) or 0

    def count_reached_state_since(self, state_name: str, since: datetime) -> int:
        """Cuenta propuestas distintas que pasaron al estado indicado desde ``since``."""
        statement = (
            select(func.count(func.distinct(HistorialEstado.id_propuesta)))
            .join(
                PropuestaEstado,
                HistorialEstado.id_estado_nuevo == PropuestaEstado.id_propuesta_estado,
            )
            .where(
                PropuestaEstado.nombre == state_name,
                HistorialEstado.created_at >= since,
            )
        )
        return self.db.scalar(statement) or 0

    def count_comments_since(self, since: datetime) -> int:
        statement = select(func.count(Comentario.id_comentario)).where(
            Comentario.created_at >= since
        )
        return self.db.scalar(statement) or 0
