"""Stretch S4 — code pointer: which identifiers in the cited code did the student actually name?

Speech-to-text writes `assign_token` as "assign token" and `EventSource` as "event source" or "EventSource",
so identifiers are compared as word sequences, spaced or joined. Only compound names (snake_case or camelCase) count: a single word like "token" or
"return" would match almost any answer and point at nothing.
"""
import re

_IDENT = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")


def _words(ident: str) -> list[str]:
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", ident.replace("_", " "))
    return [w.lower() for w in spaced.split() if w]


def _normalise(text: str) -> str:
    return " " + " ".join(re.findall(r"[a-z0-9]+", text.lower())) + " "


def mentioned(code: str, start: int, transcripts: list[str]) -> tuple[list[str], list[int]]:
    """Return (identifiers named in the answers, in order of first appearance in the code; their line numbers)."""
    spoken = "".join(_normalise(t) for t in transcripts if t)
    if not spoken.strip():
        return [], []
    names: list[str] = []
    lines: set[int] = set()
    for i, line in enumerate(code.split("\n")):
        for ident in _IDENT.findall(line):
            words = _words(ident)
            if len(words) < 2 or (f" {' '.join(words)} " not in spoken and f" {''.join(words)} " not in spoken):
                continue
            lines.add(start + i)
            if ident not in names:
                names.append(ident)
    return names, sorted(lines)
