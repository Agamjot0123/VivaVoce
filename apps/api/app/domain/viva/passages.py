"""Spec 3 §5.3, §6.1, §6.5 — candidate passages, report sections, injection guard, prompt formatting."""
import re
from collections import Counter
from dataclasses import dataclass, field, replace

INJECTION_RE = re.compile(r"(?i)(ignore (all|previous) instructions|you are now|system prompt)")
NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+([A-Z][^\n]{1,80})$")
CODE_MIN_LINES, CODE_MAX_LINES = 8, 80
REPORT_MIN_WORDS, REPORT_MAX_WORDS = 80, 600
MAX_CODE, MAX_REPORT, MAX_PER_FILE = 30, 10, 3
KIND_RANK = {"route": 0, "class": 1, "function": 2}
SMALL_WORDS = {"a", "an", "and", "the", "of", "in", "on", "for", "to", "with", "vs", "or", "at", "by"}


@dataclass
class Passage:
    id: str
    kind: str                     # code | report
    text: str                     # raw passage text (lines for code)
    path: str | None = None
    start: int | None = None
    end: int | None = None
    symbol: str | None = None
    symbol_kind: str | None = None
    page: int | None = None
    title: str | None = None
    params: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        if self.kind == "code":
            return f"{self.path} · L{self.start}–{self.end}"
        return f"Report · p.{self.page}"

    @property
    def symbol_key(self) -> str:
        return f"{self.path}::{self.symbol}" if self.kind == "code" else f"report::{self.id}"


# ------------------------------------------------------------------ injection guard

def strip_injection(text: str) -> tuple[str, int]:
    kept, removed = [], 0
    for line in text.split("\n"):
        if INJECTION_RE.search(line):
            removed += 1
            continue
        kept.append(line)
    return "\n".join(kept), removed


# ------------------------------------------------------------------ code passages

def _params(def_line: str) -> list[str]:
    m = re.search(r"\(([^)]*)\)", def_line)
    if not m:
        return []
    out = []
    for raw in m.group(1).split(","):
        p = raw.strip()
        if not p:
            continue
        p = re.split(r"[:=]", p, maxsplit=1)[0].strip().lstrip("*&").strip()
        p = p.split()[-1] if p.split() else p        # Java/Go: "String name" / "name string"
        if p in {"self", "cls", "this"} or not re.match(r"^\w+$", p):
            continue
        out.append(p)
    return out


def code_candidates(files: list[dict]) -> list[Passage]:
    """files: repo_files-like dicts (path, content, symbols, priority)."""
    pool: list[tuple[tuple, dict, dict]] = []
    for f in files:
        if f["priority"] > 3:
            continue
        for s in f.get("symbols") or []:
            n = s["end"] - s["start"] + 1
            if CODE_MIN_LINES <= n <= CODE_MAX_LINES:
                pool.append(((KIND_RANK.get(s["kind"], 3), -n, f["path"], s["start"]), f, s))
    pool.sort(key=lambda t: t[0])
    per_file: dict[str, int] = {}
    chosen: list[tuple[dict, dict]] = []
    for _, f, s in pool:
        if per_file.get(f["path"], 0) >= MAX_PER_FILE:
            continue
        per_file[f["path"]] = per_file.get(f["path"], 0) + 1
        chosen.append((f, s))
        if len(chosen) >= MAX_CODE:
            break
    out = []
    for i, (f, s) in enumerate(chosen, 1):
        lines = f["content"].splitlines()
        body = "\n".join(lines[s["start"] - 1:s["end"]])
        span = lines[s["start"] - 1:s["end"]]
        def_line = "" if s["kind"] == "class" else next(
            (ln for ln in span if re.search(r"\b(def|function|func)\b", ln)),
            next((ln for ln in span if re.search(r"=\s*(?:async\s*)?\(", ln)), ""))
        out.append(Passage(id=f"P{i:02d}", kind="code", text=body, path=f["path"], start=s["start"], end=s["end"],
                           symbol=s.get("function") or s["name"] if s["kind"] == "route" else s["name"],
                           symbol_kind=s["kind"], params=_params(def_line)))
    return out


# ------------------------------------------------------------------ report sections

def _is_title_case_heading(line: str) -> bool:
    words = line.split()
    if not (1 <= len(words) <= 8) or line.endswith((".", ",", ":", ";")):
        return False
    if not re.match(r"^[A-Z]", line) or re.search(r"[|=<>{}]", line):
        return False
    caps = [w for w in words if w.lower() not in SMALL_WORDS]
    return bool(caps) and all(w[0].isupper() or w[0].isdigit() for w in caps)


def detect_sections(pages: list[str]) -> list[dict]:
    """pages: text per page (1-based by index+1). Returns [{title, page, text}]."""
    sections: list[dict] = []
    current: dict | None = None
    prev_closed = True          # a title-case heading must follow a finished sentence (not a wrapped line)
    for pno, text in enumerate(pages, 1):
        prev_closed = True
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                prev_closed = True
                continue
            m = NUMBERED_HEADING_RE.match(line)
            if (m and len(line.split()) <= 10) or (prev_closed and _is_title_case_heading(line)):
                current = {"title": line, "page": pno, "text": ""}
                sections.append(current)
                prev_closed = True
                continue
            prev_closed = line.endswith((".", "!", "?", ":"))
            if current is None:
                current = {"title": "Introduction", "page": pno, "text": ""}
                sections.append(current)
            current["text"] += line + "\n"
    return sections


def report_candidates(sections: list[dict]) -> list[Passage]:
    out = []
    for s in sections:
        n = len(s["text"].split())
        if REPORT_MIN_WORDS <= n <= REPORT_MAX_WORDS:
            out.append(s)
        if len(out) >= MAX_REPORT:
            break
    return [Passage(id=f"R{i:02d}", kind="report", text=s["text"].strip(), page=s["page"], title=s["title"])
            for i, s in enumerate(out, 1)]


# ------------------------------------------------------------------ formatting for the model

def format_passage(p: Passage) -> str:
    if p.kind == "code":
        body = "\n".join(f"{p.start + i} | {ln}" for i, ln in enumerate(p.text.split("\n")))
        return (f'<passage id="{p.id}" kind="code" path="{p.path}" lines="{p.start}-{p.end}" '
                f'symbol="{p.symbol}">\n{body}\n</passage>')
    return f'<passage id="{p.id}" kind="report" page="{p.page}" title="{p.title}">\n{p.text}\n</passage>'


def format_passages(ps: list[Passage]) -> str:
    return "\n\n".join(format_passage(p) for p in ps)


def compact_passages(ps: list[Passage], max_chars: int, max_lines: int = 25) -> str:
    """A smaller prompt for providers with a low request-size limit (Groq free tier): code first, then report,
    each cut to max_lines, until max_chars."""
    code, report = [p for p in ps if p.kind == "code"], [p for p in ps if p.kind == "report"]
    out, total = [], 0
    for p in code[:8] + report[:2] + code[8:]:
        lines = p.text.split("\n")[:max_lines]
        short = format_passage(replace(p, text="\n".join(lines), end=p.start + len(lines) - 1 if p.start else p.end))
        if total + len(short) > max_chars:
            continue
        out.append(short)
        total += len(short)
    return "\n\n".join(out)


def project_map(snapshot: dict, files: list[dict]) -> str:
    readme = next((f["content"] for f in files if f["path"].lower() == "readme.md"), "")
    readme_head = "\n".join(readme.splitlines()[:60])
    routes = [f'{s["name"]} ({f["path"]})' for f in files for s in f.get("symbols") or [] if s["kind"] == "route"]
    langs = ", ".join(snapshot.get("languages", {}).keys())
    return (f"Repository: {snapshot['owner']}/{snapshot['name']}\nLanguages: {langs}\n"
            f"Files read:\n" + "\n".join(f"- {f['path']}" for f in files) +
            ("\nRoutes found:\n" + "\n".join(f"- {r}" for r in routes) if routes else "") +
            (f"\nREADME (first 60 lines):\n{readme_head}" if readme_head else ""))


def top_identifiers(files: list[dict], limit: int = 30) -> list[str]:
    """Identifiers to prime Whisper: symbol names ranked by how often they appear across files."""
    names: list[str] = []
    for f in files:
        for s in f.get("symbols") or []:
            for n in (s.get("function"), s["name"]):
                if n and re.match(r"^\w+$", n) and len(n) > 2 and n not in names:
                    names.append(n)
    counts = Counter(re.findall(r"\w+", "\n".join(f["content"] for f in files)))   # one pass, not one regex per name
    names.sort(key=lambda n: -counts[n])
    return names[:limit]
