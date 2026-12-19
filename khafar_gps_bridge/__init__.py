# -*- coding: utf-8 -*-
"""جسر موقع خفيف: يقرأ نتيجة الرصد من sessionStorage دون تغيير رابط الصفحة."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).resolve().parent
_gps_bridge = components.declare_component("khafar_gps_bridge", path=str(_COMPONENT_DIR))


def gps_bridge(*, key: str = "khafar_gps_bridge", default: Any = None):
    """يعيد إحداثيات الرصد أو إشارة انتهاء المحاولة التلقائية."""
    return _gps_bridge(key=key, default=default)
