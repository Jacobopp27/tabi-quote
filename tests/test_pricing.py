"""Deterministic pricing rules. No LLM involved: run with `pytest`."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from tabi_quote.extractor import _normalize
from tabi_quote.models import Extraction, Location
from tabi_quote.pricing import price
from web.main import app


def req(origin=None, destination=None, equipment=None, accessorials=(), raw=None, other=(), lang="en"):
    loc = lambda p: Location(city=p[0], state=p[1], state_inferred=p[1] is None) if p else None
    return Extraction(
        origin=loc(origin), destination=loc(destination), equipment=equipment, equipment_raw=raw,
        accessorials=list(accessorials), other_requests=list(other), customer_name=None,
        pickup_date_text=None, language=lang, user_confirms=False,
    )


# --- the three emails from the brief -------------------------------------------------

def test_brief_email_1_dry_van_liftgate():
    r = price(req(("Dallas", "TX"), ("Atlanta", "GA"), "dry_van", ["liftgate"]))
    assert r.status.value == "quoted" and r.total == 1925
    assert [i.amount for i in r.line_items] == [1850, 75]


def test_brief_email_2_flatbed_hazmat():
    r = price(req(("Houston", "TX"), ("Miami", "FL"), "flatbed", ["hazmat"]))
    assert r.status.value == "quoted" and r.total == 2950


def test_brief_email_3_truck_is_not_an_equipment():
    r = price(req(("Chicago", "IL"), ("Atlanta", "GA"), None, raw="truck"))
    assert r.status.value == "needs_info"
    assert [m.value for m in r.missing] == ["equipment"]
    assert r.total is None
    assert {o.equipment.value: o.total for o in r.options} == {"dry_van": 1700, "reefer": 2150, "flatbed": 1950}


# --- rules ------------------------------------------------------------------------------

def test_never_prices_unknown_lane():
    r = price(req(("Denver", "CO"), ("Chicago", "IL"), "dry_van"))
    assert r.status.value == "lane_not_served" and r.total is None
    assert "Denver, CO → Salt Lake City, UT" in r.suggestions


def test_direction_matters():
    assert price(req(("Atlanta", "GA"), ("Dallas", "TX"), "dry_van")).status.value == "lane_not_served"
    assert price(req(("Houston", "TX"), ("Dallas", "TX"), "reefer")).total == 1050
    assert price(req(("Dallas", "TX"), ("Houston", "TX"), "reefer")).total == 1100


def test_everything_missing():
    r = price(req())
    assert {m.value for m in r.missing} == {"origin", "destination", "equipment"}


def test_all_accessorials_stack_and_dedupe():
    r = price(req(("Dallas", "TX"), ("Atlanta", "GA"), "reefer", ["liftgate", "hazmat", "team_drivers", "liftgate"]))
    assert r.total == 2300 + 75 + 250 + 600


def test_unlisted_service_is_flagged_not_priced():
    r = price(req(("Newark", "NJ"), ("Boston", "MA"), "flatbed", ["tarping"], other=["white glove"]))
    assert r.total == 1300 + 125
    assert any(n.code == "unpriced_request" for n in r.notices)


def test_city_without_state_and_aliases():
    r = price(req(("LA", None), ("Phoenix", None), "reefer", ["team_drivers"]))
    assert r.status.value == "quoted" and r.total == 2050
    assert r.origin.label == "Los Angeles, CA"
    assert [n.code for n in r.notices].count("state_inferred") == 1


def test_validity_is_seven_days():
    r = price(req(("Dallas", "TX"), ("Atlanta", "GA"), "dry_van"), today=date(2026, 12, 7))
    assert r.valid_until == date(2026, 12, 14)


@pytest.mark.parametrize("raw,expected", [("Van", "dry_van"), ("a refrigerated", "reefer"), ("plataforma", "flatbed"), ("truck", None), ("camión", None)])
def test_equipment_synonym_safety_net(raw, expected):
    ex = _normalize(req(raw=raw))
    assert (ex.equipment.value if ex.equipment else None) == expected


# --- API (no LLM) -----------------------------------------------------------------------

client = TestClient(app)


def test_pages_load():
    for path in ["/", "/data", "/lab", "/api/catalog", "/static/widget.js"]:
        assert client.get(path).status_code == 200, path


def test_confirm_issues_quote_in_customer_language():
    body = req(("Houston", "TX"), ("Miami", "FL"), "flatbed", ["hazmat"], lang="es").model_dump(mode="json")
    r = client.post("/api/confirm", json=body).json()
    html = client.get(r["quote_url"]).text
    assert "$2,950.00" in html and "Tu cotización" in html


def test_confirm_refuses_incomplete_request():
    body = req(("Chicago", "IL"), ("Atlanta", "GA")).model_dump(mode="json")
    assert client.post("/api/confirm", json=body).status_code == 400


def test_quote_link_is_stateless_and_cannot_fake_a_price():
    import base64, json
    body = req(("Dallas", "TX"), ("Atlanta", "GA"), "dry_van", ["liftgate"]).model_dump(mode="json")
    url = client.post("/api/confirm", json=body).json()["quote_url"]
    assert "$1,925.00" in client.get(url).text
    # Tamper with the token: the page reprices from the rate card instead of trusting it.
    qid, token = url.split("/quote/")[1].split("?t=")
    payload = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    payload["s"]["equipment"] = "reefer"
    forged = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    assert "$2,375.00" in client.get(f"/quote/{qid}?t={forged}").text


def test_invalid_quote_link():
    assert client.get("/quote/Q-1?t=garbage").status_code == 404
