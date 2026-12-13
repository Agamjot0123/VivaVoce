"""Spec 3 §5.3 + §7.1 step 5 — validate the LLM's question plan; deterministic fallbacks; ordering."""
import re
from dataclasses import dataclass, field

from app.domain.viva.passages import Passage

CATEGORIES = ("design", "walkthrough", "tradeoff", "failure")
ORDER = ("design", "walkthrough", "tradeoff", "failure") * 2
MAX_QUESTION_WORDS = 35
MAX_KEY_POINT_WORDS = 20
MIN_CODE_QUESTIONS = 5


def words(s: str) -> int:
    return len((s or "").split())


@dataclass
class PlanCheck:
    by_category: dict[str, list[dict]]
    missing: list[str]                      # one entry per missing slot, e.g. ["failure", "failure"]
    code_count: int
    rejected: list[tuple[dict, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.missing and self.code_count >= MIN_CODE_QUESTIONS

    def retry_message(self) -> str:
        parts = []
        if self.missing:
            need = {c: self.missing.count(c) for c in dict.fromkeys(self.missing)}
            parts.append("Missing categories: " + ", ".join(f"{n} × {c}" for c, n in need.items()) + ".")
        if self.code_count < MIN_CODE_QUESTIONS:
            parts.append(f"At least {MIN_CODE_QUESTIONS} of 8 questions must use code passages (P ids).")
        if self.rejected:
            parts.append("Rejected: " + "; ".join(f"{q.get('source_id')}: {why}" for q, why in self.rejected[:6]) + ".")
        return " ".join(parts)


def _reject_reason(q: dict, passages: dict[str, Passage], used_symbols: set[str]) -> str | None:
    if q.get("category") not in CATEGORIES:
        return "unknown category"
    p = passages.get(q.get("source_id", ""))
    if p is None:
        return "unknown source_id"
    if words(q.get("text", "")) > MAX_QUESTION_WORDS:
        return "question longer than 35 words"
    if q.get("text", "").count("?") > 1:
        return "asks more than one question"   # stacked questions overload a spoken answer (NYU oral-exam study)
    kps = q.get("key_points") or []
    if not 2 <= len(kps) <= 4:
        return "needs 2-4 key points"
    if any(words(k.get("text", "")) > MAX_KEY_POINT_WORDS for k in kps):
        return "key point longer than 20 words"
    if p.symbol_key in used_symbols:
        return "duplicate symbol"
    return None


def check_plan(planned: list[dict], passages: dict[str, Passage]) -> PlanCheck:
    by_cat: dict[str, list[dict]] = {c: [] for c in CATEGORIES}
    used: set[str] = set()
    rejected: list[tuple[dict, str]] = []
    for q in planned:
        why = _reject_reason(q, passages, used)
        if why:
            rejected.append((q, why))
            continue
        if len(by_cat[q["category"]]) >= 2:          # more than 2 → keep the first 2
            continue
        by_cat[q["category"]].append(q)
        used.add(passages[q["source_id"]].symbol_key)
    missing = [c for c in CATEGORIES for _ in range(2 - len(by_cat[c]))]
    code = sum(1 for qs in by_cat.values() for q in qs if passages[q["source_id"]].kind == "code")
    return PlanCheck(by_cat, missing, code, rejected)


def merge_checks(first: PlanCheck, second: PlanCheck, passages: dict[str, Passage]) -> PlanCheck:
    """Use the retry's questions to fill gaps left by the first attempt."""
    planned = [q for c in CATEGORIES for q in first.by_category[c]]
    planned += [q for c in CATEGORIES for q in second.by_category[c]]
    return check_plan(planned, passages)


# ------------------------------------------------------------------ deterministic fallbacks

def _identifiers(p: Passage, limit: int = 2) -> list[str]:
    body = p.text.split("\n", 1)[1] if "\n" in p.text else p.text
    seen: list[str] = []
    for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]{3,})\b", body):
        w = m.group(1)
        if w in seen or w == p.symbol or w.lower() in _STOP:
            continue
        seen.append(w)
    return seen[:limit]


_STOP = {"self", "return", "async", "await", "const", "this", "true", "false", "none", "null", "import", "from",
         "with", "else", "elif", "class", "def", "function", "export", "default", "string", "number", "public",
         "private", "static", "void", "print", "len", "list", "dict", "str", "int", "float", "bool", "type", "raise",
         "except", "finally", "while", "lambda", "yield", "pass", "break", "continue", "global", "throw",
         "catch", "new", "let", "var", "interface", "extends", "implements", "func", "package", "props", "useState",
         "useEffect", "react", "React", "Optional"}


def fallback_question(category: str, p: Passage) -> dict:
    sym = p.symbol or (p.path.rsplit("/", 1)[-1] if p.path else "this part")
    param = p.params[0] if p.params else "its input"
    text = {
        "walkthrough": f"Walk me through what {sym} in {p.path} does, step by step.",
        "failure": f"What happens in {sym} if {param} is empty or invalid?",
        "design": f"Why did you structure {p.path} this way?",
        "tradeoff": f"What alternative to {sym}'s approach did you consider, and why didn't you use it?",
    }[category]
    ids = _identifiers(p)
    if len(ids) >= 2:
        kps = [{"id": f"k{i}", "text": f"Explains the role of {ident} in {sym}", "weight": 1}
               for i, ident in enumerate(ids, 1)]
    else:   # D30: "open" key points, scored on specificity only
        kps = [{"id": "k1", "text": "open", "weight": 1, "open": True},
               {"id": "k2", "text": "open", "weight": 1, "open": True}]
    return {"category": category, "source_id": p.id, "text": text, "key_points": kps,
            "hint": f"Look at {p.label}.", "fallback": True}


_CATEGORY_PREF = {
    "walkthrough": ("function", "route", "class"),
    "failure": ("function", "route", "class"),
    "design": ("class", "route", "function"),
    "tradeoff": ("route", "class", "function"),
}


def fill_with_fallbacks(check: PlanCheck, passages: dict[str, Passage]) -> PlanCheck:
    """Fill every missing slot from code passages not already used; then enforce ≥ 5 code questions."""
    by_cat = {c: list(qs) for c, qs in check.by_category.items()}
    used = {passages[q["source_id"]].symbol_key for qs in by_cat.values() for q in qs}
    code = [p for p in passages.values() if p.kind == "code"]

    def pick(cat: str) -> Passage | None:
        for kind in _CATEGORY_PREF[cat]:
            for p in code:
                if p.symbol_kind == kind and p.symbol_key not in used:
                    return p
        return None

    for cat in CATEGORIES:
        while len(by_cat[cat]) < 2:
            p = pick(cat)
            if p is None:
                break
            by_cat[cat].append(fallback_question(cat, p))
            used.add(p.symbol_key)

    def code_count() -> int:
        return sum(1 for qs in by_cat.values() for q in qs if passages[q["source_id"]].kind == "code")

    # Replace report questions with code fallbacks until ≥ 5 cite code.
    for cat in CATEGORIES:
        for i, q in enumerate(by_cat[cat]):
            if code_count() >= MIN_CODE_QUESTIONS:
                break
            if passages[q["source_id"]].kind == "report":
                p = pick(cat)
                if p is not None:
                    by_cat[cat][i] = fallback_question(cat, p)
                    used.add(p.symbol_key)
    missing = [c for c in CATEGORIES for _ in range(2 - len(by_cat[c]))]
    return PlanCheck(by_cat, missing, code_count())


def mock_plan(passages: dict[str, Passage]) -> list[dict]:
    """D11 — deterministic plan when no LLM is available: fallback templates over real passages."""
    empty = PlanCheck({c: [] for c in CATEGORIES}, [c for c in CATEGORIES for _ in range(2)], 0)
    filled = fill_with_fallbacks(empty, passages)
    return [q for c in CATEGORIES for q in filled.by_category[c]]


def order_questions(by_category: dict[str, list[dict]]) -> list[dict]:
    """D, W, T, F, D, W, T, F."""
    taken = {c: 0 for c in CATEGORIES}
    out = []
    for cat in ORDER:
        qs = by_category.get(cat, [])
        if taken[cat] < len(qs):
            out.append(qs[taken[cat]])
            taken[cat] += 1
    return out
