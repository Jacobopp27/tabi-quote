"""Data shapes shared by every layer.

Two families of models live here:

* ``Extraction`` is what the LLM returns. It describes *what the customer said*,
  nothing more. It has no prices in it on purpose.
* ``QuoteResult`` is what the deterministic pricing engine returns. It is the
  only thing the quote template is allowed to read.
"""

from __future__ import annotations

from datetime import date
from enum import Enum

from pydantic import BaseModel, Field

from . import catalog


class Equipment(str, Enum):
    DRY_VAN = "dry_van"
    REEFER = "reefer"
    FLATBED = "flatbed"


# Built from data/catalog.json so adding a service there is enough for the LLM
# schema, the pricing engine and the UI to pick it up.
Accessorial = Enum(
    "Accessorial",
    {key.upper(): key for key in catalog.load()["accessorials"]},
    type=str,
)


# --------------------------------------------------------------------------- #
# LLM output
#
# OpenAI strict structured outputs require every field to be present, so no
# field has a default: "not mentioned" is expressed as ``null`` / empty list.
# --------------------------------------------------------------------------- #


class Location(BaseModel):
    city: str | None = Field(description="City name as a proper noun, e.g. 'Dallas'. null if not stated.")
    state: str | None = Field(
        description="Two-letter US state code, e.g. 'TX'. Fill it from general knowledge "
        "for well-known US cities and set state_inferred=true. null if unknowable."
    )
    state_inferred: bool = Field(description="true if the state was NOT written in the email.")


class Extraction(BaseModel):
    origin: Location | None = Field(description="Pickup location. null if not stated.")
    destination: Location | None = Field(description="Delivery location. null if not stated.")
    equipment: Equipment | None = Field(
        description="Trailer type ONLY if the customer explicitly names it (or an unambiguous "
        "synonym: 'van'/'dry van', 'reefer'/'refrigerated'/'refrigerado', 'flatbed'/'plataforma'). "
        "Generic words like 'truck', 'camión', 'trailer' mean null."
    )
    equipment_raw: str | None = Field(
        description="The exact words the customer used for the vehicle, e.g. 'truck'. null if none."
    )
    accessorials: list[Accessorial] = Field(
        description="Only services explicitly requested. Empty list if none."
    )
    other_requests: list[str] = Field(
        description="Any other special service requested that is not in the accessorials enum, "
        "e.g. 'inside delivery'. Empty list if none."
    )
    customer_name: str | None = Field(description="Sender's name if signed. null otherwise.")
    pickup_date_text: str | None = Field(
        description="Pickup date/time exactly as written, e.g. 'Tuesday'. null if not stated."
    )
    language: str = Field(description="ISO 639-1 code of the email's language, e.g. 'en', 'es'.")
    user_confirms: bool = Field(
        description="true ONLY if the latest message is a plain confirmation of the request "
        "('yes', 'sí', 'correct', 'go ahead', 'ok') with no changes."
    )


# --------------------------------------------------------------------------- #
# Pricing output
# --------------------------------------------------------------------------- #


class QuoteStatus(str, Enum):
    QUOTED = "quoted"
    NEEDS_INFO = "needs_info"
    LANE_NOT_SERVED = "lane_not_served"


class MissingField(str, Enum):
    ORIGIN = "origin"
    DESTINATION = "destination"
    EQUIPMENT = "equipment"


class LineItem(BaseModel):
    code: str  # "base" or an Accessorial value
    label: str
    amount: int


class EquipmentOption(BaseModel):
    """Shown when the lane is known but the equipment is not: prices, no pick."""

    equipment: Equipment
    label: str
    base: int
    total: int


class Notice(BaseModel):
    """Something the customer/broker should know that does not block the quote."""

    code: str
    params: dict[str, str] = {}


class Place(BaseModel):
    city: str
    state: str

    @property
    def label(self) -> str:
        return f"{self.city}, {self.state}"


class QuoteResult(BaseModel):
    quote_id: str
    status: QuoteStatus
    issued_on: date
    valid_until: date
    language: str = "en"

    origin: Place | None = None
    destination: Place | None = None
    equipment: Equipment | None = None
    equipment_label: str | None = None

    line_items: list[LineItem] = []
    total: int | None = None

    missing: list[MissingField] = []
    options: list[EquipmentOption] = []
    notices: list[Notice] = []
    suggestions: list[str] = []  # served lanes close to what was asked
    miles: int | None = None

    customer_name: str | None = None
    pickup_date_text: str | None = None
    currency: str = "USD"
