"""Pure helpers for building the anonymised shareable dataset.

The builder script (``scripts/build_shareable_dataset.py``) reads the private
sources; this module holds the coding, rounding and distance rules so they can
be tested with fictional fixtures.

Anonymisation rules:

* real names never appear in the output; each entity gets a code;
* farm codes follow first-flight date, ties broken by a salted hash, so codes
  do not follow alphabetical names (the salt stays with the private key);
* published coordinates are rounded to 1 decimal place (about 11 km);
* distances are computed from exact coordinates and then rounded coarsely;
  the travel matrix covers every BASE-farm and farm-farm pair (student
  decision, 15 December 2026). A full matrix allows approximate
  reconstruction of relative positions; rounding km to ``ROAD_KM_STEP``
  (hours derived from the rounded km) is the mitigation. Per-farm base
  hours in ``farms.csv`` keep ``TRAVEL_H_STEP`` rounding;
* the real-name-to-code key is written only outside the repository.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

COORD_DECIMALS = 1
ROAD_KM_STEP = 5.0
TRAVEL_H_STEP = 0.25
EARTH_RADIUS_KM = 6371.0
ROUTE_SEPARATOR = "→"
NOT_RECORDED = "not_recorded"


def alpha_code(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA, 27 -> AB (spreadsheet-column style)."""
    if index < 0:
        raise ValueError("index must be non-negative")
    letters = ""
    n = index + 1
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def salted_rank(name: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}\x00{name}".encode("utf-8")).hexdigest()


def assign_codes(first_seen: Mapping[str, object], salt: str, make_code) -> dict[str, str]:
    """Code entities in order of first-seen date; ties broken by salted hash, never by name."""
    if not salt:
        raise ValueError("a non-empty salt is required")
    order = sorted(first_seen, key=lambda n: (first_seen[n], salted_rank(n, salt)))
    return {name: make_code(i) for i, name in enumerate(order)}


def farm_code(i: int) -> str:
    return f"Farm {alpha_code(i)}"


def pilot_code(i: int) -> str:
    return f"P{i + 1}"


def drone_code(i: int) -> str:
    return f"D{i + 1}"


def weather_code(i: int) -> str:
    return f"W{i + 1:03d}"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def road_leg(lat1: float, lon1: float, lat2: float, lon2: float,
             road_factor: float, speed_kmh: float) -> tuple[float, float]:
    """Exact (unrounded) road km and hours for one leg."""
    if road_factor <= 0 or speed_kmh <= 0:
        raise ValueError("road_factor and speed_kmh must be positive")
    km = haversine_km(lat1, lon1, lat2, lon2) * road_factor
    return km, km / speed_kmh


def round_to(value: float, step: float) -> float:
    """Round to the nearest multiple of ``step`` (half away from zero)."""
    if step <= 0:
        raise ValueError("step must be positive")
    q = abs(value) / step
    out = math.floor(q + 0.5) * step
    return round(math.copysign(out, value), 6)


def round_coord(value: float) -> float:
    return round(float(value), COORD_DECIMALS)


def decimals_of(text: str) -> int:
    """Number of digits after the decimal point in a written number."""
    text = str(text).strip()
    return len(text.split(".", 1)[1]) if "." in text else 0


def redact(text: str, terms: Iterable[str], replacement: str = "BASE") -> str:
    """Replace each term (case-insensitive) in free text, e.g. the base-town name."""
    out = str(text)
    for term in terms:
        if term:
            out = re.sub(re.escape(term), replacement, out, flags=re.IGNORECASE)
    return out


def map_route(route: str, codes: Mapping[str, str]) -> list[str]:
    """Translate a ``name -> name -> ...`` route string into codes; unknown names are errors."""
    names = [part.strip() for part in str(route).split(ROUTE_SEPARATOR) if part.strip()]
    unknown = [n for n in names if n not in codes]
    if unknown:
        raise KeyError(f"{len(unknown)} route stop(s) have no code")
    return [codes[n] for n in names]


def hours_from_km(km_rounded: float, speed_kmh: float) -> float:
    """Travel hours derived from an already-rounded distance (adds no information beyond the km)."""
    if speed_kmh <= 0:
        raise ValueError("speed_kmh must be positive")
    return round(km_rounded / speed_kmh, 3)


def full_travel_rows(base: tuple[float, float], exact: Mapping[str, tuple[float, float]],
                     group_of: Mapping[str, str], road_factor: float, speed_kmh: float) -> list[dict]:
    """Every BASE-farm and farm-farm pair once (sorted codes): km rounded to ROAD_KM_STEP, hours from that km.

    Student decision (15 December 2026): a full matrix is published. It allows approximate reconstruction
    of relative farm positions; rounding to ROAD_KM_STEP is the mitigation.
    """
    rows = []
    codes = sorted(exact)
    for c in codes:
        km = round_to(road_leg(*base, *exact[c], road_factor, speed_kmh)[0], ROAD_KM_STEP)
        rows.append({"from_code": "BASE", "to_code": c, "pair_type": "base_to_farm", "road_km": km,
                     "travel_h": hours_from_km(km, speed_kmh)})
    for i, a in enumerate(codes):
        for b in codes[i + 1:]:
            km = round_to(road_leg(*exact[a], *exact[b], road_factor, speed_kmh)[0], ROAD_KM_STEP)
            same = group_of.get(a) and group_of.get(a) == group_of.get(b)
            rows.append({"from_code": a, "to_code": b, "pair_type": "same_group" if same else "farm_to_farm",
                         "road_km": km, "travel_h": hours_from_km(km, speed_kmh)})
    return rows


def same_group_pairs(groups: Mapping[str, Iterable[str]]) -> list[tuple[str, str, str]]:
    """Unordered (group, a, b) pairs of distinct members within each group, sorted."""
    out = []
    for group, members in sorted(groups.items()):
        ms = sorted(set(members))
        out.extend((group, a, b) for i, a in enumerate(ms) for b in ms[i + 1:])
    return out


def check_key_location(key_dir: Path, repo: Path) -> Path:
    """The private key must never be written inside the repository."""
    key_dir, repo = Path(key_dir).resolve(), Path(repo).resolve()
    if key_dir == repo or repo in key_dir.parents:
        raise ValueError("the real-name key must be stored outside the repository")
    return key_dir
