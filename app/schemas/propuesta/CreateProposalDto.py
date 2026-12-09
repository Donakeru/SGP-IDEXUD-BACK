"""Schema de entrada para el registro de propuestas."""

from datetime import date
from typing import Self

from fastapi import File, Form, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.core.limits import (
    MAX_CLASSIFICATION_LENGTH,
    MAX_CONTACT_NAME_LENGTH,
    MAX_CONTACT_ROLE_LENGTH,
    MAX_DESCRIPTION_LENGTH,
    MAX_EMAIL_LENGTH,
    MAX_JUSTIFICATION_LENGTH,
    MAX_NIT_LENGTH,
    MAX_ORGANIZATION_NAME_LENGTH,
    MAX_PHONE_LENGTH,
    MAX_TITLE_LENGTH,
)


class CreateProposalDto(BaseModel):

    model_config = ConfigDict(
        populate_by_name=True,
        arbitrary_types_allowed=True,
        extra="forbid",
    )

    applicant_type: str = Field(alias="applicantType", max_length=MAX_CLASSIFICATION_LENGTH)
    organization_name: str = Field(
        alias="organizationName", max_length=MAX_ORGANIZATION_NAME_LENGTH
    )
    # NIT, cargo, teléfono y justificación son opcionales.
    nit: str | None = Field(default=None, max_length=MAX_NIT_LENGTH)
    contact_name: str = Field(alias="contactName", max_length=MAX_CONTACT_NAME_LENGTH)
    contact_role: str = Field(default="", alias="role", max_length=MAX_CONTACT_ROLE_LENGTH)
    email: str = Field(max_length=MAX_EMAIL_LENGTH)
    phone: str = Field(default="", max_length=MAX_PHONE_LENGTH)
    title: str = Field(max_length=MAX_TITLE_LENGTH)
    proposal_type: str = Field(alias="proposalType", max_length=MAX_CLASSIFICATION_LENGTH)
    description: str = Field(max_length=MAX_DESCRIPTION_LENGTH)
    justification: str = Field(default="", max_length=MAX_JUSTIFICATION_LENGTH)
    start_date: date = Field(alias="startDate")
    privacy_accepted: bool = Field(alias="privacyAccepted")
    proposal_files: list[UploadFile] = Field(
        default_factory=list,
        alias="proposalFiles",
    )
    faculty_files: list[UploadFile] = Field(
        default_factory=list,
        alias="facultyFiles",
    )

    @classmethod
    def as_form(
        cls,
        applicant_type: str = Form(
            ..., alias="applicantType", max_length=MAX_CLASSIFICATION_LENGTH
        ),
        organization_name: str = Form(
            ..., alias="organizationName", max_length=MAX_ORGANIZATION_NAME_LENGTH
        ),
        nit: str | None = Form(default=None, max_length=MAX_NIT_LENGTH),
        contact_name: str = Form(
            ..., alias="contactName", max_length=MAX_CONTACT_NAME_LENGTH
        ),
        contact_role: str = Form(
            default="", alias="role", max_length=MAX_CONTACT_ROLE_LENGTH
        ),
        email: str = Form(..., max_length=MAX_EMAIL_LENGTH),
        phone: str = Form(default="", max_length=MAX_PHONE_LENGTH),
        title: str = Form(..., max_length=MAX_TITLE_LENGTH),
        proposal_type: str = Form(
            ..., alias="proposalType", max_length=MAX_CLASSIFICATION_LENGTH
        ),
        description: str = Form(..., max_length=MAX_DESCRIPTION_LENGTH),
        justification: str = Form(default="", max_length=MAX_JUSTIFICATION_LENGTH),
        start_date: date = Form(..., alias="startDate"),
        privacy_accepted: bool = Form(..., alias="privacyAccepted"),
        proposal_files: list[UploadFile] | None = File(
            default=None,
            alias="proposalFiles",
        ),
        faculty_files: list[UploadFile] | None = File(
            default=None,
            alias="facultyFiles",
        ),
    ) -> Self:
        return cls(
            applicantType=applicant_type,
            organizationName=organization_name,
            nit=nit,
            contactName=contact_name,
            role=contact_role,
            email=email,
            phone=phone,
            title=title,
            proposalType=proposal_type,
            description=description,
            justification=justification,
            startDate=start_date,
            privacyAccepted=privacy_accepted,
            proposalFiles=proposal_files or [],
            facultyFiles=faculty_files or [],
        )
