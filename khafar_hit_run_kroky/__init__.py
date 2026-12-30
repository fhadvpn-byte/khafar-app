# -*- coding: utf-8 -*-
"""استوديو كروكي صدم وهروب ثنائي الاتجاه — الرسم في المتصفح بلا مكتبات خارجية."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_kroky = components.declare_component("khafar_hit_run_kroky", path=str(_COMPONENT_DIR))


def hit_run_kroky(
    *,
    scene_json: str = "",
    png: str = "",
    reporter_label: str = "مركبة المبلّغ",
    flee_label: str = "المركبة الهاربة",
    reporter_kind: str = "",
    flee_kind: str = "",
    accident_kind: str = "",
    flee_dir: str = "",
    road_name: str = "",
    locked: bool = False,
    key: str = "khafar_hit_run_kroky",
    default: Any = None,
):
    """يعيد scene_json وصورة PNG مضغوطة بعد كل تعديل مكتمل على اللوحة."""
    return _kroky(
        scene_json=str(scene_json or ""),
        png=str(png or ""),
        reporter_label=str(reporter_label or "مركبة المبلّغ"),
        flee_label=str(flee_label or "المركبة الهاربة"),
        reporter_kind=str(reporter_kind or ""),
        flee_kind=str(flee_kind or ""),
        accident_kind=str(accident_kind or ""),
        flee_dir=str(flee_dir or ""),
        road_name=str(road_name or ""),
        locked=bool(locked),
        key=key,
        default=default,
        height=860,
    )
