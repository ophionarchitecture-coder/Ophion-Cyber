from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


SlugPattern = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
PlatformRole = Literal[
    "learner",
    "content_author",
    "content_approver",
    "lab_operator",
    "assessor",
    "security_admin",
    "auditor",
]
Difficulty = Literal["foundation", "intermediate", "advanced", "expert"]
LabStatus = Literal["draft", "planned", "unavailable", "retired"]
UserStatus = Literal["active", "suspended"]


def _clean_text(value: str) -> str:
    return value.strip()


class CsrfOut(BaseModel):
    csrf_token: str


class InvitationPreview(BaseModel):
    email: str
    platform_role: str
    team_name: str
    expires_at: str


class LoginIn(StrictModel):
    email: Annotated[str, Field(min_length=3, max_length=254)]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class AcceptInvitationIn(StrictModel):
    token: Annotated[str, Field(min_length=16, max_length=256)]
    full_name: Annotated[str, Field(min_length=2, max_length=120)]
    password: Annotated[str, Field(min_length=1, max_length=128)]
    headline: Annotated[str, Field(max_length=140)] | None = None

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        if not re.search(r"[A-Za-z]", cleaned):
            raise ValueError("Full name must contain letters.")
        return cleaned


class ProfileUpdateIn(StrictModel):
    full_name: Annotated[str, Field(min_length=2, max_length=120)] | None = None
    headline: Annotated[str, Field(max_length=140)] | None = None
    bio: Annotated[str, Field(max_length=1200)] | None = None
    location: Annotated[str, Field(max_length=100)] | None = None
    specialization_id: str | None = None
    profile_visibility: Literal["team", "private"] | None = None

    @field_validator("full_name")
    @classmethod
    def _validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = _clean_text(value)
        if len(cleaned) < 2 or not re.search(r"[A-Za-z]", cleaned):
            raise ValueError("Full name must be at least 2 characters and contain letters.")
        return cleaned


class EnrollIn(StrictModel):
    pass


class ChallengeCreateIn(StrictModel):
    title: Annotated[str, Field(min_length=4, max_length=160)]
    slug: Annotated[str, Field(max_length=80)] | None = None
    summary: Annotated[str, Field(min_length=10, max_length=400)]
    description: Annotated[str, Field(min_length=20, max_length=8000)]
    specialization_id: str
    difficulty: Difficulty
    estimated_minutes: Annotated[int, Field(ge=5, le=480)] = 45
    lab_requirement: Annotated[str, Field(min_length=3, max_length=400)]
    objectives: Annotated[list[Annotated[str, Field(min_length=3, max_length=300)]], Field(min_length=1, max_length=12)]
    evidence_requirements: Annotated[list[Annotated[str, Field(min_length=3, max_length=300)]], Field(min_length=1, max_length=12)]
    skills: Annotated[list[str], Field(max_length=12)] = []

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        cleaned = value.strip().lower()
        if not re.fullmatch(SlugPattern, cleaned):
            raise ValueError("Slug must use lowercase letters, numbers, and single hyphens.")
        return cleaned


class ChallengeUpdateIn(StrictModel):
    title: Annotated[str, Field(min_length=4, max_length=160)] | None = None
    summary: Annotated[str, Field(min_length=10, max_length=400)] | None = None
    description: Annotated[str, Field(min_length=20, max_length=8000)] | None = None
    specialization_id: str | None = None
    difficulty: Difficulty | None = None
    estimated_minutes: Annotated[int, Field(ge=5, le=480)] | None = None
    lab_requirement: Annotated[str, Field(min_length=3, max_length=400)] | None = None
    objectives: Annotated[list[Annotated[str, Field(min_length=3, max_length=300)]], Field(max_length=12)] | None = None
    evidence_requirements: Annotated[list[Annotated[str, Field(min_length=3, max_length=300)]], Field(max_length=12)] | None = None
    skills: Annotated[list[str], Field(max_length=12)] | None = None


class AssessmentCreateIn(StrictModel):
    title: Annotated[str, Field(min_length=4, max_length=160)]
    slug: Annotated[str, Field(max_length=80)] | None = None
    summary: Annotated[str, Field(min_length=10, max_length=400)]
    description: Annotated[str, Field(min_length=20, max_length=4000)]
    specialization_id: str
    difficulty: Difficulty
    duration_minutes: Annotated[int, Field(ge=5, le=180)] = 15
    passing_score: Annotated[int, Field(ge=1, le=100)] = 70

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        cleaned = value.strip().lower()
        if not re.fullmatch(SlugPattern, cleaned):
            raise ValueError("Slug must use lowercase letters, numbers, and single hyphens.")
        return cleaned


class AssessmentUpdateIn(StrictModel):
    title: Annotated[str, Field(min_length=4, max_length=160)] | None = None
    summary: Annotated[str, Field(min_length=10, max_length=400)] | None = None
    description: Annotated[str, Field(min_length=20, max_length=4000)] | None = None
    specialization_id: str | None = None
    difficulty: Difficulty | None = None
    duration_minutes: Annotated[int, Field(ge=5, le=180)] | None = None
    passing_score: Annotated[int, Field(ge=1, le=100)] | None = None


class QuestionCreateIn(StrictModel):
    prompt: Annotated[str, Field(min_length=10, max_length=1000)]
    options: Annotated[list[Annotated[str, Field(min_length=1, max_length=300)]], Field(min_length=2, max_length=6)]
    correct_index: Annotated[int, Field(ge=0, le=5)]
    explanation: Annotated[str, Field(min_length=5, max_length=1000)]
    skill_id: str | None = None
    points: Annotated[int, Field(ge=1, le=10)] = 1

    @field_validator("options")
    @classmethod
    def _unique_options(cls, value: list[str]) -> list[str]:
        cleaned = [_clean_text(option) for option in value]
        if any(not option for option in cleaned):
            raise ValueError("Options cannot be blank.")
        if len({option.lower() for option in cleaned}) != len(cleaned):
            raise ValueError("Options must be distinct.")
        return cleaned


class LabCreateIn(StrictModel):
    slug: Annotated[str, Field(min_length=3, max_length=80)]
    name: Annotated[str, Field(min_length=4, max_length=120)]
    description: Annotated[str, Field(min_length=20, max_length=1500)]
    target_class: Annotated[str, Field(min_length=2, max_length=60)]
    specialization_id: str | None = None
    status: LabStatus = "planned"
    availability_note: Annotated[str, Field(min_length=5, max_length=400)]
    estimated_cpu: Annotated[int, Field(ge=0, le=64)] = 0
    estimated_ram_mb: Annotated[int, Field(ge=0, le=262144)] = 0
    estimated_storage_gb: Annotated[int, Field(ge=0, le=4096)] = 0
    isolation_summary: Annotated[str, Field(min_length=5, max_length=600)]

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not re.fullmatch(SlugPattern, cleaned):
            raise ValueError("Slug must use lowercase letters, numbers, and single hyphens.")
        return cleaned


class LabUpdateIn(StrictModel):
    name: Annotated[str, Field(min_length=4, max_length=120)] | None = None
    description: Annotated[str, Field(min_length=20, max_length=1500)] | None = None
    target_class: Annotated[str, Field(min_length=2, max_length=60)] | None = None
    specialization_id: str | None = None
    status: LabStatus | None = None
    availability_note: Annotated[str, Field(min_length=5, max_length=400)] | None = None
    estimated_cpu: Annotated[int, Field(ge=0, le=64)] | None = None
    estimated_ram_mb: Annotated[int, Field(ge=0, le=262144)] | None = None
    estimated_storage_gb: Annotated[int, Field(ge=0, le=4096)] | None = None
    isolation_summary: Annotated[str, Field(min_length=5, max_length=600)] | None = None


class EvidenceCreateIn(StrictModel):
    title: Annotated[str, Field(min_length=4, max_length=160)]
    summary: Annotated[str, Field(min_length=20, max_length=12000)]
    challenge_id: str | None = None


class EvidenceUpdateIn(StrictModel):
    title: Annotated[str, Field(min_length=4, max_length=160)] | None = None
    summary: Annotated[str, Field(min_length=20, max_length=12000)] | None = None
    challenge_id: str | None = None


class SubmitAnswersIn(StrictModel):
    answers: dict[str, Annotated[int, Field(ge=0, le=9)]]


class AIChatIn(StrictModel):
    message: Annotated[str, Field(min_length=2, max_length=2000)]

    @field_validator("message")
    @classmethod
    def _strip_message(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Message must be at least 2 characters.")
        return cleaned


class InvitationCreateIn(StrictModel):
    email: Annotated[str, Field(min_length=5, max_length=254)]
    platform_role: PlatformRole = "learner"
    team_id: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", cleaned):
            raise ValueError("Enter a valid email address.")
        return cleaned


class TeamCreateIn(StrictModel):
    name: Annotated[str, Field(min_length=2, max_length=80)]
    description: Annotated[str, Field(max_length=400)] = ""

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if len(cleaned) < 2:
            raise ValueError("Team name must be at least 2 characters.")
        return cleaned


class UserUpdateIn(StrictModel):
    platform_role: PlatformRole | None = None
    status: UserStatus | None = None
    team_id: str | None = None
