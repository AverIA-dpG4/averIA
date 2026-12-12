"""Resolve version confirmations before querying the document index."""

import re
from dataclasses import dataclass

from .chunk_utils import ALL_VERSIONS, DOCUMENT_REVISIONS


VERSION_NUMBER = r"\d{1,2}\.\d{1,2}"
BARE_VERSION = re.compile(
    rf"¿?\s*(?:y\s+)?(?:(?:en|para)\s+)?(?:es\s+)?"
    rf"(?:(?:la\s+)?versi[oó]n\s+)?v?({VERSION_NUMBER})[.!?]?",
    re.I,
)
TAGGED_VERSION = re.compile(rf"\bv\s*({VERSION_NUMBER})(?![\w.]\d|\w)", re.I)
VEHICLE_VERSION = re.compile(
    r"\b(?:versi[oó]n (?:del veh[ií]culo|del sistema)|veh[ií]culo(?: es)?"
    r"|(?:tengo|en|para) (?:la )?versi[oó]n)"
    rf"\s*:?\s*({VERSION_NUMBER})(?![\w.]\d|\w)",
    re.I,
)
DOCUMENT_VERSION = re.compile(
    rf"\b(?:revisi[oó]n|rev\.|versi[oó]n (?:del procedimiento|del documento)"
    rf"|(?:HTM240-)?[A-Z]+-\d{{3}}[\s,:]+versi[oó]n)"
    rf"\s*:?\s*v?{VERSION_NUMBER}\b",
    re.I,
)

REFERENTIAL_QUESTION = re.compile(
    r"\b(?:ese c[oó]digo|esa pieza|ese componente|ese testigo|ese procedimiento)\b", re.I,
)

GREETING_REPLY = "¡Hola! ¿En qué puedo ayudarte con tu ThermoDrive?"
FAREWELL_REPLY = "¡Hasta luego! Si tienes otra consulta sobre tu ThermoDrive, aquí estaré."
THANKS_REPLY = "¡De nada! Si tienes otra consulta sobre tu ThermoDrive, dime."
CAPABILITIES_REPLY = (
    "Puedo buscar códigos, componentes y procedimientos del ThermoDrive HTM-240, "
    "explicar lo que documentan sus manuales y mostrarte las fuentes. "
    "Dime qué quieres consultar y, si la conoces, la versión del vehículo."
)
SOCIAL_REPLIES = {
    "hola": GREETING_REPLY,
    "buenas": GREETING_REPLY,
    "buenos días": GREETING_REPLY,
    "buenas tardes": GREETING_REPLY,
    "buenas noches": GREETING_REPLY,
    "adiós": FAREWELL_REPLY,
    "adios": FAREWELL_REPLY,
    "hasta luego": FAREWELL_REPLY,
    "gracias": THANKS_REPLY,
    "muchas gracias": THANKS_REPLY,
    "gracias por tu ayuda": THANKS_REPLY,
    "gracias por la ayuda": THANKS_REPLY,
    "muchas gracias por tu ayuda": THANKS_REPLY,
    "qué puedes hacer": CAPABILITIES_REPLY,
    "que puedes hacer": CAPABILITIES_REPLY,
    "qué sabes hacer": CAPABILITIES_REPLY,
    "que sabes hacer": CAPABILITIES_REPLY,
    "cómo me puedes ayudar": CAPABILITIES_REPLY,
    "como me puedes ayudar": CAPABILITIES_REPLY,
    "en qué me puedes ayudar": CAPABILITIES_REPLY,
    "en que me puedes ayudar": CAPABILITIES_REPLY,
    "cuáles son tus capacidades": CAPABILITIES_REPLY,
    "cuales son tus capacidades": CAPABILITIES_REPLY,
    "qué es averia": CAPABILITIES_REPLY,
    "que es averia": CAPABILITIES_REPLY,
    "qué es avería": CAPABILITIES_REPLY,
    "que es avería": CAPABILITIES_REPLY,
}


def social_reply(content: str) -> str | None:
    normalized = " ".join(content.casefold().split()).strip(" ¡!¿?.,…")
    # Match the entire turn; never swallow a technical question after a greeting.
    if reply := SOCIAL_REPLIES.get(normalized):
        return reply
    without_vocative = re.sub(r"^(?:aver[ií]a[\s,]+)|(?:[\s,]+aver[ií]a)$", "", normalized)
    return SOCIAL_REPLIES.get(without_vocative.strip(" ¡!¿?.,…"))


def technical_history(history: list[dict]) -> list[dict]:
    messages = []
    social_turn = False
    for message in history:
        if message["sender"] == "user":
            social_turn = social_reply(message["content"]) is not None
        if not social_turn:
            messages.append(message)
    return messages


@dataclass(frozen=True)
class SearchTurn:
    question: str
    versions: tuple[str, ...]
    clarification: str | None = None


def _short_detail(history, index, text):
    return (
        index > 0
        and history[index - 1]["sender"] == "assistant"
        and history[index - 1].get("status") == "needs_clarification"
        and len(text.split()) <= 12
        and "?" not in text
        and "¿" not in text
        and not re.match(r"^(?:qu[eé]|cu[aá]l(?:es)?|c[oó]mo|dime|explica)\b", text, re.I)
    )


def _mentioned_vehicle_versions(question):
    for pattern in DOCUMENT_REVISIONS:
        question = pattern.sub("", question)
    vehicle_text = DOCUMENT_VERSION.sub("", question)
    matches = [*TAGGED_VERSION.findall(vehicle_text), *VEHICLE_VERSION.findall(vehicle_text)]
    return tuple(dict.fromkeys(f"V{number}" for number in matches))


def resolve_question(content, history, default_version):
    """Reuse the question behind brief follow-ups, keeping assistant prose out of retrieval."""
    versions = ()
    details = []
    question = ""
    related_question = ""
    turns = [*history, {"sender": "user", "content": content}]
    for index in range(len(turns) - 1, -1, -1):
        turn = turns[index]
        if turn["sender"] != "user":
            continue
        text = turn["content"]
        if match := BARE_VERSION.fullmatch(text):
            versions = versions or (f"V{match[1]}",)
        elif _short_detail(turns, index, text):
            details.append(text)
        elif REFERENTIAL_QUESTION.search(text):
            related_question = related_question or text
        else:
            question = text
            break

    if not question and not related_question:
        return SearchTurn(content, (), "¿Qué quieres consultar sobre tu ThermoDrive?")
    if related_question:
        question = f"{related_question}\nConsulta anterior: {question}" if question else related_question
    if details:
        question += "\nDatos confirmados por el usuario: " + "; ".join(reversed(details))

    mentioned = _mentioned_vehicle_versions(question)
    if versions:
        if mentioned and mentioned != versions:
            question += f"\nVersión del vehículo para esta consulta: {versions[0]}."
    else:
        versions = mentioned
        if (default_version and len(versions) == 1
                and versions[0] in ALL_VERSIONS and versions[0] != default_version):
            return SearchTurn(
                question, (),
                f"El chat está configurado para {default_version}. "
                f"¿Qué versión debo usar para esta consulta: {default_version} o {versions[0]}?",
            )
    if any(version not in ALL_VERSIONS for version in versions):
        return SearchTurn(question, (), "¿Qué versión del vehículo tienes: V1.0, V1.1 o V2.0?")
    return SearchTurn(question, versions or ((default_version,) if default_version else ()))
