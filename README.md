# Tabi Quote: freight email → price

**Live demo:** https://tabi.jacoboposada.com · [rate card & test data](https://tabi.jacoboposada.com/data) · [dev lab](https://tabi.jacoboposada.com/lab)

The LLM **reads** the email. Python **prices** it. The quote template only shows what the pricing engine returns.

```
email ─► OpenAI (strict JSON schema) ─► pydantic ─► pricing.py (rate card) ─► quote.html
```

## Run
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env   # add OPENAI_API_KEY
.venv/bin/python cli.py --samples            # CLI
.venv/bin/uvicorn web.main:app --reload      # UI at http://localhost:8000
```

## Tests
```bash
.venv/bin/python -m pytest                 # 18 pricing/API rules, no LLM, <1 s
.venv/bin/python scripts/eval_chat.py      # 21 real conversations against the LLM (multi-turn, ES, edge cases)
```

## Results for the 3 emails
| # | Extracted | Result |
|---|---|---|
| 1 | Dry Van, Dallas TX → Atlanta GA, liftgate | **$1,925** (1,850 + 75) |
| 2 | Flatbed, Houston → Miami (Spanish, states inferred), hazmat | **$2,950** (2,700 + 250) |
| 3 | Chicago → Atlanta, "truck" | **Needs info: equipment type.** Shows the 3 options, does not pick one |

## Design decisions (thinking out loud)
- **No guessing.** `equipment` is an enum that the model must leave `null` for generic words like "truck". The raw word is kept in `equipment_raw` so we can tell the customer why we can't price it.
- **The LLM never sees prices.** Pricing is deterministic and lives in `tabi_quote/pricing.py`. The same JSON always gives the same price.
- **Three outcomes:** `quoted`, `needs_info` (lists what's missing; if only the equipment is missing, shows every option), `lane_not_served` (both cities known but lane not on the card; direction matters).
- **Transparency notes:** inferred states ("Houston" → TX), requests we don't price (e.g. "inside delivery"), reverse-lane only.
- **UI:** you can edit the extracted JSON and re-price without calling the LLM (`POST /api/price`), which makes the pricing rules easy to test.

## Demo site (part 2)
- `/` landing page in Tabi's visual style with a **Get a quote** chat widget (bottom right)
- `/data` rate card, accessorials and test requests, all read from `data/catalog.json`
- `/lab` developer view: email → JSON → quote side by side

Chat flow: free text (EN/ES) → LLM updates the request → the engine says what's missing → the bot asks **only** for that
(equipment shows each option with its price) → confirmation card editable with buttons (no LLM) → itemized quote + PDF.
Unknown lanes are never priced; the bot suggests served lanes instead.

The widget is one file (`public/static/widget.js`). To add it to any site:

```html
<script src="https://tabi.jacoboposada.com/static/widget.js" defer></script>
```

Any element with `data-open-quote` opens it (`data-prefill="..."` sends a message).
The OpenAI key stays on the server; LLM endpoints have a per-IP rate limit.

## Deploy (Vercel)
- `app.py` exposes the FastAPI app; Vercel detects it natively and routes every request to it.
- Static assets live in `public/static` (served by Vercel's CDN, mounted by FastAPI locally).
- Quote links are stateless: the link carries the confirmed request and the page re-prices it from the rate card, so a tampered link can't fake a price.
- Set `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`, `LLM_CALLS_PER_MINUTE`) as environment variables.

## Files
- `data/catalog.json`: lanes (brief + fictitious), equipment, accessorials, test requests
- `public/static/widget.js` / `widget.css`: the chat widget
- `tabi_quote/models.py`: LLM schema (`Extraction`) and pricing output (`QuoteResult`)
- `tabi_quote/rates.py`: rate card
- `tabi_quote/extractor.py`: OpenAI structured-output call
- `tabi_quote/pricing.py`: deterministic engine
- `web/`: FastAPI, test UI, and the customer quote template
