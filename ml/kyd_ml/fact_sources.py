"""
Fetch trusted breed sources (D-011) and auto-fill draft breed-fact files.

    python -m kyd_ml.fact_sources fetch    [--priority | --ids a,b | --all]   # download + cache FCI / RKC pages
    python -m kyd_ml.fact_sources autofill [--priority | --ids a,b | --all]   # fill drafts from the cache

Sources (both checked: FCI has no robots.txt; royalkennelclub.com robots.txt allows all):
  * FCI breed standards (PDF, fci.be): origin, utilization, sizes; history / temperament / coat excerpts.
  * The Royal Kennel Club breed pages: exercise, grooming, sheds, lifespan, recommended health tests.
  * Canadian Kennel Club breed pages (ckc.ca, robots.txt allows all; checked 2026-12-21): origin, temperament,
    activity, coat, grooming, training and health-testing text for writers (`_extracted.ckc_text`).
  * American Kennel Club breed pages (akc.org, robots.txt allows /dog-breeds/; checked 2026-12-21): life
    expectancy, per-sex height/weight (inches/pounds → metric), 1–5 trait scores (energy, shedding, grooming,
    trainability, barking) and summary + standard text (`_extracted.akc_text`). AKC values only fill gaps.
UKC is NOT fetched automatically: its robots.txt reserves rights for AI use. Cite it by hand if needed.

Only short, factual values are written into `facts` (each citing the exact page). Longer text (history,
temperament, coat) goes into `_extracted` (never shipped) so a writer can turn it into our own words.
Everything is cached under ml/data/fact_sources/ (git-ignored); requests are slow and polite.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import time
from pathlib import Path

from .breed_facts import BREEDS_DIR, PRIORITY, dump, known_breeds, skeleton
from .taxonomy import REPO, Taxonomy, normalize

CACHE = REPO / "ml" / "data" / "fact_sources"
UA = "KnowYourDogFactsBuilder/0.1 (breed facts with citations; low request rate)"
DELAY_S = 2.0
FCI = "https://www.fci.be"
RKC = "https://www.royalkennelclub.com"
CKC = "https://www.ckc.ca"
AKC = "https://www.akc.org"

# ------------------------------------------------------------------------------------------------ http + cache
_last = 0.0


def get(url: str, cache_name: str, binary: bool = False, refresh: bool = False) -> bytes | str:
    path = CACHE / cache_name
    if path.exists() and not refresh:
        return path.read_bytes() if binary else path.read_text(encoding="utf-8")
    import requests

    global _last
    wait = DELAY_S - (time.time() - _last)
    if wait > 0:
        time.sleep(wait)
    r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
    _last = time.time()
    r.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    if binary:
        path.write_bytes(r.content)
        return r.content
    text = r.content.decode(r.encoding or "utf-8", errors="replace")
    path.write_text(text, encoding="utf-8")
    return text


def strip_tags(s: str) -> str:
    s = re.sub(r"(?is)<(script|style|svg)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"<[^>]+>", "\n", s)
    return re.sub(r"[ \t\r\f\v]+", " ", html.unescape(s))


# ------------------------------------------------------------------------------------------------ FCI
def fci_index() -> list[dict]:
    """[{no, name, page}] for every FCI breed (from the A–Z pages)."""
    first = get(f"{FCI}/en/nomenclature/", "fci/index.html")
    letters = sorted(set(re.findall(r'races\.aspx\?init=([^"&]+)"', first)))
    out: dict[int, dict] = {}
    for letter in letters:
        safe = re.sub(r"[^A-Za-z0-9]", "_", letter)  # "%c3%8d" (Í) must not collide with "I"
        page = get(f"{FCI}/en/nomenclature/races.aspx?init={letter}", f"fci/letter_{safe}.html")
        for href, no, name in re.findall(r'href="(/en/nomenclature/[A-Z0-9-]+-(\d+)\.html)"[^>]*>([^<]*)</a>', page):
            out.setdefault(int(no), {"no": int(no), "name": html.unescape(name).strip(), "page": FCI + href})
    return sorted(out.values(), key=lambda e: e["no"])


def fci_match(index: list[dict], known: dict[str, dict]) -> dict[str, dict]:
    """breed id → FCI entry, by FCI English name or URL slug through the taxonomy aliases."""
    tax = Taxonomy()
    by_name = {normalize(b["name"]): bid for bid, b in known.items()}
    out: dict[str, dict] = {}
    for e in index:
        slug = re.sub(r"-\d+\.html$", "", e["page"].rsplit("/", 1)[-1]).replace("-", " ")
        for cand in (e["name"], slug):
            bid = tax.resolve(cand, allow_auto=False) or by_name.get(normalize(cand))
            if bid in known and bid not in out:
                out[bid] = e
                break
    for e in index:  # one standard covering several of our ids (sizes then need a human: several varieties)
        for bid in FCI_SHARED.get(e["no"], ()):
            if bid in known:
                out.setdefault(bid, e)
    return out


# FCI number → our ids that share that standard. The Poodle standard covers Toy / Miniature (Dwarf) / Standard.
FCI_SHARED = {
    172: ("standard_poodle", "miniature_poodle", "toy_poodle"),
    15: ("malinois", "belgian_tervuren", "groenendael"),  # Belgian Shepherd Dog: four coat varieties, one standard
    97: ("keeshond", "pomeranian"),  # German Spitz: Wolfspitz/Keeshond … Zwergspitz/Pomeranian, by size
}
# RKC slug → our id, where the slug isn't a taxonomy name ("poodle-standard").
RKC_ALIASES = {
    "poodle-standard": "standard_poodle", "poodle-miniature": "miniature_poodle", "poodle-toy": "toy_poodle",
    "belgian-shepherd-dog-malinois": "malinois", "belgian-shepherd-dog-tervueren": "belgian_tervuren",
    "belgian-shepherd-dog-groenendael": "groenendael",
    # RKC lists many breeds as "Group (Variety)": retriever-golden, spaniel-cocker, ...
    "retriever-chesapeake-bay": "chesapeake_bay_retriever", "retriever-curly-coated": "curly_coated_retriever",
    "retriever-flat-coated": "flat_coated_retriever", "retriever-golden": "golden_retriever",
    "retriever-labrador": "labrador_retriever", "retriever-nova-scotia-duck-tolling": "nova_scotia_duck_tolling_retriever",
    "spaniel-american-cocker": "cocker_spaniel", "spaniel-cocker": "english_cocker_spaniel",
    "spaniel-clumber": "clumber_spaniel", "spaniel-english-springer": "english_springer_spaniel",
    "spaniel-irish-water": "irish_water_spaniel", "spaniel-sussex": "sussex_spaniel",
    "spaniel-welsh-springer": "welsh_springer_spaniel", "foxhound": "english_foxhound",
    "black-tan-coonhound-imp": "black_and_tan_coonhound", "hungarian-kuvasz-imp": "kuvasz",
    "english-toy-terrier-black-tan": "toy_terrier", "hungarian-vizsla": "vizsla", "japanese-shiba-inu": "shiba_inu",
    # In the UK "Akita" is the American type; the Japanese breed is "Japanese Akita Inu".
    "akita": "american_akita", "japanese-akita-inu": "akita",
    # Multi-variety pages: the standard-size, smooth variety stands for the breed (sizes come from FCI).
    "dachshund-smooth-haired": "dachshund", "chihuahua-smooth-coat": "chihuahua",
}


HEADINGS = (
    "ORIGIN", "PATRONAGE", "DATE OF PUBLICATION OF THE OFFICIAL VALID STANDARD", "UTILIZATION", "UTILISATION",
    "FCI-CLASSIFICATION", "F.C.I. CLASSIFICATION", "FCI CLASSIFICATION", "BRIEF HISTORICAL SUMMARY", "GENERAL APPEARANCE",
    "IMPORTANT PROPORTIONS", "BEHAVIOUR / TEMPERAMENT", "BEHAVIOUR/TEMPERAMENT", "BEHAVIOUR AND TEMPERAMENT",
    "BEHAVIOUR / CHARACTER", "BEHAVIOUR", "TEMPERAMENT", "HEAD", "NECK", "BODY", "TAIL", "LIMBS", "GAIT / MOVEMENT",
    "GAIT/MOVEMENT", "GAIT", "SKIN", "COAT", "COLOUR", "SIZE AND WEIGHT", "SIZE", "WEIGHT", "FAULTS",
    "SEVERE FAULTS", "DISQUALIFYING FAULTS", "N.B.", "TRANSLATION",
)
# Headings can wrap across lines in the PDF text ("DATE OF PUBLICATION OF THE OFFICIAL VALID\nSTANDARD :").
_HEAD_RE = re.compile(r"(?m)^\s*(" + "|".join(r"\s+".join(map(re.escape, h.split())) for h in sorted(HEADINGS, key=len, reverse=True)) + r")\s*:")


def pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    lines = [l for l in text.splitlines() if not re.match(r"^\s*(FCI-St\.?\s*N|\d+\s*$)", l)]
    return "\n".join(lines)


def fci_sections(text: str) -> dict[str, str]:
    marks = [(m.start(), m.end(), m.group(1)) for m in _HEAD_RE.finditer(text)]
    out: dict[str, str] = {}
    for i, (s, e, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        name = re.sub(r"\s+", " ", name)
        key = {"UTILISATION": "UTILIZATION", "BEHAVIOUR/TEMPERAMENT": "TEMPERAMENT", "BEHAVIOUR / TEMPERAMENT": "TEMPERAMENT",
               "BEHAVIOUR AND TEMPERAMENT": "TEMPERAMENT", "BEHAVIOUR / CHARACTER": "TEMPERAMENT", "BEHAVIOUR": "TEMPERAMENT",
               "GAIT/MOVEMENT": "GAIT", "GAIT / MOVEMENT": "GAIT", "WEIGHT": "SIZE AND WEIGHT", "SIZE": "SIZE AND WEIGHT"}.get(name, name)
        body = re.sub(r"\s+", " ", text[e:end]).strip()
        # Cut at an unlisted/misspelt ALL-CAPS heading ("DATE OF PUBLICATION OF THE OFFICAL VALID STANDARD:").
        body = re.split(r"\s*\b[A-Z][A-Z.'-]+(?:\s+[A-Z][A-Z.'-]+){2,}\s*:", body)[0].strip()
        if body and key not in out:
            out[key] = body
    return out


_NUM = r"(\d+(?:[.,]\d+)?)"


def parse_ranges(text: str, unit: str) -> list[tuple[float, float]]:
    """'21–25 cm', 'from 4 kg to a maximum of 6 kg', '25 to 29 cm', 'Over 24 cm up to 28 cm' → [(lo, hi)]."""
    u = re.escape(unit) + "s?"  # FCI also writes "cms"
    pats = [
        rf"{_NUM}\s*(?:{u})?\s*(?:–|-|to|and)\s*{_NUM}\s*{u}\b",
        rf"{_NUM}\s*{u}\s*(?:to|up to|-|–)\s*(?:a maximum of\s*)?{_NUM}\s*{u}\b",
    ]
    out = []
    for p in pats:
        for m in re.finditer(p, text, flags=re.I):
            # "2.5 to 5 cm less" is a difference, not a size.
            if re.match(r"\s*(less|more|shorter|longer|lower|higher|smaller|taller)\b", text[m.end():], re.I):
                continue
            a, b = m.groups()
            lo, hi = float(a.replace(",", ".")), float(b.replace(",", "."))
            if 0 < lo <= hi:
                out.append((lo, hi))
    return out


# Sentences that state a tolerance, a deviation or a ratio, not the breed's size ("1 kg to each 5 cms in height").
_SKIP_SENTENCE = re.compile(r"toleran|deviation|more or less|above or below|taller|smaller|lower|each|equivalent|proportion to|\bper\b", re.I)


def parse_size(text: str, unit: str) -> list[float] | None:
    """[min, max] over both sexes, or None when a human must decide.

    Explicit ranges win ('Males 56 – 61 cm, Females 51 – 56 cm'). Otherwise single values per sex are used
    ('Dogs: 67 cm, bitches: 61 cm', 'at least 80 cm, should not exceed 90 cm'), ignoring tolerance and ratio
    sentences. More than two ranges or four values usually means several varieties (Poodle, Dachshund): None.
    """
    # "14, 5 kg" / "63, 5 to 68,5 cm": a decimal comma followed by a stray space.
    text = re.sub(rf"(\d), (\d)(?=\s*(?:{re.escape(unit)}|to\b|–|-))", r"\1,\2", text)
    # "49 ± 6 cm" / "45 cm ± 5 cm" (German Spitz): rewrite as an explicit range.
    def _pm(m: re.Match) -> str:
        c, d = (float(g.replace(",", ".")) for g in (m.group(1), m.group(2)))
        return f"{c - d:g} – {c + d:g} {unit}"

    text = re.sub(rf"{_NUM}\s*(?:{re.escape(unit)})?\s*±\s*{_NUM}\s*{re.escape(unit)}", _pm, text)
    rng = parse_ranges(text, unit)
    if rng:
        return [min(a for a, _ in rng), max(b for _, b in rng)] if len(rng) <= 2 else None
    u = re.escape(unit)
    bound = re.compile(rf"(up to|not more than|maximum|max\.|under|over|at least|minimum|min\.)\s*{_NUM}\s*{u}", re.I)
    vals = []
    for sentence in re.split(r"(?<=[.;])\s+", text):
        if _SKIP_SENTENCE.search(sentence):
            continue
        found = [float(v.replace(",", ".")) for v in re.findall(rf"(?<![\d/]){_NUM}\s*{u}s?\b", sentence, flags=re.I)]
        # A lone open bound ("Up to 3,2 kg", "Dogs: over 30 kg") is not a value: [x, x] or a range ending
        # at it would overstate it. A paired bound ("at least 80 cm, should not exceed 90 cm") is fine.
        if len(found) == 1 and bound.search(sentence):
            return None
        vals += found
    vals = [v for v in vals if v > 0]
    if not 1 <= len(vals) <= 4:
        return None
    return [min(vals), max(vals)]


def fci_facts(entry: dict) -> dict | None:
    page = get(entry["page"], f"fci/breed_{entry['no']}.html")
    m = re.search(r'href="[./]*(Nomenclature/Standards/\d+g\d+-en\.pdf)"', page, flags=re.I)
    if not m:
        return None
    url = f"{FCI}/{m.group(1)}"
    sec = fci_sections(pdf_text(get(url, f"fci/std_{entry['no']}.pdf", binary=True)))
    size = sec.get("SIZE AND WEIGHT", "")
    origin = sec.get("ORIGIN", "").strip().rstrip(".")
    patron = sec.get("PATRONAGE", "").strip().rstrip(".")
    return {
        "url": url,
        "title": f"FCI breed standard No. {entry['no']}: {entry['name'].title()}",
        "origin": origin + (f" (breed patronage: {patron})" if patron and patron.lower() not in origin.lower() else ""),
        "bred_for": sec.get("UTILIZATION", "").rstrip("."),
        # Multi-variety standards (e.g. Poodle sizes) need a human: parse_size returns None for them.
        "height_cm": parse_size(size, "cm"),
        "weight_kg": parse_size(size, "kg"),
        "excerpts": {k.lower(): sec[k][:1500] for k in ("BRIEF HISTORICAL SUMMARY", "TEMPERAMENT", "GENERAL APPEARANCE", "COAT", "SIZE AND WEIGHT") if k in sec},
    }


# ------------------------------------------------------------------------------------------------ RKC
def rkc_index() -> dict[str, str]:
    xml = get(f"{RKC}/sitemap.xml", "rkc/sitemap.xml")
    urls = sorted(set(re.findall(r"<loc>(https://www\.royalkennelclub\.com/search/breeds-a-to-z/breeds/[^/<]+/[^/<]+/)</loc>", xml)))
    return {u.rstrip("/").rsplit("/", 1)[-1]: u for u in urls}


def rkc_match(index: dict[str, str], known: dict[str, dict]) -> dict[str, str]:
    tax = Taxonomy()
    by_name = {normalize(b["name"]): bid for bid, b in known.items()}
    out: dict[str, str] = {}
    for slug, url in index.items():
        name = re.sub(r"-imp$", "", slug).replace("-", " ")
        bid = RKC_ALIASES.get(slug) or tax.resolve(name, allow_auto=False) or by_name.get(normalize(name))
        if bid in known and bid not in out:
            out[bid] = url
    return out


RKC_FIELDS = ("Size", "Exercise", "Grooming", "Coat length", "Sheds", "Lifespan", "Town or country")
EXERCISE_LEVEL = {"up to 30 minutes per day": "low", "up to 1 hour per day": "moderate",
                  "up to 2 hours per day": "high", "more than 2 hours per day": "high"}
GROOMING_LEVEL = {"once a week": "low", "more than once a week": "moderate", "every day": "high"}


def rkc_facts(bid: str, url: str) -> dict:
    page = get(url, f"rkc/{bid}.html")
    lines = [l.strip() for l in strip_tags(page).split("\n") if l.strip()]
    # "DNA Test for" + "<a>Progressive retinal atrophy (prcd-PRA)</a>" are separate elements on some pages.
    lines = [f"{l.rstrip(':')} {lines[i + 1]}" if re.fullmatch(r"DNA test for:?", l, re.I) and i + 1 < len(lines) else l
             for i, l in enumerate(lines)]
    fields = {}
    for i, l in enumerate(lines[:-1]):
        if l in RKC_FIELDS and l not in fields:
            fields[l] = lines[i + 1]
    tests = sorted({l for l in lines if re.match(r"^[A-Z]", l) and len(l) < 140
                    and re.search(r"(testing|DNA test|scheme)", l, re.I) and re.search(r"(BVA|KC|DNA|ISDS|test for)", l)
                    and not re.search(r"(result|find out|click|visit|discover)", l, re.I)})
    return {"url": url, "fields": fields, "health_tests": tests, "text": rkc_paragraphs(page)}


# Site-wide boilerplate that appears on every breed page (not breed facts).
RKC_BOILERPLATE = (
    "Breed standard colour", "Non-breed standard colour", "'Other' means", "Whether you're considering",
    "We strongly recommend", "These tests address", "To support the breed", "Please visit", "Throughout 20",
    "This framework", "By applying the breeding", "If you have any concerns", "Particular points of concern",
    "There are a number of The Kennel Club", "Find a Puppy", "This group consists", "Not all flat-faced dogs",
)


def rkc_paragraphs(page: str) -> list[str]:
    """Breed-specific paragraphs (history, character, health notes) for writers; never shipped verbatim."""
    page = re.sub(r"(?is)<(script|style|svg)[^>]*>.*?</\1>", " ", page)
    out = []
    for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", page):
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", p))).strip()
        if len(t) > 80 and not t.startswith(RKC_BOILERPLATE) and t not in out:
            out.append(t)
    return out[:25]


# ------------------------------------------------------------------------------------------------ CKC
CKC_ALIASES = {
    "black-tan-coonhound": "black_and_tan_coonhound", "poodle-standard": "standard_poodle",
    "poodle-miniature": "miniature_poodle", "poodle-toy": "toy_poodle",
    "belgian-shepherd-dog-malinois": "malinois", "belgian-shepherd-dog-tervuren": "belgian_tervuren",
    "belgian-shepherd-dog-groenendael": "groenendael",
    "belgian-shepherd-dog": ("malinois", "belgian_tervuren", "groenendael"),  # one page, four varieties
    # As in the UK, "Akita" is the American type; the Japanese breed is "Japanese Akita".
    "akita": "american_akita", "japanese-akita": "akita",
    "chihuahua-short-coat": "chihuahua", "smooth-vizsla": "vizsla", "chinese-shar-pei": "shar_pei",
    "german-long-haired-pointer": "german_longhaired_pointer", "standard-smooth-dachshund": "dachshund",
    "standard-xoloitzcuintli": "xoloitzcuintli",
}
CKC_SECTIONS = ("Origin", "Temperament", "Activity Level", "Coat", "Colour", "Grooming", "Training", "Health")


def ckc_index() -> dict[str, str]:
    """English breed pages only (the French duplicates have their own slugs)."""
    xml = get(f"{CKC}/breed-sitemap.xml", "ckc/breed-sitemap.xml")
    urls = sorted(set(re.findall(r"<loc>(https://www\.ckc\.ca/en/breed/[^/<]+/)</loc>", xml)))
    return {u.rstrip("/").rsplit("/", 1)[-1]: u for u in urls}


def ckc_match(index: dict[str, str], known: dict[str, dict]) -> dict[str, str]:
    tax = Taxonomy()
    by_name = {normalize(b["name"]): bid for bid, b in known.items()}
    out: dict[str, str] = {}
    for slug, url in index.items():
        name = re.sub(r"-\d+$", "", slug).replace("-", " ")
        bids = CKC_ALIASES.get(slug) or tax.resolve(name, allow_auto=False) or by_name.get(normalize(name))
        for bid in (bids if isinstance(bids, tuple) else (bids,)):
            if bid in known and bid not in out:
                out[bid] = url
    return out


def ckc_sections(page: str) -> dict[str, str]:
    """{heading: text} from the breed page's <h3> + content blocks, plus 'Summary' (og:description)."""
    out: dict[str, str] = {}
    m = re.search(r'<meta property="og:description" content="([^"]*)"', page)
    if m:
        out["Summary"] = html.unescape(m.group(1)).strip()
    for h, body in re.findall(r'(?is)<h3 class="ckc-text-body-heading-lg[^"]*">(.*?)</h3>\s*<div[^>]*>(.*?)</div>', page):
        h = html.unescape(strip_tags(h)).strip()
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).strip()
        if text and h.startswith(CKC_SECTIONS) and h not in out:  # club names / breeder search are not facts
            out[h] = text
    return out


def ckc_facts(bid: str, url: str) -> dict:
    sec = ckc_sections(get(url, f"ckc/{bid}.html"))
    return {"url": url, "sections": sec}


# ------------------------------------------------------------------------------------------------ AKC
AKC_ALIASES = {
    # As in the UK and Canada, AKC "Akita" is the American type.
    "akita": "american_akita", "japanese-akitainu": "akita",
    "poodle-standard": "standard_poodle", "poodle-miniature": "miniature_poodle", "poodle-toy": "toy_poodle",
    "belgian-malinois": "malinois", "belgian-tervuren": "belgian_tervuren", "belgian-sheepdog": "groenendael",
    "chinese-shar-pei": "shar_pei",
}
AKC_TRAITS = {"energy_level": "energy", "shedding_level": "shedding", "coat_grooming_frequency": "grooming",
              "trainability_level": "trainability", "barking_level": "barking"}
AKC_TEXT_TITLES = ("General Appearance", "Temperament", "Coat", "Color")


def akc_index() -> dict[str, dict]:
    data = json.loads(get(f"{AKC}/wp-json/json/v2/breedlist.json", "akc/breedlist.json"))
    return {slug: {"url": v["url"], "name": v.get("breed_name_display") or slug} for slug, v in data.items()}


def akc_match(index: dict[str, dict], known: dict[str, dict]) -> dict[str, str]:
    tax = Taxonomy()
    by_name = {normalize(b["name"]): bid for bid, b in known.items()}
    out: dict[str, str] = {}
    for slug, e in index.items():
        bid = AKC_ALIASES.get(slug) or tax.resolve(e["name"], allow_auto=False) or by_name.get(normalize(e["name"]))
        if bid in known and bid not in out:
            out[bid] = e["url"]
    return out


def parse_akc_measure(text: str, unit: str, factor: float) -> list[float] | None:
    """'20-25 inches (male), 20-23 inches (female)' → metric [min, max]; open bounds ('up to') → None."""
    # Open bounds and one-sex / per-variety figures are not a both-sex range (D-028).
    if re.search(r"up to|under|over|at least|maximum|minimum|& up|and up|slightly|proportionately|considerably"
                 r"|not exceeding|\((?:standard|miniature|toy)\)", text, re.I):
        return None
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]
    if not nums or unit not in text.lower() or min(nums) == max(nums):
        return None
    return [round(min(nums) * factor, 1), round(max(nums) * factor, 1)]


def akc_level(score) -> str | None:
    if not isinstance(score, int) or not 1 <= score <= 5:
        return None
    return "low" if score <= 2 else "moderate" if score == 3 else "high"


def akc_parse(page: str) -> dict:
    attrs = dict(re.findall(r'<Attribute name="([^"]+)">([^<]*)</Attribute>', page))
    out: dict = {"height_cm": None, "weight_kg": None, "lifespan_years": None, "levels": {}, "text": {}}
    if attrs.get("height"):
        out["height_cm"] = parse_akc_measure(html.unescape(attrs["height"]), "inch", 2.54)
    if attrs.get("weight"):
        out["weight_kg"] = parse_akc_measure(html.unescape(attrs["weight"]), "pound", 0.4536)
    m = re.search(r"Life Expectancy:\s*(\d+)\s*-\s*(\d+)\s*years", attrs.get("life_expectancy", ""))
    if m and m.group(1) != m.group(2):
        out["lifespan_years"] = [int(m.group(1)), int(m.group(2))]
    m = re.search(r"share-modal__content-inner[^>]*>(.*?)</div>", page, re.S)
    if m:
        out["text"]["Summary"] = re.sub(r"\s+", " ", html.unescape(strip_tags(m.group(1)))).strip()
    for raw in re.findall(r'data-js-props="([^"]*)"', page):
        s = html.unescape(raw)
        if "breed_data" not in s:
            continue
        try:
            settings = json.loads(s)["settings"]["breed_data"]
        except (ValueError, KeyError):
            continue
        for tr in settings.get("traits", {}).values():
            for k, v in tr.get("traits", {}).items():
                if k in AKC_TRAITS and akc_level(v.get("score")):
                    out["levels"][AKC_TRAITS[k]] = akc_level(v["score"])
        for std in settings.get("standards", {}).values():
            for i in range(1, 9):
                title, body = std.get(f"title_{i}", ""), std.get(f"description_{i}", "")
                if title.startswith(AKC_TEXT_TITLES) and body:
                    out["text"][title] = re.sub(r"\s+", " ", html.unescape(strip_tags(body))).strip()
        break
    return out


def akc_facts(bid: str, url: str) -> dict:
    return {"url": url, **akc_parse(get(url, f"akc/{bid}.html"))}


# ------------------------------------------------------------------------------------------------ autofill
def autofill_doc(doc: dict, fci: dict | None, rkc: dict | None, title: str, fill_only: bool = False,
                 ckc: dict | None = None, akc: dict | None = None) -> list[str]:
    """Fill missing facts from fetched sources. Replaces Wikidata pre-fill values. Returns names filled.

    fill_only (verified files): add values that are missing, never replace any existing value or health entry.
    """
    facts, sources, filled = doc.setdefault("facts", {}), doc.setdefault("sources", {}), []

    def put(name, value, key):
        # Replace only machine values (Wikidata pre-fill or an earlier autofill), never a human's edit.
        cur = facts.get(name)
        if fill_only and (cur or name in ("height_cm", "weight_kg")):
            return  # verified files: sizes need a human (shared multi-variety standards, deliberate omissions)
        if name in ("height_cm", "weight_kg") and value and value[0] == value[1]:
            return  # a single "approximately X" value is not a range (D-011 addendum 2)
        if value in (None, "", []) or (cur and cur.get("src") != ["wikidata"] and not cur.get("auto")):
            return
        if cur and cur.get("value") == value and cur.get("src") == [key]:
            return
        facts[name] = {"value": value, "src": [key], "auto": True}
        filled.append(name)

    if fci:
        sources["fci"] = {"title": fci["title"], "url": fci["url"]}
        put("origin", fci["origin"], "fci")
        put("bred_for", fci["bred_for"], "fci")
        put("height_cm", fci["height_cm"], "fci")
        put("weight_kg", fci["weight_kg"], "fci")
        doc.setdefault("_extracted", {})["fci"] = fci["excerpts"]
    if rkc:
        sources["rkc"] = {"title": f"The Royal Kennel Club: {title} breed information", "url": rkc["url"]}
        f = rkc["fields"]
        # D-028: AKC 1–5 ratings set the levels; RKC bands only where AKC has no rating.
        akc_lv = (akc or {}).get("levels", {})
        if "energy" not in akc_lv:
            put("energy", EXERCISE_LEVEL.get(f.get("Exercise", "").lower()), "rkc")
        if "grooming" not in akc_lv:
            put("grooming", GROOMING_LEVEL.get(f.get("Grooming", "").lower()), "rkc")
        if f.get("Sheds", "").lower() == "no" and "shedding" not in akc_lv:  # "Yes" is too coarse to map
            put("shedding", "low", "rkc")
        if not fill_only and all(h.get("auto") for h in doc.get("health", [])):
            doc["health"] = []  # machine entries are rebuilt from scratch (drops stale ones)
        if rkc["health_tests"] and not doc.get("health"):
            doc["health"] = [{"condition": "Recommended health screening",
                              "note": "Breeding dogs of this breed are recommended to have: " + "; ".join(rkc["health_tests"]) + ". Ask the breeder for results.",
                              "src": ["rkc"], "auto": True}]
            filled.append("health")
        doc.setdefault("_extracted", {})["rkc"] = f
        if rkc.get("text"):
            doc["_extracted"]["rkc_text"] = rkc["text"]
    if ckc and ckc["sections"]:
        sources["ckc"] = {"title": f"Canadian Kennel Club: {title} breed information", "url": ckc["url"]}
        doc.setdefault("_extracted", {})["ckc_text"] = ckc["sections"]
    if akc:
        # AKC only fills gaps (FCI/RKC values win), and never adds sizes to a verified file.
        for name, value in [("lifespan_years", akc["lifespan_years"]), ("height_cm", akc["height_cm"]),
                            ("weight_kg", akc["weight_kg"]), *akc["levels"].items()]:
            if value and not facts.get(name) and not (fill_only and name in ("height_cm", "weight_kg")):
                facts[name] = {"value": value, "src": ["akc"], "auto": True}
                filled.append(name)
        if any(v.get("src") == ["akc"] for v in facts.values()) or akc["text"]:
            sources["akc"] = {"title": f"American Kennel Club: {title} breed information", "url": akc["url"]}
        if akc["text"]:
            doc.setdefault("_extracted", {})["akc_text"] = akc["text"]
    # Drop Wikidata if nothing cites it any more.
    cited = {k for v in facts.values() for k in v["src"]}
    if "wikidata" in sources and "wikidata" not in cited:
        del sources["wikidata"]
    return filled


def add_catalog_pages(fci_map: dict, rkc_map: dict, ckc_map: dict, akc_map: dict) -> None:
    """Club pages for breeds the name matchers don't place, taken from the breed catalog (D-033), which links
    each breed to the exact club pages after the reviewed merge."""
    from .breed_facts import CATALOG_JSON

    if not CATALOG_JSON.exists():
        return
    fci_by_page = {e["page"]: e for e in fci_index()}
    for b in json.loads(CATALOG_JSON.read_text(encoding="utf-8"))["breeds"]:
        clubs, bid = b["clubs"], b["id"]
        if "fci" in clubs and bid not in fci_map and clubs["fci"] in fci_by_page:
            fci_map[bid] = fci_by_page[clubs["fci"]]
        for club, m in (("rkc", rkc_map), ("ckc", ckc_map), ("akc", akc_map)):
            if club in clubs and bid not in m:
                m[bid] = clubs[club]


def select_ids(a, known) -> list[str]:
    if a.ids:
        return [i.strip() for i in a.ids.split(",") if i.strip()]
    if a.priority:
        return PRIORITY
    return sorted(b for b, v in known.items() if v["kind"] != "designer")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["fetch", "autofill"])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ids")
    g.add_argument("--priority", action="store_true")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--fill-verified", action="store_true",
                    help="also add MISSING values (and new source pages) to verified files; never replaces anything")
    a = ap.parse_args(argv)
    known = known_breeds()
    ids = select_ids(a, known)
    fci_map = fci_match(fci_index(), known)
    rkc_map = rkc_match(rkc_index(), known)
    ckc_map = ckc_match(ckc_index(), known)
    akc_map = akc_match(akc_index(), known)
    add_catalog_pages(fci_map, rkc_map, ckc_map, akc_map)
    print(f"{len(ids)} breeds · FCI match {sum(i in fci_map for i in ids)} · RKC match {sum(i in rkc_map for i in ids)}"
          f" · CKC match {sum(i in ckc_map for i in ids)} · AKC match {sum(i in akc_map for i in ids)}")
    missing = [i for i in ids if not any(i in m for m in (fci_map, rkc_map, ckc_map, akc_map))]
    if missing:
        print("no FCI/RKC/CKC/AKC page (needs a manual source): " + " ".join(missing))
    filled_total = 0
    for n, bid in enumerate(ids, 1):
        try:
            fci = fci_facts(fci_map[bid]) if bid in fci_map else None
        except Exception as e:  # one bad PDF must not stop the batch
            print(f"  {bid}: FCI failed ({type(e).__name__}: {e})")
            fci = None
        try:
            rkc = rkc_facts(bid, rkc_map[bid]) if bid in rkc_map else None
        except Exception as e:
            print(f"  {bid}: RKC failed ({type(e).__name__}: {e})")
            rkc = None
        try:
            ckc = ckc_facts(bid, ckc_map[bid]) if bid in ckc_map else None
        except Exception as e:
            print(f"  {bid}: CKC failed ({type(e).__name__}: {e})")
            ckc = None
        try:
            akc = akc_facts(bid, akc_map[bid]) if bid in akc_map else None
        except Exception as e:
            print(f"  {bid}: AKC failed ({type(e).__name__}: {e})")
            akc = None
        if a.cmd == "fetch":
            print(f"[{n}/{len(ids)}] {bid}: fci={'ok' if fci else '-'} rkc={'ok' if rkc else '-'} ckc={'ok' if ckc else '-'}", flush=True)
            continue
        path = BREEDS_DIR / f"{bid}.json"
        doc = json.loads(path.read_text()) if path.exists() else skeleton(bid)
        verified = doc.get("status") == "verified"
        if verified and not a.fill_verified:
            continue
        got = autofill_doc(doc, fci, rkc, known[bid]["name"], fill_only=verified, ckc=ckc, akc=akc)
        filled_total += len(got)
        BREEDS_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(dump(doc))
        print(f"[{n}/{len(ids)}] {bid}: {', '.join(got) or 'nothing new'}", flush=True)
    if a.cmd == "autofill":
        print(f"filled {filled_total} values; drafts stay 'draft' until reviewed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
