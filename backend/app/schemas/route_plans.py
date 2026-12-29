from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator


class Point(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    pickup_volume: str | None = Field(default=None, min_length=1, max_length=500)
    address: str = Field(min_length=5, max_length=500)
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)


class StopConstraints(BaseModel):
    service_minutes: float | None = Field(default=None, ge=0, le=1440, allow_inf_nan=False)
    window_start: datetime | None = None
    window_end: datetime | None = None
    forbidden_vehicle_types: list[str] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def valid_window(self):
        for value in (self.window_start, self.window_end):
            if value and (value.tzinfo is None or value.utcoffset() is None):
                raise ValueError('Informe fuso horário nas janelas de atendimento')
        if self.window_start and self.window_end and self.window_start > self.window_end:
            raise ValueError('Janela de atendimento inválida')
        return self


class PlannedInvoice(StopConstraints):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    number: str = Field(min_length=1, max_length=80)
    volumes: int | None = Field(default=None, gt=0, le=1000000)
    destination: Point
    source: Literal["MANUAL", "SANKHYA"] = "MANUAL"
    external_id: str | None = Field(default=None, min_length=1, max_length=120)
    company: str | None = Field(default=None, max_length=80)
    series: str | None = Field(default=None, max_length=80)
    partner: str | None = Field(default=None, max_length=300)
    weight_kg: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    volume_m3: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    operation: Literal['DELIVERY', 'PICKUP'] = 'DELIVERY'
    field_sources: dict[str, Literal['MANUAL', 'SANKHYA']] = Field(default_factory=dict)



class PlanInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=160)
    vehicle_id: int | None = None
    driver_id: int | None = Field(default=None, gt=0)
    profile: Literal["car", "truck"] = "car"
    origin: Point | None = None
    return_point: Point | None = None
    departure_at: datetime | None = None
    invoices: list[PlannedInvoice] = Field(default_factory=list, max_length=100)
    objective: Literal["duration", "distance"] = "duration"
    revision: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def unique_numbers(self):
        validate_invoices(self.invoices)
        if self.departure_at and (self.departure_at.tzinfo is None or self.departure_at.utcoffset() is None):
            raise ValueError('Informe fuso horário na saída')
        return self


class CalculateInput(BaseModel):
    revision: int = Field(ge=0)
    optimize: bool = True


class RevisionInput(BaseModel):
    revision: int = Field(ge=0)


def validate_invoices(invoices):
    # A repeated invoice on another trip is a legitimate redelivery. Within a
    # plan, NUNOTA wins; company/series disambiguate invoice numbers.
    external, identities, numbers = set(), set(), {}
    for n in invoices:
        number = str(int(n.number)) if n.number.isdecimal() else n.number.casefold()
        identity = (number, n.company or '', n.series or '')
        if (n.external_id and n.external_id in external) or (identity in identities and not n.external_id):
            raise ValueError('Número de nota duplicado ou NUNOTA repetido')
        for prior in numbers.get(number, []):
            if not (n.company and n.series and prior.company and prior.series) and not (
                n.external_id and prior.external_id and n.external_id != prior.external_id):
                raise ValueError('Nota ambígua: informe NUNOTA ou empresa e série')
        external.add(n.external_id) if n.external_id else None
        identities.add(identity)
        numbers.setdefault(number, []).append(n)
