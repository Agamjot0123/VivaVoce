"""Spec 3 §5.1 — repository ingestion from GitHub (with an offline snapshot cache)."""
import asyncio
import json
import re
from dataclasses import dataclass
from pathlib import Path

import httpx

from app import http
from app.config import settings
from app.domain.viva.symbols import DISPLAY_LANGUAGE, ext_of, extract_symbols, language_for
from app.errors import InvalidInput, RepoNotFound, RepoRateLimited

URL_RE = re.compile(r"^https://github\.com/[\w.-]+/[\w.-]+/?$")
_PARSE_RE = re.compile(r"^https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")

INCLUDE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".kt", ".go", ".rs", ".c", ".cpp", ".h", ".cs",
               ".rb", ".php", ".sql", ".md"}
CODE_EXT = INCLUDE_EXT - {".md"}
EXCLUDE_DIRS = {"node_modules", "dist", "build", "out", "vendor", "venv", ".venv", ".next", "coverage",
                "__pycache__", "migrations"}
LOCK_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "pipfile.lock", "cargo.lock",
              "go.sum", "composer.lock", "gemfile.lock", "uv.lock"}
ENTRY_NAMES = {"main", "app", "index", "server", "manage", "wsgi", "asgi"}
SRC_DIRS = {"src", "app", "lib", "api", "backend", "server", "services", "routes", "controllers", "models",
            "components", "pages"}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "e2e"}

MAX_FILE_BYTES = 60 * 1024
MAX_FILES = 40
MAX_TOTAL_BYTES = 300 * 1024
CANDIDATE_CEILING = 150          # D25
GITHUB_API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"


def parse_repo_url(url: str) -> tuple[str, str]:
    url = (url or "").strip()
    m = _PARSE_RE.match(url)
    if not URL_RE.match(url) or not m:
        raise InvalidInput("Enter a URL like https://github.com/owner/repo")
    return m.group(1), m.group(2)


def is_candidate(path: str, size: int | None = None) -> bool:
    parts = path.split("/")
    name = parts[-1]
    if any(p in EXCLUDE_DIRS for p in parts[:-1]):
        return False
    if name.lower() in LOCK_FILES or name.lower().endswith(".lock") or name.endswith(".min.js"):
        return False
    if ext_of(path) not in INCLUDE_EXT:
        return False
    return not (size is not None and size > MAX_FILE_BYTES)


def is_generated(content: str) -> bool:
    first = content.split("\n", 1)[0]
    return "generated" in first.lower()


def is_test(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1].lower()
    return (any(p.lower() in TEST_DIRS for p in parts[:-1]) or name.startswith("test_")
            or re.search(r"(_test\.\w+|\.test\.\w+|\.spec\.\w+)$", name) is not None)


def priority(path: str) -> int:
    parts = path.split("/")
    name = parts[-1]
    ext = ext_of(path)
    stem = name.rsplit(".", 1)[0].lower()
    if len(parts) == 1 and name.lower() == "readme.md":
        return 0
    if ext in CODE_EXT and stem in ENTRY_NAMES and len(parts) <= 2:
        return 1
    if ext == ".md":
        return 5
    if is_test(path):
        return 4
    if any(p.lower() in SRC_DIRS for p in parts[:-1]):
        return 2
    return 3


@dataclass
class FileInfo:
    path: str
    content: str
    priority: int
    symbols: list[dict]

    @property
    def bytes(self) -> int:
        return len(self.content.encode())


def build_file(path: str, content: str) -> FileInfo:
    return FileInfo(path=path, content=content, priority=priority(path),
                    symbols=extract_symbols(content, language_for(path)))


def select_files(files: list[FileInfo]) -> list[FileInfo]:
    """Priority, then more symbols, then larger; stop at 40 files or 300 KB."""
    ordered = sorted(files, key=lambda f: (f.priority, -len(f.symbols), -f.bytes, f.path))
    chosen: list[FileInfo] = []
    total = 0
    for f in ordered:
        if len(chosen) >= MAX_FILES or total + f.bytes > MAX_TOTAL_BYTES:
            break
        chosen.append(f)
        total += f.bytes
    return chosen


def file_record(f: FileInfo) -> dict:
    return {"path": f.path, "language": DISPLAY_LANGUAGE.get(ext_of(f.path)), "bytes": f.bytes,
            "line_count": len(f.content.splitlines()), "content": f.content, "symbols": f.symbols,
            "priority": f.priority}


# ---------------------------------------------------------------- cache

def cache_path(owner: str, name: str, sha: str) -> Path:
    return settings.github_cache_dir / f"{owner}__{name}__{sha}.json"


def find_cached(owner: str, name: str) -> dict | None:
    d = settings.github_cache_dir
    if not d.exists():
        return None
    hits = sorted(d.glob(f"{owner}__{name}__*.json"))
    if not hits:
        hits = [p for p in d.glob("*.json") if p.name.lower().startswith(f"{owner}__{name}__".lower())]
    return json.loads(hits[-1].read_text()) if hits else None


def write_cache(snap: dict) -> None:
    p = cache_path(snap["owner"], snap["name"], snap["commit_sha"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(snap, indent=1))


def cached_repo_list() -> list[dict]:
    d = settings.github_cache_dir
    if not d.exists():
        return []
    out = []
    for p in sorted(d.glob("*.json")):
        s = json.loads(p.read_text())
        out.append({"owner": s["owner"], "name": s["name"], "description": s.get("description"),
                    "url": f"https://github.com/{s['owner']}/{s['name']}"})
    return out


# ---------------------------------------------------------------- GitHub

def _headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
         "User-Agent": "vivavoce"}
    if settings.github_token:
        h["Authorization"] = f"Bearer {settings.github_token}"
    return h


def _raise_for(r: httpx.Response) -> None:
    if r.status_code == 404:
        raise RepoNotFound("We couldn't open that repository. Is it public?")
    if r.status_code in (403, 429):
        raise RepoRateLimited("GitHub is busy, try again in a few minutes")
    r.raise_for_status()


async def _get(client: httpx.AsyncClient, path: str, **params) -> httpx.Response:
    r = await client.get(f"{GITHUB_API}{path}", params=params or None, headers=_headers())
    _raise_for(r)
    return r


async def preview(url: str) -> dict:
    owner, name = parse_repo_url(url)
    cached = find_cached(owner, name)
    if cached:
        return {k: cached.get(k) for k in ("owner", "name", "description", "stars", "default_branch", "languages")}
    try:
        c = http.client(timeout=10)
        repo, langs = (r.json() for r in await asyncio.gather(
            _get(c, f"/repos/{owner}/{name}"), _get(c, f"/repos/{owner}/{name}/languages")))
    except httpx.HTTPError as e:
        raise RepoRateLimited("Couldn't reach GitHub") from e
    return {"owner": repo["owner"]["login"], "name": repo["name"], "description": repo.get("description"),
            "stars": repo.get("stargazers_count"), "default_branch": repo["default_branch"], "languages": langs}


async def fetch_snapshot(url: str, on_progress=None) -> tuple[dict, list[str]]:
    """Return (snapshot dict incl. files, warnings). Uses the cache file if present (§7.1 step 1)."""
    owner, name = parse_repo_url(url)
    cached = find_cached(owner, name)
    if cached:
        return cached, []
    warnings: list[str] = []
    try:
        c = http.client(timeout=20, follow_redirects=True)
        repo = (await _get(c, f"/repos/{owner}/{name}")).json()
        if repo.get("private"):
            raise RepoNotFound("We couldn't open that repository. Is it public?")
        branch = repo["default_branch"]
        sha = (await _get(c, f"/repos/{owner}/{name}/commits/{branch}")).json()["sha"]
        tree, langs, commits = (r.json() for r in await asyncio.gather(     # independent: fetch together
            _get(c, f"/repos/{owner}/{name}/git/trees/{sha}", recursive=1),
            _get(c, f"/repos/{owner}/{name}/languages"),
            _get(c, f"/repos/{owner}/{name}/commits", per_page=100)))
        counts: dict[str, int] = {}
        for cm in commits:
            login = (cm.get("author") or {}).get("login") or (cm.get("commit", {}).get("author") or {}).get("name")
            if login:
                counts[login] = counts.get(login, 0) + 1
        contributors = [{"login": k, "commits": v} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])]

        blobs = [t for t in tree.get("tree", []) if t.get("type") == "blob" and is_candidate(t["path"], t.get("size"))]
        blobs.sort(key=lambda t: (priority(t["path"]), t["path"]))
        blobs = blobs[:CANDIDATE_CEILING]
        if on_progress:
            await on_progress(len(blobs))
        sem = asyncio.Semaphore(8)

        async def fetch(t):
            async with sem:
                try:
                    r = await c.get(f"{RAW}/{owner}/{name}/{sha}/{t['path']}")
                    r.raise_for_status()
                    return t["path"], r.text
                except httpx.HTTPError:
                    warnings.append(f"Skipped {t['path']} (could not fetch)")
                    return t["path"], None

        fetched = await asyncio.gather(*(fetch(t) for t in blobs))
    except httpx.HTTPError as e:
        raise RepoRateLimited("Couldn't reach GitHub") from e

    def build_all() -> list[FileInfo]:          # regex symbol extraction over up to CANDIDATE_CEILING files
        return [build_file(p, txt) for p, txt in fetched if txt is not None and not is_generated(txt)
                and len(txt.encode()) <= MAX_FILE_BYTES]

    infos = await asyncio.to_thread(build_all)             # CPU-bound: keep the event loop free
    chosen = select_files(infos)
    snap = {"owner": repo["owner"]["login"], "name": repo["name"], "default_branch": branch, "commit_sha": sha,
            "description": repo.get("description"), "stars": repo.get("stargazers_count"), "languages": langs,
            "commit_count": len(commits), "contributors": contributors,
            "files": [file_record(f) for f in chosen]}
    write_cache(snap)
    return snap, warnings


def snapshot_from_local_dir(root: Path, owner: str, name: str, sha: str, *, description: str = "",
                            languages: dict | None = None, contributors: list | None = None,
                            commit_count: int | None = None, default_branch: str = "main") -> dict:
    """Build a snapshot from a local checkout (used for the bundled sample project, D34)."""
    infos = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if not is_candidate(rel, p.stat().st_size):
            continue
        txt = p.read_text(errors="replace")
        if is_generated(txt):
            continue
        infos.append(build_file(rel, txt))
    chosen = select_files(infos)
    if languages is None:
        languages = {}
        for f in chosen:
            lang = DISPLAY_LANGUAGE.get(ext_of(f.path))
            if lang and lang != "Markdown":
                languages[lang] = languages.get(lang, 0) + f.bytes
    return {"owner": owner, "name": name, "default_branch": default_branch, "commit_sha": sha,
            "description": description, "stars": 0, "languages": languages,
            "commit_count": commit_count, "contributors": contributors or [],
            "files": [file_record(f) for f in chosen]}
