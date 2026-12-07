"""Human-readable text (EN/ES) for the CLI and the quote document."""

MISSING = {
    "en": {
        "origin": "Pickup city and state",
        "destination": "Delivery city and state",
        "equipment": "Equipment type (Dry Van, Reefer or Flatbed)",
    },
    "es": {
        "origin": "Ciudad y estado de recogida",
        "destination": "Ciudad y estado de entrega",
        "equipment": "Tipo de equipo (Dry Van, Reefer o Flatbed)",
    },
}

NOTICES = {
    "en": {
        "state_inferred": "State not written in the request; assumed {place}.",
        "state_unknown": "Could not determine the state for '{city}'.",
        "equipment_ambiguous": "Customer said '{raw}', which does not specify an equipment type.",
        "unpriced_request": "Requested '{request}', which is not on our service list. Not priced; a broker will follow up.",
        "reverse_lane_only": "We only have the reverse lane on the rate card ({lane}).",
    },
    "es": {
        "state_inferred": "El estado no venía en la solicitud; asumimos {place}.",
        "state_unknown": "No se pudo determinar el estado de '{city}'.",
        "equipment_ambiguous": "El cliente dijo '{raw}', que no indica el tipo de equipo.",
        "unpriced_request": "Se pidió '{request}', que no está en nuestra lista de servicios. No se cotiza; un broker hará seguimiento.",
        "reverse_lane_only": "Solo tenemos la ruta inversa en la tabla ({lane}).",
    },
}


def _lang(lang: str) -> str:
    return "es" if (lang or "").startswith("es") else "en"


def missing_text(code, lang: str = "en") -> str:
    return MISSING[_lang(lang)][getattr(code, "value", code)]


def notice_text(notice, lang: str = "en") -> str:
    return NOTICES[_lang(lang)].get(notice.code, notice.code).format(**notice.params)


# ---- quote document -------------------------------------------------------

QUOTE = {
    "en": {
        "issued": "Issued", "valid": "Valid until", "quoted": "Quoted", "needs_info": "Info needed",
        "lane_not_served": "Lane not served", "h_quoted": "Your freight quote, <em>ready.</em>",
        "h_needs_info": "Almost there, <em>one detail away.</em>", "h_lane_not_served": "We can't price <em>this lane yet.</em>",
        "hi": "Hi {name}, thanks for your request.", "thanks": "Thanks for your request.",
        "origin": "ORIGIN", "destination": "DESTINATION", "equipment": "Equipment", "pickup": "Pickup",
        "tbd": "To be confirmed", "basis": "Rate basis", "per_load": "USD / load", "miles": "Distance",
        "desc": "Description", "amount": "Amount", "total": "Total", "line_haul": "Line haul",
        "not_served_t": "This lane is not on our rate card",
        "not_served_b": "{lane} has no published rate. A broker will follow up with a custom price.",
        "need_t": "To price this load we need:", "ref": "For reference, this lane prices at (incl. requested services):",
        "foot_l": "All-in price per load, USD. Subject to capacity at booking.", "foot_r": "Demo prototype · fictitious rates",
        "print": "Print / Save as PDF",
    },
    "es": {
        "issued": "Emitida", "valid": "Válida hasta", "quoted": "Cotizada", "needs_info": "Falta información",
        "lane_not_served": "Ruta no disponible", "h_quoted": "Tu cotización está <em>lista.</em>",
        "h_needs_info": "Casi listo, <em>falta un detalle.</em>", "h_lane_not_served": "Aún no cotizamos <em>esta ruta.</em>",
        "hi": "Hola {name}, gracias por tu solicitud.", "thanks": "Gracias por tu solicitud.",
        "origin": "ORIGEN", "destination": "DESTINO", "equipment": "Equipo", "pickup": "Recogida",
        "tbd": "Por confirmar", "basis": "Base de tarifa", "per_load": "USD / carga", "miles": "Distancia",
        "desc": "Concepto", "amount": "Valor", "total": "Total", "line_haul": "Flete",
        "not_served_t": "Esta ruta no está en nuestra tabla de tarifas",
        "not_served_b": "{lane} no tiene tarifa publicada. Un broker te contactará con un precio a medida.",
        "need_t": "Para cotizar esta carga necesitamos:", "ref": "Como referencia, esta ruta cuesta (incluye servicios pedidos):",
        "foot_l": "Precio total por carga, USD. Sujeto a disponibilidad al reservar.", "foot_r": "Prototipo demo · tarifas ficticias",
        "print": "Imprimir / Guardar PDF",
    },
}

MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def quote_labels(lang: str) -> dict:
    return QUOTE[_lang(lang)]


def fmt_date(d, lang: str = "en") -> str:
    if _lang(lang) == "es":
        return f"{d.day} {MONTHS_ES[d.month - 1]} {d.year}"
    return d.strftime("%b %-d, %Y")
