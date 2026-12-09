"""Cifras globales del dashboard."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.constants import EstadoPropuestaNombre
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import DashboardSummaryResponse

RECENT_COMMENTS_DAYS = 7

# Estados en los que la propuesta sigue su curso (no son finales).
CLOSED_STATES = (
    EstadoPropuestaNombre.RECHAZADO.value,
    EstadoPropuestaNombre.APROBADO.value,
)
# Estados que esperan una revisión.
IN_REVIEW_STATES = (
    EstadoPropuestaNombre.REGISTRADO.value,
    EstadoPropuestaNombre.EN_REVISION_DIRECCION.value,
)


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.repository = DashboardRepository(db)

    def get_summary(self) -> DashboardSummaryResponse:
        now = datetime.now(timezone.utc)
        year_start = datetime(now.year, 1, 1, tzinfo=timezone.utc)
        comments_since = now - timedelta(days=RECENT_COMMENTS_DAYS)

        return DashboardSummaryResponse(
            activeProposals=self.repository.count_by_state_names(exclude=CLOSED_STATES),
            inReview=self.repository.count_by_state_names(include=IN_REVIEW_STATES),
            approvedThisYear=self.repository.count_reached_state_since(
                EstadoPropuestaNombre.APROBADO.value, year_start
            ),
            year=now.year,
            recentComments=self.repository.count_comments_since(comments_since),
            recentCommentsDays=RECENT_COMMENTS_DAYS,
        )
