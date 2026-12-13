"""Spec 3 §5.4 steps 2–4 and §6.3 guards — code-side checks on answers and assessments."""
import re

from rapidfuzz import fuzz

NO_ANSWER_MIN_WORDS = 8
NO_ANSWER_MIN_MS = 5_000
QUOTE_MIN_WORDS = 4
QUOTE_MIN_RATIO = 85


def word_count(text: str | None) -> int:
    return len((text or "").split())


def is_no_answer(transcript: str | None, duration_ms: int | None, typed: bool) -> bool:
    if word_count(transcript) < NO_ANSWER_MIN_WORDS:
        return True
    return not typed and duration_ms is not None and duration_ms < NO_ANSWER_MIN_MS


def verify_quote(quote: str | None, transcript: str | None) -> bool:
    if not quote or not transcript or word_count(quote) < QUOTE_MIN_WORDS:
        return False
    return fuzz.partial_ratio(quote.lower(), transcript.lower()) >= QUOTE_MIN_RATIO


def build_covered(key_points: list[dict], judgements: list[dict], transcript: str) -> list[dict]:
    """[{key_point_id, text, covered, quote, quote_verified}] — a point counts only with a verified quote."""
    by_id = {j.get("key_point_id"): j for j in judgements}
    out = []
    for kp in key_points:
        j = by_id.get(kp["id"], {})
        quote = (j.get("quote") or "").strip() or None
        claimed = bool(j.get("covered"))
        verified = claimed and verify_quote(quote, transcript)
        out.append({"key_point_id": kp["id"], "text": kp["text"], "covered": verified,
                    "quote": quote if verified else None, "quote_verified": verified})
    return out


def apply_guards(classification: str, follow_up: str | None, feedback: str | None) -> tuple[str, str | None]:
    """follow_up only for vague; 'wrong' needs feedback naming the contradiction (≥ 5 words), else vague."""
    if classification == "wrong" and word_count(feedback) < 5:
        classification = "vague"
    if classification != "vague":
        follow_up = None
    elif follow_up is not None and not follow_up.strip():
        follow_up = None
    elif follow_up is not None and follow_up.count("?") > 1:
        follow_up = follow_up[: follow_up.index("?") + 1]   # one question per turn
    return classification, follow_up


# ------------------------------------------------------------------ D11 heuristic assessor (no LLM)

_STOP = {"the", "a", "an", "is", "are", "of", "to", "in", "and", "or", "it", "that", "this", "for", "on", "with",
         "be", "as", "by", "we", "i", "its", "explains", "role", "mentions", "what", "how", "why", "does"}


def _content_words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9_]+", s.lower()) if w not in _STOP and len(w) > 2}


def _sentences(t: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|,\s+(?:and|but|so)\s+", t.strip())
    return [p.strip() for p in parts if p.strip()]


def heuristic_assess(key_points: list[dict], transcript: str, passage: str = "") -> dict:
    """Keyword-overlap judge returning real transcript quotes. Deterministic; used only by the mock provider."""
    sents = _sentences(transcript)
    points = []
    for kp in key_points:
        if kp.get("open"):
            points.append({"key_point_id": kp["id"], "covered": False, "quote": None})
            continue
        target = _content_words(kp["text"])
        best, best_score = None, 0.0
        for s in sents:
            overlap = len(target & _content_words(s)) / max(1, len(target))
            if overlap > best_score:
                best, best_score = s, overlap
        covered = best is not None and best_score >= 0.5
        quote = " ".join(best.split()[:25]) if covered else None
        points.append({"key_point_id": kp["id"], "covered": covered, "quote": quote})
    n_cov = sum(p["covered"] for p in points)
    if key_points and all(k.get("open") for k in key_points):
        # open key points: judge specificity by code identifiers (snake_case / camelCase) the student named
        idents = {w.lower() for w in re.findall(r"\b[A-Za-z]+(?:_[A-Za-z0-9]+)+\b|\b[a-z]+[A-Z]\w*\b", passage)}
        said = {w.lower().replace(" ", "_") for w in re.findall(r"[A-Za-z_]+(?: [A-Za-z_]+)?", transcript)}
        said |= set(re.findall(r"[a-z0-9_]+", transcript.lower()))
        cls = "specific" if len(idents & said) >= 2 else "vague"
    else:
        cls = "specific" if n_cov >= max(1, (len(key_points) + 1) // 2) else "vague"
    first_missing = next((kp for kp, p in zip(key_points, points, strict=False) if not p["covered"]), None)
    follow = None
    if cls == "vague":
        said = " ".join(transcript.split()[:6])
        topic = first_missing["text"] if first_missing and not first_missing.get("open") else "the specific code"
        follow = f'You said "{said}…" — can you be concrete about this: {topic.rstrip(".")}?'
    feedback = ("Good, concrete answer that refers to the actual code." if cls == "specific"
                else "Your answer stayed general; name the specific functions and behaviour involved.")
    return {"classification": cls, "points": points, "follow_up_question": follow, "feedback": feedback}
