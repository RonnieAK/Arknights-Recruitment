import base64
import hashlib
import io
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

from ocr import TAG_GROUPS, detect_tags
from solver import load_operators, solve

st.set_page_config(page_title="Arknights Recruitment Scanner", page_icon="🎯", layout="centered")

# Invisible-ish component that listens for Ctrl+V on the whole page
_paste = components.declare_component(
    "paste_image", path=str(Path(__file__).parent / "components" / "paste"))

COLORS = {6: "#FF8C00", 5: "#FFD700", 4: "#B266FF", 1: "#38BDF8"}
st.markdown("""
<style>
.stApp{background:#0e1117;color:#e6e8ee}
.pill{display:inline-block;padding:3px 12px;margin:2px 4px 2px 0;border-radius:4px;
      background:#1f2430;border:1px solid #3a4152;font-size:.9rem}
.card{background:#151a23;border-left:6px solid var(--c);border-radius:6px;padding:14px 16px;margin:10px 0}
.card .rar{color:var(--c);font-weight:700;font-size:1.1rem;float:right}
.ops{margin-top:8px;font-size:.88rem;color:#aab1c2}
.ops b{font-weight:600}
.banner{border:2px solid var(--c);background:#151a23;border-radius:8px;padding:18px;margin:12px 0}
.banner h3{margin:0 0 6px;color:var(--c)}
.warn{color:#38BDF8;font-weight:600}
.none{border:2px dashed #555;border-radius:8px;padding:18px;text-align:center;color:#c7cbd6}
</style>""", unsafe_allow_html=True)


def color_for(c):
    return COLORS[1] if c.is_robot else COLORS[c.min_rarity]


def pills(tags):
    return "".join(f'<span class="pill">{t}</span>' for t in tags)


def ops_html(ops):
    return ", ".join(f'<b style="color:{COLORS.get(o["rarity"], "#aaa")}">{o["name"]}</b> ({o["rarity"]}★)'
                     for o in ops)


def md5(b):
    return hashlib.md5(b).hexdigest()


st.title("Arknights Recruitment Scanner")
st.caption("Paste (Ctrl+V), upload, or photograph your five tags, then fix any misread tag below.")

pasted = _paste(key="paste_listener", default=None)

tab_up, tab_cam = st.tabs(["Upload Screenshot", "Take Photo"])
with tab_up:
    up = st.file_uploader("Recruitment screenshot", type=["png", "jpg", "jpeg", "webp"])
with tab_cam:
    cam = st.camera_input("Photograph your tags")

# --- pick the most recently provided image among paste / upload / camera ---
cands = {}
if up is not None:
    cands["upload"] = up.getvalue()
if cam is not None:
    cands["camera"] = cam.getvalue()
if pasted and pasted.get("data"):
    cands["paste"] = base64.b64decode(pasted["data"].split(",", 1)[1])

sigs = {k: md5(v) for k, v in cands.items()}
seen = st.session_state.get("seen", {})
changed = [k for k, s in sigs.items() if seen.get(k) != s]
if changed:
    st.session_state["active"] = changed[-1]
st.session_state["seen"] = sigs
active = st.session_state.get("active")
if active not in cands:
    active = list(cands)[-1] if cands else None

detected, sig = [], "manual"
if active:
    data = cands[active]
    sig = sigs[active]
    with st.spinner("Reading tags…"):
        try:
            detected = detect_tags(Image.open(io.BytesIO(data)))
        except Exception as e:
            st.error(f"Could not read the image ({e}). Select your tags manually.")
    if not detected:
        st.warning("No tags detected. Pick them manually below.")

# --- tag picker, grouped ---
if "reset" not in st.session_state:
    st.session_state["reset"] = 0

head, clear = st.columns([4, 1])
head.subheader("Tags (max 5)")
if clear.button("Clear all", use_container_width=True):
    st.session_state["reset"] += 1
    st.session_state["seen"] = sigs
    st.session_state["suppress"] = sig
    st.rerun()

suppress = st.session_state.get("suppress") == sig and sig != "manual"
selected = []
for group, options in TAG_GROUPS.items():
    default = [] if suppress else [t for t in detected if t in options]
    picked = st.pills(group, options, selection_mode="multi", default=default,
                      key=f"pl_{group}_{sig}_{st.session_state['reset']}")
    selected += picked or []

if len(selected) > 5:
    st.warning(f"{len(selected)} tags selected — the game only offers 5. Deselect a few.")
elif selected:
    results = solve(selected, load_operators())
    if not results:
        st.markdown('<div class="none">No guaranteed 4★+ combos found — refresh tags or run 9:00:00.</div>',
                    unsafe_allow_html=True)
    else:
        best = results[0]
        warn = ('<div class="warn">⚠ Robot: set timer to 3:50:00 (1★ Robots cannot appear at 9:00:00)</div>'
                if best.is_robot else "")
        st.markdown(f'''<div class="banner" style="--c:{color_for(best)}">
<h3>Best pick: guaranteed {best.label}</h3>{pills(best.tags)}
<div style="margin-top:8px">Recruit timer: <b>{best.timer}</b></div>{warn}</div>''',
                    unsafe_allow_html=True)
        st.subheader(f"All guaranteed combos ({len(results)})")
        for c in results:
            warn = f' <span class="warn">· {c.timer} only</span>' if c.is_robot else f" · {c.timer}"
            st.markdown(f'''<div class="card" style="--c:{color_for(c)}">
<span class="rar">{c.label}</span>{pills(c.tags)}<span class="ops">{warn}</span>
<div class="ops">{ops_html(c.operators)}</div></div>''', unsafe_allow_html=True)
else:
    st.info("Paste, upload, or select tags to see results.")
