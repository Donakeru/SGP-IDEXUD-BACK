"""Schema de respuesta del resumen del dashboard."""

from pydantic import BaseModel, ConfigDict, Field


class DashboardSummaryResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    active_proposals: int = Field(alias="activeProposals")
    in_review: int = Field(alias="inReview")
    approved_this_year: int = Field(alias="approvedThisYear")
    year: int
    recent_comments: int = Field(alias="recentComments")
    recent_comments_days: int = Field(alias="recentCommentsDays")
