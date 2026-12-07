"""FastAPI app: demo site, chat API, quote pages and the developer lab.

Run: uvicorn web.main:app --reload
"""

import base64
import json
import os
import time
from datetime import date
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from tabi_quote import catalog, messages
from tabi_quote.extractor import ExtractionError, extract
from tabi_quote.models import Extraction, QuoteResult, QuoteStatus
from tabi_quote.pricing import price

BASE = Path(__file__).parent
app = FastAPI(title="Tabi Quote demo")

# The chat widget is meant to be embedded on other sites with one <script> tag,
# so its API must accept calls from any origin (no cookies or credentials involved).
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
# Static assets live in /public so Vercel serves them from its CDN; locally FastAPI serves them.
PUBLIC = BASE.parent / "public"
if (PUBLIC / "static").is_dir():  # on Vercel the CDN serves it and the folder isn't in the function
    app.mount("/static", StaticFiles(directory=PUBLIC / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")
templates.env.globals.update(missing_text=messages.missing_text, notice_text=messages.notice_text, fmt_date=messages.fmt_date)


def render_quote(result: QuoteResult) -> str:
    """The customer-facing quote document, in the customer's language."""
    c = catalog.load()
    es = result.language.startswith("es")

    def item_label(item):
        if item.code == "base":
            return f"{messages.quote_labels(result.language)['line_haul']} · {result.equipment_label}"
        acc = c["accessorials"].get(item.code, {})
        return acc.get("label_es" if es else "label", item.label)

    return templates.get_template("quote.html").render(
        q=result, L=messages.quote_labels(result.language), lang=result.language, item_label=item_label,
    )


# --- stateless quote links -------------------------------------------------------
# Serverless instances share no memory, so the quote link carries the confirmed request.
# The price is recomputed from the rate card when the link is opened, so editing the
# token can change the request but can never fake a price.


def _quote_token(state: Extraction, result: QuoteResult) -> str:
    payload = {"s": state.model_dump(mode="json"), "id": result.quote_id, "d": result.issued_on.isoformat()}
    return base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")


def _quote_from_token(token: str) -> QuoteResult:
    payload = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    state = Extraction.model_validate(payload["s"])
    return price(state, today=date.fromisoformat(payload["d"]), quote_id=payload["id"])

# --- tiny per-IP rate limit on LLM calls (protects the OpenAI key once public) ---
# Generous on purpose: a whole office testing the demo shares one IP.
LLM_CALLS_PER_MINUTE = int(os.getenv("LLM_CALLS_PER_MINUTE", "60"))
_calls: dict[str, deque] = defaultdict(deque)


def _rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "?"
    now = time.time()
    q = _calls[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= LLM_CALLS_PER_MINUTE:
        raise HTTPException(429, "Too many requests, please wait a minute.")
    q.append(now)


def _empty_state() -> Extraction:
    return Extraction(
        origin=None, destination=None, equipment=None, equipment_raw=None, accessorials=[],
        other_requests=[], customer_name=None, pickup_date_text=None, language="en", user_confirms=False,
    )


def _result_payload(result: QuoteResult) -> dict:
    data = result.model_dump(mode="json")
    data["missing_text"] = [messages.missing_text(m) for m in result.missing]
    data["notices_text"] = [messages.notice_text(n) for n in result.notices]
    return data


# ------------------------------------------------------------------ pages ---


def _lanes_for_view() -> list[dict]:
    return [
        {"origin": f"{l['origin'][0]}, {l['origin'][1]}", "destination": f"{l['destination'][0]}, {l['destination'][1]}",
         "miles": l["miles"], "source": l["source"], **l["rates"]}
        for l in catalog.load()["lanes"]
    ]


@app.get("/", response_class=HTMLResponse)
def site(request: Request):
    c = catalog.load()
    counts = {"lanes": len(c["lanes"]), "equipment": len(c["equipment"]), "accessorials": len(c["accessorials"])}
    return templates.TemplateResponse(request, "site.html", {"page": "home", "counts": counts})


@app.get("/data", response_class=HTMLResponse)
def data_page(request: Request):
    c = catalog.load()
    return templates.TemplateResponse(request, "data.html", {
        "page": "data", "lanes": _lanes_for_view(), "accessorials": c["accessorials"],
        "equipment": c["equipment"], "samples": c["sample_requests"], "about": c["_about"],
    })


@app.get("/lab", response_class=HTMLResponse)
def lab(request: Request):
    c = catalog.load()
    return templates.TemplateResponse(request, "lab.html", {
        "samples": [s["text"] for s in c["sample_requests"]],
        "lanes": _lanes_for_view(),
        "accessorials": {v["label"]: v["price"] for v in c["accessorials"].values()},
    })


@app.get("/quote/{quote_id}", response_class=HTMLResponse)
def quote_page(quote_id: str, t: str):
    try:
        result = _quote_from_token(t)
    except Exception:
        raise HTTPException(404, "Quote link is not valid.")
    if result.quote_id != quote_id or result.status != QuoteStatus.QUOTED:
        raise HTTPException(404, "Quote link is not valid.")
    return render_quote(result)


# -------------------------------------------------------------------- API ---


@app.get("/api/catalog")
def api_catalog():
    """Everything the chat widget needs to draw its buttons."""
    c = catalog.load()
    return {"equipment": c["equipment"], "accessorials": c["accessorials"], "lanes": _lanes_for_view()}


class ChatIn(BaseModel):
    message: str
    state: Extraction | None = None


@app.post("/api/chat")
def api_chat(body: ChatIn, request: Request):
    """Free text (+ what we know so far) -> updated request + what's missing. No quote yet."""
    if not body.message.strip():
        raise HTTPException(400, "Message is empty.")
    _rate_limit(request)
    try:
        state = extract(body.message, body.state)
    except ExtractionError as exc:
        raise HTTPException(502, str(exc))
    return {"state": state.model_dump(mode="json"), "result": _result_payload(price(state))}


@app.post("/api/check")
def api_check(state: Extraction):
    """Buttons changed the request: re-evaluate without calling the LLM."""
    return {"state": state.model_dump(mode="json"), "result": _result_payload(price(state))}


@app.post("/api/confirm")
def api_confirm(state: Extraction):
    """Customer confirmed: issue the quote."""
    result = price(state)
    if result.status != QuoteStatus.QUOTED:
        raise HTTPException(400, "The request is not complete yet.")
    url = f"/quote/{result.quote_id}?t={_quote_token(state, result)}"
    return {"result": _result_payload(result), "quote_url": url}


# --- developer lab endpoints (one-shot email) ---


class EmailIn(BaseModel):
    email: str


def _lab_payload(extraction: Extraction) -> dict:
    result = price(extraction)
    return {
        "extraction": extraction.model_dump(mode="json"),
        "result": result.model_dump(mode="json"),
        "quote_html": render_quote(result),
    }


@app.post("/api/quote")
def lab_quote(body: EmailIn, request: Request):
    if not body.email.strip():
        raise HTTPException(400, "Email is empty.")
    _rate_limit(request)
    try:
        return _lab_payload(extract(body.email))
    except ExtractionError as exc:
        raise HTTPException(502, str(exc))


@app.post("/api/price")
def lab_price(extraction: Extraction):
    return _lab_payload(extraction)
