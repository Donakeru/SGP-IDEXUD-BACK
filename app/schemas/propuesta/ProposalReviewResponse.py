"""Schemas para la vista de revisión de propuestas."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ProposalReviewDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str
    size: str
    id_documento: int
    uuid_archivo: UUID = Field(alias="uuidArchivo")
    nombre_original: str
    tipo_mime: str
    tamano_bytes: int
    numero_version: int
    es_vigente: bool
    tipo_documento: str


class ProposalReviewHistory(BaseModel):
    text: str
    subject: str | None
    author: str
    date: str


class ProposalReviewItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    uuid_expediente: UUID = Field(alias="uuidExpediente")
    title: str
    entity: str | None
    applicant_type: str | None = Field(alias="applicantType")
    contact_name: str | None = Field(alias="contactName")
    contact_email: str | None = Field(alias="contactEmail")
    nit: str | None = None
    # Cargo del contacto (tsgp_propuesta_solicitante.cargo_contacto).
    role: str | None = None
    phone: str | None = None
    proposal_type: str | None = Field(alias="proposalType")
    description: str | None
    justification: str | None = None
    start_date: str | None = Field(default=None, alias="startDate")
    submitted_at: str = Field(alias="submittedAt")
    status: str
    data_complete: bool = Field(alias="dataComplete")
    has_faculty_approval: bool = Field(alias="hasFacultyApproval")
    documents: list[ProposalReviewDocument]
    history: list[ProposalReviewHistory]
