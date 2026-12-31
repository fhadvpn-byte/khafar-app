from __future__ import annotations

import streamlit as st
from streamlit.delta_generator import DeltaGenerator as DG

_POS_SEL_ARGS = ("format_func", "key", "help", "on_change", "args", "kwargs")

if not hasattr(DG, "_kh_native_dg_selectbox"):
    _base_sel = DG.selectbox
    for _attr in ("_ks", "_kh_bail_raw_sel", "_kh_med_prev_sel"):
        _cand = getattr(DG, _attr, None)
        if callable(_cand):
            _base_sel = _cand
            break
    DG._kh_native_dg_selectbox = _base_sel

if not hasattr(DG, "_kh_native_dg_button"):
    _base_btn = getattr(DG, "_kh_bail_raw_btn", None)
    DG._kh_native_dg_button = _base_btn if callable(_base_btn) else DG.button

if not hasattr(DG, "_kh_sel_hooks"):
    DG._kh_sel_hooks = {}

if not hasattr(DG, "_kh_btn_lbl_hooks"):
    DG._kh_btn_lbl_hooks = {}


def _unified_dg_selectbox(self, label, options=(), index=0, *a, **kw):
    if a and len(a) <= len(_POS_SEL_ARGS) and not any(n in kw for n in _POS_SEL_ARGS[: len(a)]):
        kw = dict(kw)
        for _n, _v in zip(_POS_SEL_ARGS, a):
            kw[_n] = _v
        a = ()

    key_str = str(kw.get("key") or "")
    if key_str.startswith("_sff_"):
        return DG._kh_native_dg_selectbox(self, label, options, index, *a, **kw)

    hooks = dict(getattr(DG, "_kh_sel_hooks", {}))
    ctxs = {}
    for h_name in sorted(hooks.keys()):
        pre_fn = hooks[h_name][0]
        if callable(pre_fn):
            try:
                options, index, kw, ctx = pre_fn(options, index, kw)
            except Exception:
                ctx = None
            ctxs[h_name] = ctx

    ret = DG._kh_native_dg_selectbox(self, label, options, index, *a, **kw)

    for h_name in sorted(hooks.keys()):
        post_fn = hooks[h_name][1]
        if callable(post_fn):
            try:
                ret = post_fn(ret, options, kw, ctxs.get(h_name))
            except Exception:
                pass
    return ret


def _unified_dg_button(self, label, *a, **kw):
    if isinstance(label, str) and not str(kw.get("key") or "").startswith("_sff_"):
        for h_name in sorted(getattr(DG, "_kh_btn_lbl_hooks", {}).keys()):
            fn = DG._kh_btn_lbl_hooks[h_name]
            if callable(fn):
                try:
                    label = fn(label)
                except Exception:
                    pass
    return DG._kh_native_dg_button(self, label, *a, **kw)


def install_widget_hub() -> None:
    if DG.selectbox is not _unified_dg_selectbox:
        DG.selectbox = _unified_dg_selectbox
    if hasattr(st, "_main"):
        st.selectbox = st._main.selectbox

    if DG.button is not _unified_dg_button:
        DG.button = _unified_dg_button
    if hasattr(st, "_main"):
        st.button = st._main.button


def register_selectbox_hook(name: str, pre_fn=None, post_fn=None) -> None:
    DG._kh_sel_hooks[str(name)] = (pre_fn, post_fn)
    install_widget_hub()


def register_button_label_hook(name: str, lbl_fn) -> None:
    DG._kh_btn_lbl_hooks[str(name)] = lbl_fn
    install_widget_hub()


install_widget_hub()
