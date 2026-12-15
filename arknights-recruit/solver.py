"""Arknights recruitment combination solver."""
import json
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

DATA_PATH = Path(__file__).parent / "data" / "operators.json"
ROBOT_TIMER, STANDARD_TIMER = "3:50:00", "9:00:00"


def load_operators(path=DATA_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@dataclass
class Combo:
    tags: tuple
    operators: list
    min_rarity: int
    max_rarity: int
    timer: str
    is_robot: bool = False

    @property
    def label(self):
        return "1★ Robot" if self.is_robot else f"{self.min_rarity}★"


def _pool(combo, operators):
    """Standard 9:00:00 pool: 3-5★ always, 6★ only with Top Operator."""
    tagset = set(combo)
    out = []
    for op in operators:
        r = op["rarity"]
        if r < 3 or "Robot" in op["tags"]:
            continue
        if r == 6 and "Top Operator" not in tagset:
            continue
        if tagset <= set(op["tags"]):
            out.append(op)
    return out


def solve(selected_tags, operators=None):
    operators = operators if operators is not None else load_operators()
    tags = list(dict.fromkeys(selected_tags))[:5]
    results = []

    for n in (1, 2, 3):
        for combo in combinations(tags, n):
            if "Robot" in combo:
                continue  # handled separately below
            pool = _pool(combo, operators)
            if not pool:
                continue
            rarities = [o["rarity"] for o in pool]
            if min(rarities) < 4:
                continue  # a 3★ can drop -> not guaranteed
            results.append(Combo(combo, sorted(pool, key=lambda o: -o["rarity"]),
                                 min(rarities), max(rarities), STANDARD_TIMER))

    if "Robot" in tags:
        robots = [o for o in operators if "Robot" in o["tags"]]
        if robots:
            results.append(Combo(("Robot",), robots, 1, max(o["rarity"] for o in robots),
                                 ROBOT_TIMER, True))

    results.sort(key=lambda c: (-c.min_rarity, len(c.tags), -c.max_rarity, len(c.operators)))
    return results
