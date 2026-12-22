"""Shared API conventions for implemented and draft contracts."""

from datetime import UTC, datetime
from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, model_validator

API_MAJOR_VERSION = "v1"
CONTRACT_VERSION = "1.1.0"
Revision = Annotated[int, Field(strict=True, ge=1)]
Count = Annotated[int, Field(strict=True, ge=0)]
Cursor = Annotated[str, Field(min_length=1, max_length=512)]


def as_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


UtcTimestamp = Annotated[AwareDatetime, AfterValidator(as_utc)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class PageQuery(Contract):
    limit: int = Field(default=20, ge=1, le=100)
    cursor: Cursor | None = None


T = TypeVar("T")


class Page(Contract, Generic[T]):
    items: list[T] = Field(max_length=100)
    next_cursor: Cursor | None
    has_more: bool

    @model_validator(mode="after")
    def validate_cursor(self):
        if self.has_more != (self.next_cursor is not None):
            raise ValueError("has_more must agree with next_cursor")
        return self


class FieldError(Contract):
    field: str = Field(max_length=200)
    code: str = Field(max_length=80)
    message: str = Field(max_length=200)


class ConflictDetails(Contract):
    resource_type: str = Field(max_length=80)
    expected_revision: Revision
    current_revision: Revision
    retry_mode: Literal["review", "refresh"]


class ApiError(Contract):
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=False)
    code: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=300)
    request_id: UUID
    field_errors: list[FieldError] | None = Field(default=None, max_length=20)
    details: ConflictDetails | None = None


class ErrorEnvelope(Contract):
    error: ApiError


class RetryableCommand(Contract):
    operation_id: UUID


class RevisionCommand(RetryableCommand):
    expected_revision: Revision


class OperationReceipt(Contract):
    operation_id: UUID
    outcome: Literal["applied", "replayed", "no_change"]
    revision: Revision
