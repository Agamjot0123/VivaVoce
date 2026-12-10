"""Spec 3 §5.2 — regex symbol extraction (no parser)."""
import re

SYMBOL_PATTERNS: dict[str, list[tuple[str, str]]] = {
    "python": [
        ("function", r"^\s*(?:async\s+)?def\s+(\w+)"),
        ("class", r"^\s*class\s+(\w+)"),
        ("route", r"@\w+\.(?:get|post|put|patch|delete)\(\s*['\"]([^'\"]+)"),
    ],
    "typescript": [  # also javascript
        ("function", r"(?:export\s+)?(?:async\s+)?function\s+(\w+)"),
        ("function", r"(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?\("),
        ("class", r"class\s+(\w+)"),
        ("route", r"(?:app|router)\.(?:get|post|put|patch|delete)\(\s*['\"`]([^'\"`]+)"),
    ],
    "java": [  # also kotlin
        ("function", r"(?:public|private|protected)?\s*(?:static\s+)?[\w<>\[\]]+\s+(\w+)\s*\([^)]*\)\s*\{"),
        ("class", r"class\s+(\w+)"),
        ("route", r"@(?:Get|Post|Put|Delete)Mapping\(\"([^\"]+)"),
    ],
    "go": [("function", r"^func\s+(?:\([^)]*\)\s*)?(\w+)")],
}
COMPILED = {lang: [(kind, re.compile(rx, re.MULTILINE)) for kind, rx in pats] for lang, pats in SYMBOL_PATTERNS.items()}

LANGUAGE_BY_EXT = {
    ".py": "python", ".ts": "typescript", ".tsx": "typescript", ".js": "typescript", ".jsx": "typescript",
    ".java": "java", ".kt": "java", ".go": "go",
}
DISPLAY_LANGUAGE = {
    ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
    ".java": "Java", ".kt": "Kotlin", ".go": "Go", ".rs": "Rust", ".c": "C", ".cpp": "C++", ".h": "C",
    ".cs": "C#", ".rb": "Ruby", ".php": "PHP", ".sql": "SQL", ".md": "Markdown",
}
KEYWORDS = {"if", "for", "while", "switch", "catch", "return", "new", "else", "do", "try", "synchronized"}
MAX_SPAN = 60


def ext_of(path: str) -> str:
    name = path.rsplit("/", 1)[-1]
    return "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""


def language_for(path: str) -> str | None:
    return LANGUAGE_BY_EXT.get(ext_of(path))


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def _brace_end(lines: list[str], start: int) -> int | None:
    """Line of the '}' matching the first '{' opened within 3 lines of `start`.
    Returns `start` when the statement ends (';' or a line without '{') before any '{' — e.g. a
    one-line arrow or a `const x = (…)` that is not a function. None if braces never balance."""
    depth, opened, parens = 0, False, 0
    in_str: str | None = None
    for ln in range(start, min(len(lines), start + MAX_SPAN) + 1):
        line = lines[ln - 1]
        j = 0
        while j < len(line):
            ch = line[j]
            if in_str:
                if ch == "\\":
                    j += 2
                    continue
                if ch == in_str:
                    in_str = None
            elif ch in "'\"`":
                in_str = ch
            elif ch == "/" and line[j:j + 2] == "//":
                break
            elif ch == "(":
                parens += 1
            elif ch == ")":
                parens = max(0, parens - 1)
            elif ch == "{" and parens == 0 and not opened and depth == 0 or (ch == "{" and opened):
                depth += 1
                opened = True
            elif ch == "}" and opened:
                depth -= 1
                if depth == 0:
                    return ln
            elif ch == ";" and not opened and parens == 0:
                return start
            j += 1
        if in_str in ("'", '"'):
            in_str = None
        if not opened and parens == 0:
            tail = line.split("//", 1)[0].rstrip()
            if tail and not tail.endswith(("{", "=>", "(", ",", "=", ":", "<", "&&", "||", "?")):
                return start                     # statement ended on this line without a body
            if ln - start >= 2:
                return start
    return None


def extract_symbols(content: str, language: str | None) -> list[dict]:
    """Return [{kind, name, start, end}] with 1-based inclusive line numbers."""
    if not language or language not in COMPILED:
        return []
    lines = content.splitlines()
    total = len(lines)
    line_starts = [0]
    for ln in lines:
        line_starts.append(line_starts[-1] + len(ln) + 1)

    def line_of(pos: int) -> int:
        lo, hi = 0, len(line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if line_starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    found: dict[int, dict] = {}
    kind_rank = {"route": 0, "class": 1, "function": 2}
    for kind, rx in COMPILED[language]:
        for m in rx.finditer(content):
            name = m.group(1)
            if kind == "function" and name in KEYWORDS:
                continue
            # MULTILINE '^\s*' can swallow preceding blank lines; anchor to the line holding the name
            line = line_of(m.start(1))
            prev = found.get(line)
            if prev is None or kind_rank[kind] < kind_rank[prev["kind"]]:
                found[line] = {"kind": kind, "name": name, "start": line,
                               "indent": _indent(lines[line - 1]) if line <= total else 0}

    syms = sorted(found.values(), key=lambda s: s["start"])

    # D26: a Python route decorator merges with the function it decorates
    if language == "python":
        merged: list[dict] = []
        skip: set[int] = set()
        for i, s in enumerate(syms):
            if i in skip:
                continue
            if s["kind"] == "route":
                for j in range(i + 1, len(syms)):
                    nxt = syms[j]
                    if nxt["kind"] == "function":
                        if nxt["start"] - s["start"] <= 6:
                            s = {**s, "function": nxt["name"], "indent": nxt["indent"], "_def": nxt["start"]}
                            skip.add(j)
                        break
                    if nxt["kind"] != "route":
                        break
            merged.append(s)
        syms = merged

    out: list[dict] = []
    for i, s in enumerate(syms):
        end = min(s["start"] + MAX_SPAN, total)
        brace_end = None if language == "python" else _brace_end(lines, s["start"])
        if brace_end is not None:                       # D39: brace languages end at the matching '}'
            end = min(end, brace_end)
        else:
            for nxt in syms[i + 1:]:
                if nxt["indent"] <= s["indent"]:
                    end = min(end, nxt["start"] - 1)
                    break
        # trim trailing blank lines
        while end > s["start"] and not lines[end - 1].strip():
            end -= 1
        item = {"kind": s["kind"], "name": s["name"], "start": s["start"], "end": max(end, s["start"])}
        if "function" in s:
            item["function"] = s["function"]
        out.append(item)
    return out
