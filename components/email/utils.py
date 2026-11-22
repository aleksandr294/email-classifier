import typing
import unicodedata

from components.email.constants import MAX_EMAIL_BODY_CHARS, PROMPT_HEADERS
from components.email.schemas import ParsedEmailSchema

_KEEP_CONTROL = {"\n", "\t"}


def sanitize_text(text: str) -> str:
    """Normalize text before it reaches the LLM.

    - NFKC folds fullwidth / compatibility look-alikes ("ｉｇｎｏｒｅ" -> "ignore")
    - drops invisible and direction-control characters (zero-width, bidi overrides, tags, ...)
      that are used to hide or split instruction keywords
    """
    text = unicodedata.normalize("NFKC", text)
    return "".join(
        ch for ch in text if ch in _KEEP_CONTROL or unicodedata.category(ch) not in {"Cf", "Cc", "Co", "Cs", "Cn"}
    )


def sanitize_text_tree(value: typing.Any) -> typing.Any:
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, dict):
        return {sanitize_text(str(k)): sanitize_text_tree(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_text_tree(v) for v in value]
    return value


def build_email_payload(parsed: ParsedEmailSchema) -> dict[str, typing.Any]:
    """The exact data (after sanitizing) the classifier shows to the LLM; also used for benchmark exports."""
    headers = {name: parsed.headers[name] for name in PROMPT_HEADERS if name in parsed.headers}
    body = parsed.body_plain or parsed.body_html or ""
    payload = {
        "from": parsed.sender,
        "to": parsed.recipients,
        "date": parsed.date,
        "subject": parsed.subject,
        "headers": headers,
        "body_format": "text" if parsed.body_plain else ("html" if parsed.body_html else None),
        "body": body[:MAX_EMAIL_BODY_CHARS],
    }
    return typing.cast(dict[str, typing.Any], sanitize_text_tree(payload))
