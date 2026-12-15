"""Keşan haritası bileşeni (Leaflet). Makineye tıklanınca {"code": ..., "nonce": ...} döndürür."""

from pathlib import Path

import streamlit.components.v1 as components

_PATH = Path(__file__).resolve().parent.parent / "bilesenler" / "kesan_harita"
_component = components.declare_component("kesan_harita", path=str(_PATH))


def kesan_harita(machines: list[dict], theme: str = "acik", height: int = 560, key: str = "kesan_harita"):
    """machines: autosim.machine_overview() çıktısı (JSON'a çevrilebilir alanlarla)."""
    rows = []
    for m in machines:
        rows.append({"code": m["code"], "name": m["name"], "place": m["place"], "lat": m["lat"], "lon": m["lon"],
                     "today": int(m["today"]), "fill": float(min(m["fill"], 1.0)), "alert": bool(m["alert"]),
                     "last_id": m["last_id"], "last": m["last"], "label_left": m["code"] == "KN-03"})
    return _component(machines=rows, theme=theme, height=height, key=key, default=None)
