"""
Daily dog facts (D-020): ~365+ general dog facts for daily rotation, each grounded in a trusted page.

    python -m kyd_ml.dog_facts fetch    # download + extract the pages in ml/dog_facts/pages.txt (cached, 2 s apart)
    python -m kyd_ml.dog_facts check    # validate every file in ml/dog_facts/facts/ (any file name; {"facts": [...]})
    python -m kyd_ml.dog_facts build    # validate + write assets/data/dog_facts.json (verified facts only)
    python -m kyd_ml.dog_facts stats    # counts per topic / source

Like the food guide (D-015) every fact carries an `evidence` quote copied word for word from its source page;
`check` finds that quote in the cached page text, so a fact can't drift from what the page says. The fact text
itself is in our own words (no 8-word run copied from the page). The evidence is an audit trail, not shipped.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

from .taxonomy import REPO

ROOT = REPO / "ml" / "dog_facts"
FACTS_DIR = ROOT / "facts"
PAGES = ROOT / "pages.txt"
CACHE = REPO / "ml" / "data" / "dog_facts"
BREED_TRUSTED = REPO / "ml" / "breed_facts" / "trusted_sources.json"
FOOD_SOURCES_TS = REPO / "lib" / "data" / "foodSources.ts"
OUT = REPO / "assets" / "data" / "dog_facts.json"

UA = "KnowYourDogFactsBuilder/0.1 (dog facts with citations; low request rate)"
DELAY_S = 2.0
# robots.txt Crawl-delay per host (seconds); the fetcher waits max(DELAY_S, this) before each request to that host
CRAWL_DELAY = {"www.aspca.org": 10.0}
TOPICS = ("senses", "body", "behavior", "communication", "mind", "puppies", "history", "health", "care")
STATUSES = ("draft", "verified")
TEXT_MIN, TEXT_MAX = 40, 220
EVIDENCE_MIN, EVIDENCE_MAX = 25, 500
COPY_N = 8  # a fact may not share an 8-word run with its page
DUP_JACCARD = 0.45  # word-set overlap (stop words removed) that counts as the same fact
ID_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")


# ------------------------------------------------------------------------------------------------ sources
def trusted_domains() -> list[str]:
    breed = json.loads(BREED_TRUSTED.read_text(encoding="utf-8"))["domains"]
    block = re.search(r"TRUSTED_FOOD_DOMAINS[^{]*\{(.*?)\};", FOOD_SOURCES_TS.read_text(encoding="utf-8"), re.S)
    food = re.findall(r"'([a-z0-9.-]+)'\s*:", block.group(1)) if block else []
    return sorted(set(breed) | set(food))


def is_trusted(url: str, domains: list[str]) -> bool:
    m = re.match(r"https://([^/?#]+)", url or "", re.I)
    host = m.group(1).lower() if m else ""
    return bool(host) and any(host == d or host.endswith("." + d) for d in domains)


def slug(url: str) -> str:
    """Cache file name for a page URL: host + path, filesystem-safe."""
    s = re.sub(r"^https?://", "", url.strip()).rstrip("/")
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:180]


def _blocks(fragment: str) -> list[str]:
    out = []
    for m in re.finditer(r"(?is)<(p|li|h2|h3|h4|blockquote)\b[^>]*>(.*?)</\1>", fragment):
        t = re.sub(r"<[^>]+>", " ", m.group(2))
        t = re.sub(r"\s+", " ", html.unescape(t)).strip()
        if t:
            out.append(t)
    return out


def extract(page: str) -> tuple[str, str]:
    """(title, article text) from an HTML page. AKC: div.article-body; elsewhere: every paragraph."""
    page = re.sub(r"(?is)<(script|style|svg|noscript)[^>]*>.*?</\1>", " ", page)
    m = re.search(r'(?is)<meta\s+property="og:title"\s+content="([^"]*)"', page) or \
        re.search(r"(?is)<title[^>]*>(.*?)</title>", page)
    title = re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""
    title = re.sub(r"[\u200b-\u200d\ufeff]", "", title)
    start = page.find('class="article-body"')
    if start >= 0:
        end = len(page)
        for marker in ('class="related-content', 'class="article-footer', 'class="sidebar'):
            i = page.find(marker, start)
            if 0 <= i < end:
                end = i
        body = page[start:end]
    else:
        main = re.search(r"(?is)<main\b[^>]*>(.*?)</main>", page)
        body = main.group(1) if main else page
    text = "\n".join(_blocks(body))
    return title, re.sub(r"[\u200b-\u200d\ufeff]", "", text)


def page_entries(pages: Path = PAGES) -> list[tuple[str, str | None]]:
    """(url, title override) per reading-list line; a line may be `URL | Title` (used for PDFs)."""
    if not pages.exists():
        return []
    out = []
    for ln in pages.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        url, _, title = (part.strip() for part in ln.partition(" | "))
        out.append((url, title or None))
    return out


def page_urls(pages: Path = PAGES) -> list[str]:
    return [u for u, _ in page_entries(pages)]


def extract_pdf(data: bytes) -> str:
    """Plain text of a PDF; joins hyphenated line breaks and wrapped lines so quotes can be matched."""
    import io

    from pypdf import PdfReader

    text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"(?<![.!?:])\n(?=[a-z(])", " ", text)
    return re.sub(r"[ \t]+", " ", text)


def cached(url: str, cache: Path = CACHE) -> dict | None:
    p = cache / (slug(url) + ".json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def run_fetch(refresh: bool = False, pages: Path = PAGES, cache: Path = CACHE,
              domains: list[str] | None = None) -> int:
    """Download + extract every trusted page in a reading list into `cache` (shared by other datasets)."""
    import requests

    domains = domains if domains is not None else trusted_domains()
    last, fetched, failed = 0.0, 0, 0
    for url, title_override in page_entries(pages):
        if not is_trusted(url, domains):
            print(f"  skip (not a trusted domain): {url}")
            continue
        if cached(url, cache) and not refresh:
            continue
        host = re.sub(r"^https?://([^/]+).*", r"\1", url).lower()
        wait = max(DELAY_S, CRAWL_DELAY.get(host, 0.0)) - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
            last = time.time()
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001 - report and continue
            print(f"  failed: {url}: {e}")
            failed += 1
            continue
        if url.lower().endswith(".pdf") or "pdf" in r.headers.get("content-type", ""):
            title, text = (title_override or url.rsplit("/", 1)[-1]), extract_pdf(r.content)
        else:
            title, text = extract(r.content.decode(r.encoding or "utf-8", errors="replace"))
            title = title_override or title
        cache.mkdir(parents=True, exist_ok=True)
        (cache / (slug(url) + ".json")).write_text(
            json.dumps({"url": url, "title": title, "text": text}, ensure_ascii=False, indent=1), encoding="utf-8")
        fetched += 1
        print(f"  {len(text):6d} chars  {title[:70]}")
    print(f"fetched {fetched}, failed {failed}, cached {len(list(cache.glob('*.json'))) if cache.exists() else 0}")
    return 1 if failed else 0


# ------------------------------------------------------------------------------------------------ validation
def norm(s: str) -> str:
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", norm(s))


def ngrams(s: str, n: int = COPY_N) -> set[str]:
    w = words(s)
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def load_all(directory: Path = FACTS_DIR) -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(directory.glob("*.json"))]


def validate_fact(f: dict, domains: list[str], page: dict | None) -> tuple[list[str], list[str]]:
    """(errors, blockers). Blockers only stop a fact from being verified."""
    errs, blockers = [], []
    fid = f.get("id", "")
    if not ID_RE.match(fid or ""):
        errs.append(f"bad id {fid!r}")
    if f.get("status") not in STATUSES:
        errs.append(f"status must be one of {STATUSES}")
    text = f.get("text", "")
    if not (TEXT_MIN <= len(text) <= TEXT_MAX):
        errs.append(f"text length {len(text)} not in {TEXT_MIN}-{TEXT_MAX}")
    if text and text[-1] not in ".!?":
        errs.append("text must end with . ! or ?")
    if re.search(r"[\u200b-\u200d\ufeff]", text + f.get("evidence", "")):
        errs.append("zero-width character")
    src = f.get("source") or {}
    if not src.get("title") or not src.get("url"):
        errs.append("source needs title + url")
    elif not is_trusted(src["url"], domains):
        errs.append(f"source not on the trusted list: {src['url']}")
    ev = f.get("evidence", "")
    if not (EVIDENCE_MIN <= len(ev) <= EVIDENCE_MAX):
        errs.append(f"evidence length {len(ev)} not in {EVIDENCE_MIN}-{EVIDENCE_MAX}")
    if page is None:
        blockers.append("source page not cached (run `fetch`), evidence unchecked")
    else:
        body = norm(page["text"])
        if ev and norm(ev) not in body:
            errs.append("evidence quote not found word for word on the source page")
        copied = ngrams(text) & ngrams(page["text"])
        if copied:
            errs.append(f"text copies the page ({COPY_N}+ words): {sorted(copied)[0]!r}")
    return errs, blockers


def check_all(docs: list[tuple[Path, dict]]) -> tuple[list[str], list[tuple[str, list[str]]], list[dict]]:
    domains = trusted_domains()
    errors, blocked, facts = [], [], []
    seen: dict[str, str] = {}
    for path, doc in docs:
        for f in doc.get("facts", []):
            fid = f.get("id", "?")
            topic = f.get("topic")
            if topic not in TOPICS:
                errors.append(f"{path.name}: {fid}: topic {topic!r} not in {TOPICS}")
            if fid in seen:
                errors.append(f"{path.name}: duplicate id {fid} (also in {seen[fid]})")
            seen[fid] = path.name
            page = cached((f.get("source") or {}).get("url", ""))
            errs, blockers = validate_fact(f, domains, page)
            errors += [f"{path.name}: {fid}: {e}" for e in errs]
            if f.get("status") == "verified":
                errors += [f"{path.name}: {fid}: verified but {b}" for b in blockers]
            elif blockers:
                blocked.append((fid, blockers))
            facts.append(f)
    # near-duplicates across all facts
    sets = [(f["id"], set(words(f.get("text", ""))) - STOP) for f in facts]
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            a, b = sets[i][1], sets[j][1]
            if a and b and len(a & b) / len(a | b) >= DUP_JACCARD:
                errors.append(f"near-duplicate facts: {sets[i][0]} / {sets[j][0]}")
    return errors, blocked, facts


STOP = set("a an the and or of to in on is are be can for with as it its their they them that this your you dogs dog's dog".split())


# ------------------------------------------------------------------------------------------------ build
def interleave(facts: list[dict]) -> list[dict]:
    """Round-robin by topic (stable within a topic) so consecutive days get different topics."""
    by: dict[str, list[dict]] = {}
    for f in facts:
        by.setdefault(f["topic"], []).append(f)
    queues = sorted(by.values(), key=len, reverse=True)
    out: list[dict] = []
    while any(queues):
        for q in queues:
            if q:
                out.append(q.pop(0))
    return out


def app_entry(f: dict) -> dict:
    src = f["source"]
    return {"id": f["id"], "topic": f["topic"], "text": f["text"],
            "source": {"title": src["title"], "url": src["url"]}}


def run_check(write: bool) -> int:
    docs = load_all()
    errors, blocked, facts = check_all(docs)
    verified = [f for f in facts if f.get("status") == "verified"]
    for e in errors:
        print(f"  ✖ {e}")
    for fid, bl in blocked[:20]:
        print(f"  draft {fid}: {'; '.join(bl)}")
    if len(blocked) > 20:
        print(f"  … {len(blocked) - 20} more drafts blocked")
    print(f"dog facts: verified {len(verified)} · drafts {len(facts) - len(verified)} · errors {len(errors)}")
    if errors:
        return 1
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "facts": [app_entry(f) for f in interleave(verified)]}
        OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({len(data['facts'])} facts)")
    return 0


def run_stats() -> int:
    _, _, facts = check_all(load_all())
    print(f"{len(facts)} facts ({sum(f.get('status') == 'verified' for f in facts)} verified)")
    print("topic:", dict(Counter(f["topic"] for f in facts)))
    pages = Counter((f.get("source") or {}).get("url") for f in facts)
    print(f"pages cited: {len(pages)}; most used: {pages.most_common(3)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("fetch", "check", "build", "stats"))
    ap.add_argument("--refresh", action="store_true", help="fetch: re-download cached pages")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        return run_fetch(a.refresh)
    if a.cmd == "stats":
        return run_stats()
    return run_check(write=a.cmd == "build")


if __name__ == "__main__":
    sys.exit(main())
