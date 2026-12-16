# -*- coding: utf-8 -*-
"""مكوّن مزامنة جهاز خفيف: localStorage + IndexedDB + Cookie — بدون توجيه الرابط الأعلى."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_device_sync = components.declare_component("khafar_device_sync", path=str(_COMPONENT_DIR))


def device_sync(
    *,
    payload: dict | None = None,
    save_nonce: int = 0,
    wipe: bool = False,
    key: str = "khafar_device_sync",
    default: Any = None,
):
    """يعيد كائن الجهاز المحفوظ في المتصفح بعد أول تحميل أو عند تغيّر save_nonce."""
    return _device_sync(
        payload=payload if isinstance(payload, dict) else {},
        save_nonce=int(save_nonce or 0),
        wipe=bool(wipe),
        key=key,
        default=default,
    )
