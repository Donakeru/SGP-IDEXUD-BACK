"""Endpoints del dashboard."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.roles import ROLES_OPERATIVOS
from app.dependencies import get_db, require_any_role
from app.schemas.dashboard import DashboardSummaryResponse
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    dependencies=[Depends(require_any_role(*ROLES_OPERATIVOS))],
)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryResponse:
    """Cifras globales: propuestas activas, en revisión, aprobadas del año y comentarios de la última semana."""
    return DashboardService(db).get_summary()
