"""Private record drafts. Only validated input can become an API payload."""

import secrets
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from bot.models.payloads import GasRecordPayload, OdometerRecordPayload, ServiceRecordPayload
from bot.models.validators import (
    GasRecordModel,
    OdometerRecordModel,
    ServiceRecordModel,
    validate_fuel_date,
)

Record = GasRecordModel | ServiceRecordModel | OdometerRecordModel


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    owner: int = Field(gt=0)
    chat: int = Field(gt=0)
    vehicle: int = Field(gt=0)
    token: str = Field(default_factory=lambda: secrets.token_urlsafe(12))
    kind: Literal["fuel", "service", "odo"]
    fields: dict[str, str | int | float | bool]

    @classmethod
    def create(cls, owner: int, chat: int, vehicle: int, record: Record) -> "Draft":
        kind = (
            "fuel"
            if isinstance(record, GasRecordModel)
            else "service"
            if isinstance(record, ServiceRecordModel)
            else "odo"
        )
        return cls(owner=owner, chat=chat, vehicle=vehicle, kind=kind, fields=record.model_dump())

    @model_validator(mode="after")
    def check_fields(self) -> "Draft":
        record = self.record()
        if self.owner != self.chat or set(self.fields) != set(type(record).model_fields):
            raise ValueError("Invalid draft scope or fields")
        validate_fuel_date(record.date)
        return self

    def record(self) -> Record:
        model = {"fuel": GasRecordModel, "service": ServiceRecordModel, "odo": OdometerRecordModel}[
            self.kind
        ]
        return model.model_validate(self.fields)

    def matches(self, user: int, chat: int, token: str) -> bool:
        return self.owner == user and self.chat == chat and self.token == token

    def payload(self) -> GasRecordPayload | ServiceRecordPayload | OdometerRecordPayload:
        record = self.record()
        if isinstance(record, GasRecordModel):
            return GasRecordPayload.from_validated(record)
        if isinstance(record, ServiceRecordModel):
            return ServiceRecordPayload.from_validated(record)
        return OdometerRecordPayload.from_validated(record)
