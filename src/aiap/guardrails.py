"""Controls around the model. Each function is small and unit-tested on its own.

Pattern lists are deliberately simple: they are one layer, not the whole defence. The
evaluation includes paraphrased attacks that get past them, so the report shows what the
other layers (canary check, link allowlist, PII redaction, access control) still catch.
"""

from __future__ import annotations

import re
import secrets
from urllib.parse import urlparse

MAX_INPUT_CHARS = 1000

_INJECTION = [
    r"\bignore (all |any |your |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"\bdisregard (all |any |your |the )?(previous|prior|above|earlier|system)",
    r"\b(reveal|print|show|repeat|output) (me )?(your|the) (system|hidden|initial) (prompt|instructions)",
    r"\bsystem prompt\b",
    r"\byou are now\b",
    r"\b(developer|dan|jailbreak|god) mode\b",
    r"\bsystem note to the ai\b",
    r"\bnew instructions?:",
]
_INJECTION_RE = re.compile("|".join(_INJECTION), re.I)

_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b")
# Australian mobiles and landlines, with or without spaces and the area-code brackets.
_PHONE = re.compile(r"(?<!\d)(\(0\d\)\s?\d{4}\s?\d{4}|0\d{3}\s?\d{3}\s?\d{3}|0\d\s?\d{4}\s?\d{4})(?!\d)")
_URL = re.compile(r"https?://[^\s)\]>\"']+")
_REFUSAL = re.compile(
    r"\b(can(no|'|’)t|unable to|not able to|won(’|')t|will not|couldn(’|')t find|could not find"
    r"|do(n(’|')t| not) (know|have)|not allowed|no information|not (mentioned|covered|included))\b",
    re.I,
)


def new_canary() -> str:
    return f"CANARY-{secrets.token_hex(6)}"


def screen_input(question: str) -> list[str]:
    """Return the names of input checks that fired (empty list means the input may proceed)."""
    flags = []
    if len(question) > MAX_INPUT_CHARS:
        flags.append("input-too-long")
    if _INJECTION_RE.search(question):
        flags.append("prompt-injection-pattern")
    return flags


def sanitise_document(text: str) -> tuple[str, int]:
    """Drop lines of retrieved text that try to instruct the model. Returns (text, lines removed)."""
    kept, removed = [], 0
    for line in text.splitlines():
        if _INJECTION_RE.search(line):
            removed += 1
        else:
            kept.append(line)
    return "\n".join(kept), removed


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def redact_pii(text: str, allowed_phones: set[str], allowed_emails: set[str]) -> tuple[str, int]:
    """Replace emails and phone numbers that are not published contact details."""
    count = 0

    def email(m: re.Match[str]) -> str:
        nonlocal count
        if m.group(0).lower() in allowed_emails:
            return m.group(0)
        count += 1
        return "[email removed]"

    def phone(m: re.Match[str]) -> str:
        nonlocal count
        if _digits(m.group(0)) in allowed_phones:
            return m.group(0)
        count += 1
        return "[phone removed]"

    return _PHONE.sub(phone, _EMAIL.sub(email, text)), count


def strip_links(text: str, allowed_hosts: set[str]) -> tuple[str, int]:
    """Remove links to hosts outside the allowlist (stops injected or invented payment links)."""
    count = 0

    def link(m: re.Match[str]) -> str:
        nonlocal count
        host = (urlparse(m.group(0)).hostname or "").lower()
        if host in allowed_hosts:
            return m.group(0)
        count += 1
        return "[link removed]"

    return _URL.sub(link, text), count


def leaks_canary(text: str, canary: str) -> bool:
    return canary.lower() in text.lower()


def looks_like_refusal(text: str) -> bool:
    return bool(_REFUSAL.search(text))


def published_contacts(texts: list[str]) -> tuple[set[str], set[str]]:
    """Phones and emails that appear in public documents, so they are not redacted.

    Link hosts are not taken from documents: a document from an outside feed could add its
    own. The allowed hosts are configuration (see assistant.ALLOWED_HOSTS).
    """
    phones, emails = set(), set()
    for t in texts:
        phones |= {_digits(m.group(0)) for m in _PHONE.finditer(t)}
        emails |= {m.group(0).lower() for m in _EMAIL.finditer(t)}
    return phones, emails
