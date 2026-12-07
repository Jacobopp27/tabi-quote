"""LLM extraction: text -> Extraction (structured JSON). No pricing here.

Works for a one-shot email and for a chat: pass the request understood so far
as ``state`` and the model returns the updated request after the new message.
"""

from __future__ import annotations

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from . import catalog
from .models import Equipment, Extraction

load_dotenv()


def _services() -> str:
    acc = catalog.load()["accessorials"]
    return ", ".join(f"{k} ({v['label']})" for k, v in acc.items())


SYSTEM_PROMPT = f"""You extract truckload freight quote requests from customer messages (any language).
Return ONLY what the customer actually said. Never guess or fill gaps.

- equipment: dry_van, reefer or flatbed ONLY if explicitly named (or an unambiguous synonym:
  "van", "refrigerated"/"refrigerado"/"reefer", "flatbed"/"plataforma"/"cama baja"). Generic words
  ("truck", "camión", "trailer", "load", "shipment") => null, and copy the words into equipment_raw.
- accessorials: only from this list, only if requested: {_services()}.
  Any other special service goes to other_requests (short English phrase).
- origin/destination: city as written (expand obvious abbreviations: "LA" -> "Los Angeles").
  If the message writes the state (e.g. "Dallas TX"), use it and set state_inferred=false.
  Only when the state is NOT written and the city is a well-known US city, fill the two-letter
  code and set state_inferred=true.
- Capture customer_name and pickup_date_text if present. Ignore greetings for pricing.
"""

CHAT_RULES = """
This is a chat. CURRENT_REQUEST is what we understood so far. Return the FULL updated request
after applying the NEW_MESSAGE:
- Keep every field from CURRENT_REQUEST unless the new message changes or removes it.
- "add liftgate" adds; "no hazmat"/"sin hazmat" removes; "make it a reefer" replaces equipment.
- language: the language of the NEW_MESSAGE.
"""


class ExtractionError(RuntimeError):
    pass


def extract(message: str, state: Extraction | None = None) -> Extraction:
    if not os.getenv("OPENAI_API_KEY"):
        raise ExtractionError("OPENAI_API_KEY is not set. Add it to .env")

    instructions = SYSTEM_PROMPT
    text = message
    if state is not None:
        instructions += CHAT_RULES
        text = (
            "CURRENT_REQUEST:\n" + json.dumps(state.model_dump(mode="json"), ensure_ascii=False)
            + "\n\nNEW_MESSAGE:\n" + message
        )

    try:
        response = OpenAI().responses.parse(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            instructions=instructions,
            input=text,
            text_format=Extraction,
            temperature=0,
        )
    except Exception as exc:  # network, auth, model errors
        raise ExtractionError(f"OpenAI request failed: {exc}") from exc
    if response.output_parsed is None:
        raise ExtractionError("The model did not return a valid extraction.")
    return _normalize(response.output_parsed)


# Deterministic safety net: if the model left equipment empty but the customer used
# an unambiguous industry word, map it. Generic words ("truck") are NOT here on purpose.
EQUIPMENT_SYNONYMS = {
    "van": "dry_van", "dry van": "dry_van", "dryvan": "dry_van", "caja seca": "dry_van",
    "reefer": "reefer", "refrigerated": "reefer", "refrigerado": "reefer", "refrigerada": "reefer",
    "flatbed": "flatbed", "flat bed": "flatbed", "plataforma": "flatbed",
}


def _normalize(ex: Extraction) -> Extraction:
    if ex.equipment is None and ex.equipment_raw:
        raw = " ".join(ex.equipment_raw.lower().replace("-", " ").split())
        for article in ("a ", "an ", "un ", "una "):
            raw = raw.removeprefix(article)
        if raw in EQUIPMENT_SYNONYMS:
            ex.equipment = Equipment(EQUIPMENT_SYNONYMS[raw])
    return ex
