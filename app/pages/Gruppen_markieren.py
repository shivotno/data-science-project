from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lego_scanner.preprocessing import boxes as bx
from lego_scanner.preprocessing import group_boxes as gb
from lego_scanner.preprocessing import segment_boxes as sb
from lego_scanner.preprocessing import sorting

st.set_page_config(page_title="Gruppen markieren", layout="wide")
PREVIEW_CHOICES = Path(__file__).resolve().parents[1] / "vorschaubilder.csv"
PICK_COLS = 6

with st.sidebar:
    st.header("Ordner")
    group_dir = Path(st.text_input("Gruppenfotos", "data/real_small/gruppen")).expanduser()
    render_dir = Path(st.text_input("Renders (Teile und Farben)", "data/renders_small")).expanduser()
    sorted_dir = Path(st.text_input("Sortierte Fotos (Teile und Farben)", "data/real_small/sorted")).expanduser()
    view_size = st.slider("Anzeigegröße", 400, 1600, 600, step=50)

photos = gb.list_photos(group_dir)
if not photos:
    st.error(f"Keine Fotos in `{group_dir}` gefunden.")
    st.stop()


@st.cache_data
def choices(render_dir: str, sorted_dir: str) -> tuple[list[str], list[str]]:
    rows = sorting.load_labels(Path(sorted_dir))
    parts = set(sorting.list_parts(Path(render_dir))) | {r["part"] for r in rows if r["part"] != sorting.UNCLEAR}
    colors = set(sorting.list_colors(Path(render_dir))) | set(sorting.used_colors(Path(sorted_dir)))
    return sorted(parts, key=sorting.part_sort_key), sorted(colors)


@st.cache_data(max_entries=10)
def view_image(path: str, size: int):
    return sorting.load_photo(Path(path), max_size=size)


@st.cache_data(max_entries=500)
def part_image(render_dir: str, sorted_dir: str, part: str):
    return sorting.part_preview(Path(render_dir), Path(sorted_dir), part, PREVIEW_CHOICES, size=120)


boxes = gb.load_boxes(group_dir)
done = gb.load_done(group_dir)
parts, colors = choices(str(render_dir), str(sorted_dir))
parts = sorted(set(parts) | {b["part"] for bs in boxes.values() for b in bs if b["part"]}, key=sorting.part_sort_key)
colors = sorted(set(colors) | {b["color"] for bs in boxes.values() for b in bs if b["color"]})
names = [p.name for p in photos]

state = st.session_state
state.setdefault("g_idx", 0)
state.setdefault("g_round", 0)
state["g_idx"] = min(state["g_idx"], len(photos) - 1)


def go_to(i: int):
    state["g_idx"] = i % len(photos)
    state["g_round"] += 1


def pick_photo(key: str):
    go_to(names.index(state[key].split(" · ")[0]))


def add_current_box(file: str, coords: tuple[float, float, float, float]):
    part, color = state.get("g_part") or "", state.get("g_color") or ""
    gb.add_box(group_dir, file, dict(zip(gb.COORDS, coords), part=part, color=color))
    state["g_round"] += 1


def change_box(file: str, idx: int, **changes):
    file_boxes = gb.load_boxes(group_dir).get(file, [])
    if 0 <= idx < len(file_boxes):
        file_boxes[idx].update(changes)
        gb.set_boxes(group_dir, file, file_boxes)
    state["g_round"] += 1


def replace_position(file: str, idx: int, coords: tuple[float, float, float, float]):
    change_box(file, idx, **dict(zip(gb.COORDS, coords)))


def next_without_part(file: str, after: int) -> int:
    file_boxes = gb.load_boxes(group_dir).get(file, [])
    order = list(range(after + 1, len(file_boxes))) + list(range(0, after + 1))
    return next((i + 1 for i in order if not file_boxes[i]["part"]), 0)


def apply_labels(file: str, idx: int):
    change_box(file, idx, part=state.get("g_part") or "", color=state.get("g_color") or "")
    state[f"g_edit_{file}"] = next_without_part(file, idx)


@st.cache_resource(show_spinner="Lade FastSAM-Modell …")
def fastsam_model():
    try:
        return sb.load_fastsam()
    except Exception:
        return None


def suggest(file: str):
    img = sorting.load_photo(group_dir / file, max_size=1600)
    existing = [tuple(b[k] for k in gb.COORDS) for b in gb.load_boxes(group_dir).get(file, [])]
    model = fastsam_model()
    found, method = None, "FastSAM"
    if model is not None:
        try:
            found = sb.suggest_boxes_fastsam(model, img, existing)
        except Exception:
            found = None
    if found is None:
        found, method = bx.suggest_all_boxes(img, existing), "einfache Bildverarbeitung (FastSAM nicht verfügbar)"
    for coords in found:
        gb.add_box(group_dir, file, dict(zip(gb.COORDS, coords), part="", color=""))
    state["g_note"] = f"{len(found)} neue Box(en) vorgeschlagen mit {method}."
    state[f"g_edit_{file}"] = next_without_part(file, -1)
    state["g_round"] += 1


def delete_unlabeled(file: str):
    gb.set_boxes(group_dir, file, [b for b in gb.load_boxes(group_dir).get(file, []) if b["part"]])
    state[f"g_edit_{file}"] = 0
    state["g_round"] += 1


def delete_box(file: str, idx: int):
    file_boxes = gb.load_boxes(group_dir).get(file, [])
    if 0 <= idx < len(file_boxes):
        file_boxes.pop(idx)
        gb.set_boxes(group_dir, file, file_boxes)
    state[f"g_edit_{file}"] = 0
    state["g_round"] += 1


def choose_part(part: str):
    state["g_part"] = part


def toggle_done(file: str):
    gb.set_done(group_dir, file, state[f"g_done_{file}"])


def label(name: str) -> str:
    mark = "  ✓ fertig" if name in done else ""
    return f"{name} · {len(boxes.get(name, []))} Boxen{mark}"


with st.sidebar:
    st.header("Fortschritt")
    st.metric("Fertig markierte Fotos", f"{len(done & set(names))} / {len(names)}")
    st.metric("Boxen insgesamt", sum(len(boxes.get(n, [])) for n in names))

file = names[state["g_idx"]]
file_boxes = boxes.get(file, [])
edit_key = f"g_edit_{file}"
if state.get(edit_key, 0) > len(file_boxes):
    state[edit_key] = 0
editing = state.get(edit_key, 0)

st.title("Gruppen markieren")
c1, c2, c3 = st.columns([1, 4, 1])
c1.button("← Zurück", on_click=go_to, args=(state["g_idx"] - 1,), width="stretch")
pick_key = f"g_pick_{state['g_round']}"
c2.selectbox("Foto", [label(n) for n in names], index=state["g_idx"], key=pick_key,
             on_change=pick_photo, args=(pick_key,), label_visibility="collapsed")
c3.button("Weiter →", on_click=go_to, args=(state["g_idx"] + 1,), width="stretch")

img = view_image(str(group_dir / file), view_size)
w, h = img.size
fig = go.Figure(go.Image(z=np.asarray(img), hoverinfo="skip"))
for i, b in enumerate(file_boxes, 1):
    color = "yellow" if i == editing else "red"
    fig.add_shape(type="rect", x0=b["x_min"] * w, y0=b["y_min"] * h, x1=b["x_max"] * w, y1=b["y_max"] * h,
                  line=dict(color=color, width=4 if i == editing else 2))
    fig.add_annotation(x=b["x_min"] * w, y=b["y_min"] * h, text=f"{i} {b['part']}", showarrow=False,
                       xanchor="left", yanchor="bottom", font=dict(color="black" if i == editing else "white", size=12),
                       bgcolor=color)
fig.update_layout(dragmode="select", width=w, height=h, margin=dict(l=0, r=0, t=0, b=0),
                  newselection=dict(line=dict(color="lime", width=2)))
fig.update_xaxes(visible=False, range=[0, w])
fig.update_yaxes(visible=False, range=[h, 0])

controls = st.container()
event = st.plotly_chart(fig, key=f"g_plot_{file}_{state['g_round']}", on_select="rerun",
                        selection_mode="box", width="content", config={"displayModeBar": False})

selected = event.selection.box if event else []
new = None
if selected:
    xs, ys = sorted(selected[-1]["x"]), sorted(selected[-1]["y"])
    coords = (max(xs[0] / w, 0.0), max(ys[0] / h, 0.0), min(xs[1] / w, 1.0), min(ys[1] / h, 1.0))
    if coords[2] - coords[0] > 0.003 and coords[3] - coords[1] > 0.003:
        new = coords

with controls:
    st.caption("Teil und Farbe wählen, im Bild ein Rechteck um den Stein ziehen, dann „Box hinzufügen“. "
               "Passt das Bild nicht ins Fenster, links die Anzeigegröße verkleinern.")
    p1, p2, p3 = st.columns([3, 3, 1], vertical_alignment="bottom")
    p1.selectbox("Teil", parts, index=None, key="g_part", placeholder="Nummer eingeben …")
    with p2.popover("Teil mit Bild wählen", width="stretch"):
        query = st.text_input("Filter", key="g_filter", placeholder="Nummer filtern, z. B. 30")
        shown = [p for p in parts if query.strip() in p]
        for start in range(0, len(shown), PICK_COLS):
            for col, part in zip(st.columns(PICK_COLS), shown[start:start + PICK_COLS]):
                with col:
                    preview = part_image(str(render_dir), str(sorted_dir), part)
                    if preview is not None:
                        st.image(preview, width="stretch")
                    st.button(part, key=f"g_choose_{part}", on_click=choose_part, args=(part,), width="stretch")
    if state.get("g_part"):
        preview = part_image(str(render_dir), str(sorted_dir), state["g_part"])
        if preview is not None:
            p3.image(preview, width=56)
    k2, k3 = st.columns([3, 4], vertical_alignment="bottom")
    k2.selectbox("Farbe", colors, index=None, key="g_color", placeholder="Farbe wählen …")
    k3.selectbox(
        "Box bearbeiten", list(range(len(file_boxes) + 1)), key=edit_key,
        format_func=lambda i: "– keine, neue Box setzen –" if i == 0 else
        f"Box {i} · {file_boxes[i - 1]['part'] or '?'} {file_boxes[i - 1]['color']}",
    )
    if editing:
        idx = editing - 1
        b = file_boxes[idx]
        x0, y0, x1, y1 = b["x_min"] * w, b["y_min"] * h, b["x_max"] * w, b["y_max"] * h
        m = 0.15 * max(x1 - x0, y1 - y0)
        z1, z2 = st.columns([1, 3], vertical_alignment="center")
        z1.image(img.crop((max(0, x0 - m), max(0, y0 - m), min(w, x1 + m), min(h, y1 + m))), width=140)
        z2.markdown(f"**Box {editing}** · Teil: **{b['part'] or 'noch keins'}** · Farbe: {b['color'] or '–'}  \n"
                    "Teil und Farbe oben wählen, dann „Teil/Farbe übernehmen“. Danach springt die Auswahl "
                    "zur nächsten Box ohne Teil.")
        e1, e2, e3 = st.columns(3)
        e1.button("Position ersetzen", type="primary", disabled=not new, on_click=replace_position,
                  args=(file, idx, new), width="stretch",
                  help="Erst im Bild ein neues Rechteck um den Stein ziehen")
        e2.button("Teil/Farbe übernehmen", on_click=apply_labels, args=(file, idx), width="stretch",
                  help="Setzt Teil und Farbe von oben für diese Box")
        e3.button("Box löschen", on_click=delete_box, args=(file, idx), width="stretch")
        st.caption(f"Box {editing} ist im Bild gelb markiert.")
    else:
        a1, a2, a3 = st.columns(3)
        if new:
            a1.button("Box hinzufügen", type="primary", on_click=add_current_box, args=(file, new), width="stretch")
        else:
            a1.button("Erst Rechteck ziehen", disabled=True, width="stretch")
        a2.button("↶ Letzte Box entfernen", on_click=delete_box, args=(file, len(file_boxes) - 1),
                  disabled=not file_boxes, width="stretch")
        a3.button("Boxen vorschlagen", on_click=suggest, args=(file,), width="stretch",
                  help="Setzt mit FastSAM automatisch Boxen um noch nicht markierte Steine (ohne Teil). "
                       "Beim ersten Mal wird das Modell (ca. 23 MB) geladen bzw. heruntergeladen.")
    if note := state.pop("g_note", None):
        st.info(note)
    unlabeled = sum(1 for b in file_boxes if not b["part"])
    if unlabeled:
        u1, u2 = st.columns([3, 1], vertical_alignment="center")
        u1.warning(f"{unlabeled} Box(en) ohne Teil. Unter „Box bearbeiten“ zuweisen oder löschen.")
        u2.button("Alle ohne Teil löschen", on_click=delete_unlabeled, args=(file,), width="stretch")

st.subheader(f"Boxen auf diesem Foto ({len(file_boxes)})")
table = pd.DataFrame(
    [{"Nr": i, "Teil": b["part"] or None, "Farbe": b["color"] or None, **{k: b[k] for k in gb.COORDS}}
     for i, b in enumerate(file_boxes, 1)],
    columns=["Nr", "Teil", "Farbe", *gb.COORDS],
)
t1, t2 = st.columns([3, 2])
with t1:
    edited = st.data_editor(
        table, key=f"g_table_{file}_{state['g_round']}", num_rows="delete", hide_index=True,
        column_order=["Nr", "Teil", "Farbe"], disabled=["Nr"],
        column_config={
            "Teil": st.column_config.SelectboxColumn("Teil", options=parts),
            "Farbe": st.column_config.SelectboxColumn("Farbe", options=colors),
        },
    )
with t2:
    changed = not edited[["Teil", "Farbe", *gb.COORDS]].fillna("").equals(
        table[["Teil", "Farbe", *gb.COORDS]].fillna(""))
    if changed and st.button("Änderungen speichern", type="primary", width="stretch"):
        gb.set_boxes(group_dir, file, [
            {**{k: float(r[k]) for k in gb.COORDS}, "part": r["Teil"] or "", "color": r["Farbe"] or ""}
            for _, r in edited.iterrows()
        ])
        state["g_round"] += 1
        st.rerun()
    st.caption("Teil oder Farbe in der Tabelle ändern oder Zeilen löschen (anhaken, Papierkorb), dann speichern.")
    st.checkbox("Foto vollständig markiert", value=file in done, key=f"g_done_{file}",
                on_change=toggle_done, args=(file,))
