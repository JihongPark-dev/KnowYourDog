"""
Canonical breed taxonomy shared by every data source.

Sources name breeds differently ("Blenheim_spaniel", "cavalier king charles spaniel dog",
"spaniel-blenheim"). Every raw label is normalized and resolved to ONE canonical id here.

Single sources of truth:
  * The 118 ImageNet breeds come from the app's `lib/breed/breeds.ts` (ids + display names) and
    the ImageNet labels file (aliases), so app and training always agree.
  * EXTRA_BREEDS adds breeds that ImageNet lacks (Coton de Tulear, Havanese, doodles, ...).
  * Anything else a source provides that is a real breed becomes an "auto" class (slug of its name)
    and is listed in the build report so a human can review it.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BREEDS_TS = REPO / "lib" / "breed" / "breeds.ts"
IMAGENET_LABELS = REPO / "assets" / "models" / "labels_mobilenet_quant_v1_224.txt"
IMAGENET_DOG_START = 152  # index in the labels file (index 0 = "background")
CATALOG_JSON = REPO / "assets" / "data" / "breed_catalog.json"  # every breed the app's picker offers (D-033)


@dataclass
class Breed:
    id: str
    name: str
    kind: str = "breed"  # "breed" | "designer" (popular cross, e.g. Maltipoo)
    parents: tuple[str, ...] = ()  # for designer crosses, canonical ids of parent breeds
    commons: tuple[str, ...] = ()  # Wikimedia Commons category names (without "Category:")
    aliases: set[str] = field(default_factory=set)  # normalized
    origin: str = "explicit"  # "imagenet" | "explicit" | "auto"


def normalize(label: str) -> str:
    """Lowercase, strip accents/punctuation, drop a trailing 'dog'. 'Maltese_dog' -> 'maltese'."""
    s = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode()
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    s = re.sub(r"\s+", " ", s)
    if s.endswith(" dog") and s != "dog":
        s = s[: -len(" dog")]
    return s


def slug(label: str) -> str:
    return normalize(label).replace(" ", "_")


# --- labels that are not dog breeds (or too ambiguous to map) are dropped --------------------
SKIP = {
    normalize(x)
    for x in [
        "african wild", "african hunting dog", "dhole", "dingo",  # wild canids
        "mix",  # dog.ceo "mix" folder: unknown breeds
        "belgian shepherd",  # FCI lumps Groenendael/Malinois/Tervuren/Laekenois
        "german spitz",  # FCI lumps Pomeranian/Keeshond/etc.
        "poodle", "medium poodle",  # size-ambiguous; we keep toy/miniature/standard
        "coonhound",  # dog.ceo generic coonhound: could be any of several breeds
        "corgi",  # FCI photo set: Pembroke or Cardigan, can't tell which
        "pinscher",  # FCI photo set: German or another pinscher; too risky to guess
    ]
}

# Extra spellings for catalog breeds, seen as photo-folder names (catalog mode only)
CATALOG_ALIASES = {
    "segugio_italiano": ["italian segugio"],  # FCI photo set folder "italian_segugio"
}

# --- breeds ImageNet doesn't have ----------------------------------------------------------
# (id, display name, aliases, commons categories, kind, parents)
_EXTRA: list[tuple] = [
    ("coton_de_tulear", "Coton de Tulear", ["cotondetulear"], ["Coton de Tulear"]),
    ("havanese", "Havanese", [], ["Bichon Havanais", "Havanese"]),
    ("bichon_frise", "Bichon Frise", ["frise bichon"], ["Bichon Frisé"]),
    ("bolognese", "Bolognese", [], ["Bolognese (dog)"]),
    ("australian_shepherd", "Australian Shepherd", [], ["Australian Shepherd"]),
    ("miniature_american_shepherd", "Miniature American Shepherd", [], ["Miniature American Shepherd"]),
    ("shiba_inu", "Shiba Inu", ["shiba"], ["Shiba Inu"]),
    ("akita", "Akita", ["akita inu"], ["Akita Inu"]),
    ("american_akita", "American Akita", [], ["American Akita"]),
    ("american_pit_bull_terrier", "American Pit Bull Terrier", ["pitbull", "pit bull"], ["American Pit Bull Terrier"]),
    ("american_bulldog", "American Bulldog", [], ["American Bulldog"]),
    ("english_bulldog", "English Bulldog", ["bulldog", "english bulldog"], ["Bulldog"]),
    ("dachshund", "Dachshund", [], ["Dachshunds"]),
    ("cane_corso", "Cane Corso", ["italian cane corso"], ["Cane Corso"]),
    ("australian_cattle_dog", "Australian Cattle Dog", ["australian cattle", "australian cattledog"], ["Australian Cattle Dog"]),
    ("jack_russell_terrier", "Jack Russell Terrier", ["russell terrier"], ["Jack Russell Terrier"]),
    ("english_cocker_spaniel", "English Cocker Spaniel", [], ["English Cocker Spaniel"]),
    ("greyhound", "Greyhound", [], ["Greyhounds"]),
    ("english_mastiff", "English Mastiff", ["mastiff"], ["English Mastiff"]),
    ("shar_pei", "Shar Pei", ["sharpei"], ["Shar Pei"]),
    ("welsh_terrier", "Welsh Terrier", [], ["Welsh Terrier"]),
    ("belgian_tervuren", "Belgian Tervuren", ["tervuren"], ["Tervuren"]),
    ("bull_terrier", "Bull Terrier", [], ["Bull Terrier"]),
    ("bearded_collie", "Bearded Collie", [], ["Bearded Collie"]),
    ("nova_scotia_duck_tolling_retriever", "Nova Scotia Duck Tolling Retriever", [], ["Nova Scotia Duck Tolling Retriever"]),
    ("portuguese_water_dog", "Portuguese Water Dog", ["portuguese water"], ["Portuguese Water Dog"]),
    ("korean_jindo", "Korean Jindo", ["korea jindo", "jindo"], ["Korean Jindo"]),
    # Named differently by dog.ceo and FCI; declared explicitly so both land on one class.
    ("norwegian_buhund", "Norwegian Buhund", [], ["Norwegian Buhund"]),
    ("norwegian_lundehund", "Norwegian Lundehund", [], ["Norwegian Lundehund"]),
    ("danish_swedish_farmdog", "Danish-Swedish Farmdog", ["danishswedish farmdog"], ["Danish-Swedish Farmdog"]),
    ("finnish_lapphund", "Finnish Lapphund", ["finnish lapponian"], ["Finnish Lapphund"]),
    ("caucasian_shepherd", "Caucasian Shepherd Dog", ["caucasian ovcharka", "caucasian shepherd"], ["Caucasian Shepherd Dog"]),
    ("german_longhaired_pointer", "German Longhaired Pointer", ["germanlonghair pointer", "deutsch langhaar"], ["German Longhaired Pointer"]),
    ("japanese_spitz", "Japanese Spitz", [], ["Japanese Spitz"]),
    ("spanish_water_dog", "Spanish Water Dog", ["spanish waterdog", "spanish water"], ["Spanish Water Dog"]),
    ("plott_hound", "Plott Hound", [], ["Plott Hound"]),
    ("patterdale_terrier", "Patterdale Terrier", [], ["Patterdale Terrier"]),
]

# Popular US designer crosses. They are trained as their own classes because owners know them by
# these names, and the UI explains them as crosses of `parents`.
_DESIGNER: list[tuple] = [
    ("maltipoo", "Maltipoo", ["maltese", "toy_poodle"], ["Maltipoo"]),
    ("labradoodle", "Labradoodle", ["labrador_retriever", "standard_poodle"], ["Labradoodle"]),
    ("goldendoodle", "Goldendoodle", ["golden_retriever", "standard_poodle"], ["Goldendoodle"]),
    ("bernedoodle", "Bernedoodle", ["bernese_mountain_dog", "standard_poodle"], ["Bernedoodle"]),
    ("cavapoo", "Cavapoo", ["cavalier", "miniature_poodle"], ["Cavapoo"]),
    ("cockapoo", "Cockapoo", ["cocker_spaniel", "miniature_poodle"], ["Cockapoo"]),
    ("puggle", "Puggle", ["pug", "beagle"], ["Puggle"]),
    ("pomsky", "Pomsky", ["pomeranian", "siberian_husky"], ["Pomsky"]),
    ("morkie", "Morkie", ["maltese", "yorkshire_terrier"], ["Morkie"]),
    ("shih_poo", "Shih-Poo", ["shih_tzu", "toy_poodle"], ["Shih-poo"]),
    ("yorkipoo", "Yorkipoo", ["yorkshire_terrier", "toy_poodle"], ["Yorkipoo"]),
    ("sheepadoodle", "Sheepadoodle", ["old_english_sheepdog", "standard_poodle"], ["Sheepadoodle"]),
    ("aussiedoodle", "Aussiedoodle", ["australian_shepherd", "standard_poodle"], ["Aussiedoodle"]),
    ("schnoodle", "Schnoodle", ["miniature_schnauzer", "miniature_poodle"], ["Schnoodle"]),
    ("chiweenie", "Chiweenie", ["chihuahua", "dachshund"], ["Chiweenie"]),
    ("cavachon", "Cavachon", ["cavalier", "bichon_frise"], ["Cavachon"]),
    ("goldador", "Goldador", ["golden_retriever", "labrador_retriever"], ["Goldador"]),
]

# Extra aliases for the ImageNet breeds (normalized form of names used by other sources).
_IMAGENET_ALIASES: dict[str, list[str]] = {
    "japanese_chin": ["japanese chin", "japanese spaniel"],
    "pekingese": ["pekingese", "pekinese"],
    "shih_tzu": ["shih tzu", "shihtzu"],
    "cavalier": ["cavalier king charles spaniel", "blenheim spaniel"],
    "basset_hound": ["basset hound", "basset"],
    "bloodhound": ["blood hound"],
    "bluetick_coonhound": ["bluetick"],
    "treeing_walker_coonhound": ["walker hound"],
    "english_foxhound": ["english hound"],
    "redbone_coonhound": ["redbone"],
    "borzoi": ["borzoi russian hunting sighthound"],
    "italian_greyhound": ["italian sighthound"],
    "ibizan_hound": ["ibizan podenco"],
    "norwegian_elkhound": ["norwegian elkhound grey"],
    "scottish_deerhound": ["deerhound"],
    "staffordshire_bull_terrier": ["staffordshire bull terrier", "staffordshire bullterrier"],
    "american_staffordshire_terrier": ["american terrier"],  # dog.ceo "terrier-american"
    "kerry_blue_terrier": ["kerryblue terrier"],
    "wire_fox_terrier": ["fox terrier wire", "fox terrier"],
    "airedale_terrier": ["airedale"],
    "cairn_terrier": ["cairn"],
    "dandie_dinmont_terrier": ["dandie dinmont", "dandie terrier"],
    "boston_terrier": ["boston bull", "boston bulldog"],
    "standard_schnauzer": ["schnauzer"],
    "scottish_terrier": ["scotch terrier"],
    "silky_terrier": ["australian silky terrier"],
    "wheaten_terrier": ["soft coated wheaten terrier", "irish soft coated wheaten terrier", "wheaten terrier"],
    "westie": ["westhighland terrier"],
    "lhasa_apso": ["lhasa"],
    "flat_coated_retriever": ["flatcoated retriever"],
    "curly_coated_retriever": ["curly retriever"],
    "labrador_retriever": ["labrador"],
    "chesapeake_bay_retriever": ["chesapeake retriever"],
    "german_shorthaired_pointer": ["german short haired pointer", "german short haired pointing", "german pointer", "german shorthaired"],
    "vizsla": ["hungarian short haired pointer vizsla"],
    "irish_setter": ["irish red setter"],
    "brittany": ["brittany spaniel"],
    "clumber_spaniel": ["clumber"],
    "english_springer_spaniel": ["english springer"],
    "welsh_springer_spaniel": ["welsh spaniel"],
    "cocker_spaniel": ["american cocker spaniel"],
    "irish_water_spaniel": ["irish spaniel"],
    "kelpie": ["australian kelpie"],
    "toy_terrier": ["english toy terrier black and tan", "english toy terrier"],
    "old_english_sheepdog": ["english sheepdog"],
    "collie": ["rough collie", "collie rough"],
    "bouvier_des_flandres": ["bouvier"],
    "doberman": ["dobermann"],
    "greater_swiss_mountain_dog": ["great swiss mountain", "swiss mountain"],
    "appenzeller": ["appenzell cattle"],
    "entlebucher": ["entlebuch cattle"],
    "bullmastiff": ["bull mastiff"],
    "saint_bernard": ["st bernard", "stbernard"],
    "eskimo_dog": ["canadian eskimo"],
    "alaskan_malamute": ["malamute"],
    "siberian_husky": ["husky"],
    "leonberger": ["leonberg"],
    "great_pyrenees": ["pyrenees", "pyrenean mountain"],
    "chow_chow": ["chow"],
    "brussels_griffon": ["brabancon griffon", "brabancon", "griffon bruxellois", "petit brabancon"],
    "pembroke_welsh_corgi": ["pembroke", "welsh corgi pembroke", "pembroke corgi"],
    "cardigan_welsh_corgi": ["cardigan", "welsh corgi cardigan", "cardigan corgi"],
    "xoloitzcuintli": ["mexicanhairless", "xoloitzcuintle"],
}


def _load_imagenet_breeds() -> list[Breed]:
    rows = re.findall(r"^\s*\['([a-z0-9_]+)', '((?:[^'\\]|\\.)*)'", BREEDS_TS.read_text(), re.M)
    labels = IMAGENET_LABELS.read_text().splitlines()
    out = []
    for i, (bid, name) in enumerate(rows):
        imagenet_label = labels[IMAGENET_DOG_START + i]
        aliases = {normalize(name), normalize(imagenet_label), normalize(bid)}
        aliases |= {normalize(a) for a in _IMAGENET_ALIASES.get(bid, [])}
        out.append(Breed(bid, name, aliases=aliases, commons=(name,), origin="imagenet"))
    if len(out) != 118:
        raise RuntimeError(f"expected 118 ImageNet breeds in {BREEDS_TS}, parsed {len(out)}")
    return out


class Taxonomy:
    def __init__(self, catalog: bool = False) -> None:
        """catalog=True also loads every breed-catalog breed (used by the photo pipeline: fetch + manifest)."""
        self.breeds: dict[str, Breed] = {}
        self._alias: dict[str, str] = {}
        for b in _load_imagenet_breeds():
            self._add(b)
        for bid, name, aliases, commons in _EXTRA:
            self._add(Breed(bid, name, aliases={normalize(name), normalize(bid), *map(normalize, aliases)}, commons=tuple(commons)))
        for bid, name, parents, commons in _DESIGNER:
            self._add(Breed(bid, name, kind="designer", parents=tuple(parents), commons=tuple(commons),
                            aliases={normalize(name), normalize(bid)}))
        if catalog:
            self._add_catalog()
        for b in self.breeds.values():
            for p in b.parents:
                if p not in self.breeds:
                    raise RuntimeError(f"{b.id}: unknown parent {p}")

    def _add_catalog(self) -> None:
        """Every breed in the app's breed catalog (D-033) is a known class, with the clubs' names as aliases, so
        photos labelled e.g. "Cirneco dell'Etna" land on the catalog id and Commons is searched by every name.
        Catalog names never override an existing alias (built-in ids and aliases win)."""
        if not CATALOG_JSON.exists():
            return
        import json

        for c in json.loads(CATALOG_JSON.read_text(encoding="utf-8"))["breeds"]:
            names = [c["name"], *c.get("aka", [])]
            # "dell’Etna" (curly) and "dell'Etna" normalize differently; keep both spellings
            names += [n.replace("’", " ").replace("'", " ") for n in names]
            b = self.breeds.get(c["id"])
            if b is None:
                if c.get("kind") == "designer":
                    continue  # designer crosses are defined above, with their parents
                b = Breed(c["id"], c["name"], commons=tuple(dict.fromkeys(names)), origin="catalog")
                self.breeds[b.id] = b
            else:
                b.commons = tuple(dict.fromkeys([*b.commons, *names]))
            extra = CATALOG_ALIASES.get(c["id"], [])
            for a in {normalize(n) for n in [*names, *extra]} | {normalize(c["id"])}:
                if a and a not in SKIP and a not in self._alias:
                    self._alias[a] = b.id
                    b.aliases.add(a)

    def _add(self, b: Breed) -> None:
        if b.id in self.breeds:
            raise RuntimeError(f"duplicate breed id {b.id}")
        self.breeds[b.id] = b
        for a in b.aliases:
            prev = self._alias.get(a)
            if prev and prev != b.id:
                raise RuntimeError(f"alias '{a}' maps to both {prev} and {b.id}")
            self._alias[a] = b.id

    def candidates(self, raw: str) -> list[str]:
        """Normalized lookup keys to try for a raw source label, most specific first."""
        n = normalize(raw)
        out = [n]
        # dog.ceo uses "breed-subbreed" ("terrier-yorkshire" -> "yorkshire terrier")
        if "-" in raw and "(" not in raw:
            parts = [normalize(p) for p in raw.split("-")]
            if len(parts) == 2:
                out += [f"{parts[1]} {parts[0]}", f"{parts[0]} {parts[1]}"]
        # "hungarian short-haired pointer (vizsla) dog" -> also try "vizsla"
        for inner in re.findall(r"\(([^)]*)\)", raw):
            out.append(normalize(inner))
        return [c for c in dict.fromkeys(out) if c]

    def resolve(self, raw: str, allow_auto: bool = True) -> str | None:
        """Canonical id for a raw label, None if it should be skipped."""
        cands = self.candidates(raw)
        if any(c in SKIP for c in cands):
            return None
        for c in cands:
            if c in self._alias:
                return self._alias[c]
        if not allow_auto:
            return None
        # dog.ceo style "breed-subbreed" (no spaces): name the class "subbreed breed".
        key = cands[1] if ("-" in raw and " " not in raw.strip() and len(cands) > 1) else cands[0]
        bid = key.replace(" ", "_")
        if bid not in self.breeds:
            self._add(Breed(bid, key.title(), aliases={key}, origin="auto"))
        return bid
