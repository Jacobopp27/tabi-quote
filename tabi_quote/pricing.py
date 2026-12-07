"""Deterministic pricing engine.

Input: an ``Extraction`` (what the customer said).
Output: a ``QuoteResult`` (what we answer).

Rules:
* Never guess. If origin, destination or equipment is missing, we do not price.
* Only lanes on the rate card get a price, and only in the listed direction.
* When the lane is known but the equipment is not, we show every option
  side by side and let the customer choose. We never pick one for them.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from . import rates
from .models import (
    EquipmentOption,
    Extraction,
    LineItem,
    Location,
    MissingField,
    Notice,
    Place,
    QuoteResult,
    QuoteStatus,
)

QUOTE_VALIDITY_DAYS = 7


def _resolve(loc: Location | None, notices: list[Notice]) -> tuple[Place | None, bool]:
    """Return (place, on_rate_card). ``place`` is None if the location is unusable."""
    if loc is None or not loc.city:
        return None, False

    canonical = rates.canonical_place(loc.city, loc.state)
    if canonical:
        place = Place(city=canonical[0], state=canonical[1])
        if loc.state_inferred or not loc.state:
            notices.append(Notice(code="state_inferred", params={"place": place.label}))
        return place, True

    if not loc.state:
        # A city we don't serve and whose state we can't pin down.
        notices.append(Notice(code="state_unknown", params={"city": loc.city.strip()}))
        return None, False

    place = Place(city=loc.city.strip().title(), state=loc.state.strip().upper())
    if loc.state_inferred:
        notices.append(Notice(code="state_inferred", params={"place": place.label}))
    return place, False


def price(extraction: Extraction, today: date | None = None, quote_id: str | None = None) -> QuoteResult:
    today = today or date.today()
    notices: list[Notice] = []

    origin, origin_known = _resolve(extraction.origin, notices)
    destination, dest_known = _resolve(extraction.destination, notices)

    # One notice for all inferred states instead of one per city.
    inferred = [n.params["place"] for n in notices if n.code == "state_inferred"]
    if inferred:
        notices = [n for n in notices if n.code != "state_inferred"]
        notices.insert(0, Notice(code="state_inferred", params={"place": " · ".join(inferred)}))

    missing: list[MissingField] = []
    if origin is None:
        missing.append(MissingField.ORIGIN)
    if destination is None:
        missing.append(MissingField.DESTINATION)
    if extraction.equipment is None:
        missing.append(MissingField.EQUIPMENT)
        if extraction.equipment_raw:
            notices.append(Notice(code="equipment_ambiguous", params={"raw": extraction.equipment_raw}))

    for request in extraction.other_requests:
        notices.append(Notice(code="unpriced_request", params={"request": request}))

    # De-duplicate accessorials while keeping the customer's order.
    accessorials = list(dict.fromkeys(extraction.accessorials))
    accessorial_items = [
        LineItem(code=a.value, label=rates.ACCESSORIAL_LABELS[a], amount=rates.ACCESSORIAL_RATES[a])
        for a in accessorials
    ]
    accessorial_total = sum(item.amount for item in accessorial_items)

    lane_rates = None
    if origin and destination and origin_known and dest_known:
        lane_rates = rates.lookup_lane((origin.city, origin.state), (destination.city, destination.state))

    result = QuoteResult(
        quote_id=quote_id or f"Q-{today:%y%m%d}-{uuid.uuid4().hex[:4].upper()}",
        status=QuoteStatus.NEEDS_INFO,
        issued_on=today,
        valid_until=today + timedelta(days=QUOTE_VALIDITY_DAYS),
        language=(extraction.language or "en").lower()[:2],
        origin=origin,
        destination=destination,
        equipment=extraction.equipment,
        equipment_label=rates.EQUIPMENT_LABELS[extraction.equipment] if extraction.equipment else None,
        missing=missing,
        notices=notices,
        customer_name=extraction.customer_name,
        pickup_date_text=extraction.pickup_date_text,
    )

    # Both ends are known but the lane is not on the card: say so, no price.
    if origin and destination and lane_rates is None:
        result.status = QuoteStatus.LANE_NOT_SERVED
        reverse = None
        if origin_known and dest_known:
            reverse = rates.lookup_lane((destination.city, destination.state), (origin.city, origin.state))
        if reverse:
            result.notices.append(Notice(code="reverse_lane_only", params={
                "lane": f"{destination.label} → {origin.label}",
            }))
        result.suggestions = rates.lanes_touching(origin.city, destination.city)
        return result

    if lane_rates:
        result.miles = rates.LANE_MILES[((origin.city, origin.state), (destination.city, destination.state))]

    # Something needed is missing: list it. If we know the lane, show options.
    if missing:
        result.status = QuoteStatus.NEEDS_INFO
        if lane_rates and missing == [MissingField.EQUIPMENT]:
            result.options = [
                EquipmentOption(
                    equipment=eq,
                    label=rates.EQUIPMENT_LABELS[eq],
                    base=base,
                    total=base + accessorial_total,
                )
                for eq, base in lane_rates.items()
            ]
            result.line_items = accessorial_items
        return result

    # Everything is here and the lane exists: price it.
    base = lane_rates[extraction.equipment]
    result.status = QuoteStatus.QUOTED
    result.line_items = [
        LineItem(code="base", label=f"Line haul · {result.equipment_label}", amount=base),
        *accessorial_items,
    ]
    result.total = base + accessorial_total
    return result
