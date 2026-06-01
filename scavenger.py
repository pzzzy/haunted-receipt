from __future__ import annotations

import random


HUNT_ITEMS = {
    "NO SCARES": [
        ("The smiling pumpkin by the entrance", "A pumpkin with a friendly carved smile near the start of the house."),
        ("The tiny brass lantern", "A small brass lantern prop, usually low and easy to photograph."),
        ("The black cat silhouette", "A flat black cat shape on a wall or shelf."),
        ("The candy corn sign", "A sign or decoration showing candy corn colors."),
    ],
    "Light": [
        ("The mummy with the red hair", "A mummy prop that has visible red hair or red strands near the head."),
        ("The green bottle labeled Moon Tonic", "A green bottle or jar with a Moon Tonic style label."),
        ("The crooked little pumpkin", "A pumpkin whose smile or stem is visibly crooked."),
        ("The friendly sheet ghost", "A simple white ghost prop that looks more playful than scary."),
        ("The cobwebbed mailbox", "A mailbox or mail slot covered with cobwebs."),
    ],
    "Medium": [
        ("The raven holding a key", "A raven or crow prop with a key, key ring, or key-shaped object."),
        ("The portrait with one blue eye", "A portrait or framed face where one eye is noticeably blue."),
        ("The cracked mirror with three marks", "A mirror or mirror prop with three distinct cracks or scratch marks."),
        ("The skeleton wearing a party hat", "A skeleton prop with a party hat or pointed hat."),
        ("The dusty spellbook with a silver ribbon", "A dusty book prop marked by a silver ribbon or bookmark."),
        ("The red candle beside the skull", "A red candle placed near a skull prop."),
    ],
    "High": [
        ("The upside-down warning sign", "A warning sign mounted or hanging upside down."),
        ("The doll with the missing shoe", "A doll prop where one foot is missing a shoe."),
        ("The spider on the clock face", "A spider prop sitting on or very near a clock face."),
        ("The portrait with a torn corner", "A framed portrait with one visibly torn or damaged corner."),
        ("The silver bell in the dark hallway", "A small silver bell placed in a dim hallway or alcove."),
        ("The chained trunk with a red tag", "A trunk or chest with chains and a red tag or marker."),
    ],
    "INSANE": [
        ("The false exit arrow", "An exit arrow or sign that appears intentionally misleading or fake."),
        ("The number 13 hidden on wallpaper", "The number 13 printed, painted, or hidden in a wallpaper/patterned area."),
        ("The tiny skull inside the birdcage", "A small skull prop inside a cage or birdcage."),
        ("The torn map with a black X", "A map prop with a clearly marked black X."),
        ("The handprint above the doorframe", "A handprint placed above or near the top of a doorframe."),
        ("The mirror message with no vowels", "A written mirror/window message made of words missing vowels."),
        ("The one-eyed mask on a hook", "A mask hanging from a hook with one eye covered, missing, or emphasized."),
    ],
}


SCARE_COUNTS = {
    "NO SCARES": 3,
    "Light": 4,
    "Medium": 5,
    "High": 5,
    "INSANE": 6,
}


def hunt_for_age(age: int, seed: str) -> tuple[str, list[str]]:
    scare_level = "Light" if age <= 8 else "Medium" if age <= 13 else "High"
    items = hunt_for_scare_level(scare_level, seed)
    return scare_level.lower(), [item["title"] for item in items]


def hunt_for_scare_level(scare_level: str, seed: str) -> list[dict]:
    normalized = normalize_scare_level(scare_level)
    rng = random.Random(f"{seed}:{normalized}")
    pool = HUNT_ITEMS[normalized]
    count = min(SCARE_COUNTS[normalized], len(pool))
    return [
        {"title": title, "description": description, "proof_url": ""}
        for title, description in rng.sample(pool, k=count)
    ]


def normalize_scare_level(scare_level: str) -> str:
    clean = " ".join((scare_level or "Medium").strip().split())
    if clean.upper() == "NO SCARES":
        return "NO SCARES"
    for allowed in ("Light", "Medium", "High", "INSANE"):
        if clean.lower() == allowed.lower():
            return allowed
    return "Medium"


def haunt_title(name: str, costume: str) -> str:
    first = name.strip().split()[0] if name.strip() else "Guest"
    clean_costume = costume.strip().title()
    return f"{first} the {clean_costume}"
