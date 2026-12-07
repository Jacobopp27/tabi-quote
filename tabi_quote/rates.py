"""Rate card, read from data/catalog.json (USD per load)."""

from __future__ import annotations

from . import catalog
from .models import Accessorial, Equipment

Lane = tuple[tuple[str, str], tuple[str, str]]  # ((city, state), (city, state))

_data = catalog.load()

LANE_RATES: dict[Lane, dict[Equipment, int]] = {
    (tuple(l["origin"]), tuple(l["destination"])): {Equipment(k): v for k, v in l["rates"].items()}
    for l in _data["lanes"]
}
LANE_MILES: dict[Lane, int] = {
    (tuple(l["origin"]), tuple(l["destination"])): l["miles"] for l in _data["lanes"]
}

ACCESSORIAL_RATES: dict[Accessorial, int] = {
    Accessorial(k): v["price"] for k, v in _data["accessorials"].items()
}
ACCESSORIAL_LABELS: dict[Accessorial, str] = {
    Accessorial(k): v["label"] for k, v in _data["accessorials"].items()
}
EQUIPMENT_LABELS: dict[Equipment, str] = {
    Equipment(k): v["label"] for k, v in _data["equipment"].items()
}


def _key(city: str) -> str:
    return " ".join(city.strip().lower().replace(".", "").split())


# Common short names customers use.
ALIASES = {"la": "los angeles", "slc": "salt lake city", "nyc": "new york", "vegas": "las vegas"}


def known_places() -> set[tuple[str, str]]:
    places = set()
    for origin, destination in LANE_RATES:
        places.add(origin)
        places.add(destination)
    return places


def canonical_place(city: str, state: str | None) -> tuple[str, str] | None:
    """Map free-form city/state to the rate card's spelling, or None if not on the card.

    If ``state`` is missing we only resolve it when exactly one city on the card
    has that name.
    """
    key = ALIASES.get(_key(city), _key(city))
    matches = [p for p in known_places() if _key(p[0]) == key]
    if state:
        matches = [p for p in matches if p[1] == state.strip().upper()]
    return matches[0] if len(matches) == 1 else None


def lookup_lane(origin: tuple[str, str], destination: tuple[str, str]) -> dict[Equipment, int] | None:
    return LANE_RATES.get((origin, destination))


def lanes_touching(city: str | None, destination_city: str | None) -> list[str]:
    """Served lanes that start at the requested origin or end at the requested destination."""
    out = []
    for (o, d) in LANE_RATES:
        if (city and _key(o[0]) == _key(city)) or (destination_city and _key(d[0]) == _key(destination_city)):
            out.append(f"{o[0]}, {o[1]} → {d[0]}, {d[1]}")
    return out
