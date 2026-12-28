# -*- coding: utf-8 -*-
"""مزامنة محاضر الميدان الجبلي من جسر KhafarAndroid إلى Streamlit — شاشة فقط."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_offline_sync = components.declare_component("khafar_offline_sync", path=str(_COMPONENT_DIR))


def offline_sync(
    *,
    mark_ids: list[str] | None = None,
    mark_nonce: int = 0,
    key: str = "khafar_offline_sync",
    default: Any = None,
):
    """يعيد المحاضر المعلّقة من KhafarAndroid.getPendingOfflineRecords()."""
    return _offline_sync(
        mark_ids=list(mark_ids or []),
        mark_nonce=int(mark_nonce or 0),
        key=key,
        default=default,
    )
