"""OCR + fuzzy matching of Arknights recruitment tags."""
import numpy as np
import streamlit as st
from PIL import Image, ImageEnhance, ImageOps
from rapidfuzz import fuzz, process, utils

TAG_GROUPS = {
    "Rarity": ["Top Operator", "Senior Operator", "Starter", "Robot"],
    "Position": ["Melee", "Ranged"],
    "Class": ["Vanguard", "Guard", "Defender", "Sniper", "Caster", "Medic",
              "Supporter", "Specialist"],
    "Affix": ["Healing", "Support", "DPS", "AoE", "Slow", "Survival", "Defense",
              "Debuff", "Shift", "Crowd-Control", "Nuker", "Summon",
              "Fast-Redeploy", "DP-Recovery", "Elemental"],
}
TAGS = [t for group in TAG_GROUPS.values() for t in group]
CUTOFF = 80


@st.cache_resource(show_spinner="Loading OCR engine…")
def get_engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def preprocess(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img).convert("L")
    if max(img.size) < 1600:
        s = 1600 / max(img.size)
        img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    img = ImageOps.autocontrast(img, cutoff=1)
    img = ImageEnhance.Contrast(img).enhance(1.6)
    return img.convert("RGB")


def _clean(text: str) -> str:
    return text.replace("0", "o").replace("|", "l").strip()


def match_tag(text: str):
    text = _clean(text)
    if len(text) < 3:
        return None
    hit = process.extractOne(text, TAGS, scorer=fuzz.ratio,
                             processor=utils.default_process, score_cutoff=CUTOFF)
    return hit[0] if hit else None


def detect_tags(img: Image.Image, max_tags=5):
    result, _ = get_engine()(np.array(preprocess(img)))
    if not result:
        return []
    # reading order: top-to-bottom bands, then left-to-right
    lines = sorted(result, key=lambda r: (round(r[0][0][1] / 40), r[0][0][0]))
    found = []
    for box, text, _score in lines:
        tag = match_tag(text)
        if tag is None:  # label may contain several words/tags; try tokens
            for tok in text.split():
                tag = match_tag(tok)
                if tag and tag not in found:
                    found.append(tag)
            continue
        if tag not in found:
            found.append(tag)
    return found[:max_tags]
