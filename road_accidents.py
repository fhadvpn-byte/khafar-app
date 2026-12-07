import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from datetime import date
import sqlite3
import json
import html

META_RECORDS_KEY = "khafar_road_accidents_v1"
META_ROADS_KEY = "khafar_road_custom_roads_v1"

DEFAULT_ROADS = [
    "طريق العارضة - أبو عريش",
    "طريق القاع - عبس",
    "طريق منتزه المطل",
    "الطريق العام - إشارة العارضة",
    "دوار بطحان",
    "دوار الإسكان",
    "دوار البير",
    "دوار المدفعية",
    "طريق العارضة - الحميراء",
    "طريق العارضة - جازان",
]

def _rerun():
    if hasattr(st, "rerun"):
        st.rerun()
    elif hasattr(st, "experimental_rerun"):
        st.experimental_rerun()

def _get_conn(db_path):
    target = db_path if db_path else "absher_road_accidents.db"
    conn = sqlite3.connect(target, timeout=15)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS khafar_stats_meta (key TEXT PRIMARY KEY, value TEXT)"
    )
    return conn

def _load_meta(db_path, key, default_val):
    conn = _get_conn(db_path)
    try:
        row = conn.execute(
            "SELECT value FROM khafar_stats_meta WHERE key=? LIMIT 1", (key,)
        ).fetchone()
        if row and row[0]:
            return json.loads(row[0])
        return default_val
    except Exception:
        return default_val
    finally:
        conn.close()

def _save_meta(db_path, key, payload):
    conn = _get_conn(db_path)
    try:
        conn.execute(
            "INSERT INTO khafar_stats_meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(payload, ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()

def classify_accident(deaths: int, injuries: int) -> str:
    if int(deaths) > 0:
        return "وفيات"
    if int(injuries) > 0:
        return "إصابات"
    return "تلفيات"

def get_roads_list(db_path):
    custom = _load_meta(db_path, META_ROADS_KEY, [])
    merged = list(DEFAULT_ROADS)
    for r in custom:
        if r and r not in merged:
            merged.append(r)
    return merged

def render_road_accidents(db_path=None, cloud_vault=None, current_officer_name=""):
    st.markdown("""
        <style>
        .ra-card {
            background-color: #FFFFFF;
            border: 2px solid #14532d;
            border-top: 6px solid #c5a059;
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 14px;
            direction: rtl;
            text-align: right;
            color: #111111;
        }
        .ra-gold {
            color: #9a7b2c;
            font-weight: bold;
        }
        </style>
    """, unsafe_allow_html=True)

    t_entry, t_report, t_manage = st.tabs([
        " رصد حادث يومي (أبشر)",
        " استعلام الطريق لمدير الإدارة",
        " السجل والتعديل"
    ])

    roads_list = get_roads_list(db_path)

    # ================= 1. تبويب رصد الحادث =================
    with t_entry:
        road_options = roads_list + ["طريق آخر (كتابة يدوية)"]
        sel_road = st.selectbox("الطريق / الموقع *", road_options, key="ra_sel_road")
        manual_road = ""
        if sel_road == "طريق آخر (كتابة يدوية)":
            manual_road = st.text_input("اكتب اسم الطريق بالتفصيل *", key="ra_manual_road")

        with st.form("ra_absher_entry_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                acc_date = st.date_input("تاريخ الحادث", value=date.today())
                absher_no = st.text_input("رقم الحادث المرصود في نظام أبشر *").strip()
            with c2:
                injuries_cnt = st.number_input("عدد المصابين في الحادث", min_value=0, step=1)
                deaths_cnt = st.number_input("عدد المتوفين في الحادث", min_value=0, step=1)

            notes = st.text_input("ملاحظات مختصرة (اختياري)")
            save_btn = st.form_submit_button(" حفظ الحادث في السجل اليومي")

            if save_btn:
                final_road = manual_road.strip() if sel_road == "طريق آخر (كتابة يدوية)" else sel_road
                if not absher_no:
                    st.error("يرجى إدخال رقم الحادث المرصود في نظام أبشر.")
                elif not final_road:
                    st.error("يرجى اختيار أو كتابة اسم الطريق.")
                else:
                    records = _load_meta(db_path, META_RECORDS_KEY, [])
                    existing_ids = {str(r.get("absher_no", "")).strip() for r in records}
                    if absher_no in existing_ids:
                        st.warning(f" رقم الحادث ({absher_no}) مسجل مسبقاً، لم يتم تكراره.")
                    else:
                        acc_type = classify_accident(int(deaths_cnt), int(injuries_cnt))
                        records.append({
                            "date": str(acc_date),
                            "absher_no": absher_no,
                            "road": final_road,
                            "injuries": int(injuries_cnt),
                            "deaths": int(deaths_cnt),
                            "type": acc_type,
                            "notes": notes.strip(),
                            "officer": str(current_officer_name or ""),
                        })
                        _save_meta(db_path, META_RECORDS_KEY, records)
                        st.success(f" تم حفظ حادث أبشر رقم ({absher_no}) على ({final_road})  التصنيف: {acc_type}")

        with st.expander(" إضافة طريق جديد للقائمة المعتمدة بشكل دائم"):
            new_road_name = st.text_input("اسم الطريق الجديد لإضافته للقائمة المنسدلة", key="ra_new_road_input").strip()
            if st.button("حفظ الطريق في القائمة", key="ra_add_road_btn"):
                if new_road_name:
                    custom = _load_meta(db_path, META_ROADS_KEY, [])
                    if new_road_name not in roads_list:
                        custom.append(new_road_name)
                        _save_meta(db_path, META_ROADS_KEY, custom)
                        st.success(f"تمت إضافة ({new_road_name}) للقائمة المعتمدة.")
                        _rerun()
                    else:
                        st.info("هذا الطريق موجود مسبقاً في القائمة.")

    # ================= 2. تبويب استعلام وتقارير المدير =================
    with t_report:
        records = _load_meta(db_path, META_RECORDS_KEY, [])
        if not records:
            st.info("لا توجد حوادث مرصودة حتى الآن. ابدأ بإدخال الحوادث من تبويب الرصد اليومي.")
        else:
            df = pd.DataFrame(records)
            df["injuries"] = pd.to_numeric(df["injuries"], errors="coerce").fillna(0).astype(int)
            df["deaths"] = pd.to_numeric(df["deaths"], errors="coerce").fillna(0).astype(int)
            df["type"] = [classify_accident(d, i) for d, i in zip(df["deaths"], df["injuries"])]
            df["date_dt"] = pd.to_datetime(df["date"], errors="coerce").dt.date

            recorded_roads = sorted(df["road"].dropna().unique().tolist())
            all_filter_roads = ["جميع الطرق (التقرير الشامل)"] + [r for r in roads_list if r in recorded_roads] + [r for r in recorded_roads if r not in roads_list]

            f1, f2 = st.columns([2, 2])
            with f1:
                q_road = st.selectbox("اختر الطريق المطلوب إحصائيته", all_filter_roads, key="ra_q_road")
            with f2:
                period_mode = st.radio(
                    "النطاق الزمني",
                    ["حوادث اليوم", "فترة محددة (من - إلى)", "كامل السجل"],
                    horizontal=True,
                    key="ra_period_mode"
                )

            if period_mode == "حوادث اليوم":
                start_d, end_d = date.today(), date.today()
            elif period_mode == "فترة محددة (من - إلى)":
                d1, d2 = st.columns(2)
                with d1:
                    start_d = st.date_input("من تاريخ", value=date.today(), key="ra_d_from")
                with d2:
                    end_d = st.date_input("إلى تاريخ", value=date.today(), key="ra_d_to")
            else:
                start_d = df["date_dt"].min() or date.today()
                end_d = df["date_dt"].max() or date.today()

            mask = (df["date_dt"] >= start_d) & (df["date_dt"] <= end_d)
            if q_road != "جميع الطرق (التقرير الشامل)":
                mask = mask & (df["road"] == q_road)

            sub = df[mask].sort_values(by="date", ascending=False)

            dmg_df = sub[sub["type"] == "تلفيات"]
            inj_df = sub[sub["type"] == "إصابات"]
            fat_df = sub[sub["type"] == "وفيات"]

            dmg_ids = " - ".join(dmg_df["absher_no"].astype(str).tolist()) or "لا يوجد"
            inj_ids = " - ".join(inj_df["absher_no"].astype(str).tolist()) or "لا يوجد"
            fat_ids = " - ".join(fat_df["absher_no"].astype(str).tolist()) or "لا يوجد"

            dmg_roads = " ، ".join(dmg_df["road"].unique().tolist()) or (q_road if q_road != "جميع الطرق (التقرير الشامل)" else "")
            inj_roads = " ، ".join(inj_df["road"].unique().tolist()) or (q_road if q_road != "جميع الطرق (التقرير الشامل)" else "")
            fat_roads = " ، ".join(fat_df["road"].unique().tolist()) or (q_road if q_road != "جميع الطرق (التقرير الشامل)" else "")

            inj_total = int(inj_df["injuries"].sum()) if not inj_df.empty else 0
            fat_deaths_total = int(fat_df["deaths"].sum()) if not fat_df.empty else 0
            fat_inj_total = int(fat_df["injuries"].sum()) if not fat_df.empty else 0

            fatal_lines = []
            for _, r_row in fat_df.iterrows():
                fatal_lines.append(
                    f" حادث أبشر رقم ({r_row['absher_no']}) | التاريخ: {r_row['date']} | الطريق: {r_row['road']} | "
                    f"المتوفين: ({r_row['deaths']}) | المصابين في نفس الحادث: ({r_row['injuries']})"
                )
            fatal_details_text = "\n".join(fatal_lines) if fatal_lines else "لا توجد حوادث وفيات في هذه الفترة"

            st.markdown(f"""
            <div class="ra-card">
                <h4 style="color:#14532d; margin-top:0;">إحصائية الحوادث المرورية  {html.escape(q_road)}</h4>
                <p class="ra-gold">الفترة من: {start_d} إلى: {end_d} | إجمالي الحوادث المرصودة: ({len(sub)})</p>
                <hr style="border-color:#c5a059;">
                <p><b>. حوادث التلفيات:</b> ({len(dmg_df)}) حادث | <b>الطريق:</b> {html.escape(dmg_roads)}<br>
                <span>أرقام الحوادث في نظام أبشر: <b>{html.escape(dmg_ids)}</b></span></p>
                <p><b>. حوادث الإصابات:</b> ({len(inj_df)}) حادث | <b>عدد المصابين:</b> ({inj_total}) مصاب | <b>الطريق:</b> {html.escape(inj_roads)}<br>
                <span>أرقام الحوادث في نظام أبشر: <b>{html.escape(inj_ids)}</b></span></p>
                <p><b>. حوادث الوفيات:</b> ({len(fat_df)}) حادث | <b>عدد المتوفين:</b> ({fat_deaths_total}) متوفى | <b>عدد المصابين في حوادث الوفيات:</b> ({fat_inj_total}) مصاب | <b>الطريق:</b> {html.escape(fat_roads)}<br>
                <span>أرقام الحوادث في نظام أبشر: <b>{html.escape(fat_ids)}</b></span></p>
            </div>
            """, unsafe_allow_html=True)

            if not fat_df.empty:
                st.markdown("**تفصيل حوادث الوفيات (كل حادث على حدة):**")
                for ln in fatal_lines:
                    st.write(ln)

            if not sub.empty:
                st.markdown("** جدول التجميع اليومي للحوادث حسب الطريق:**")
                daily_rows = []
                for (d_val, r_val), grp in sub.groupby(["date", "road"], sort=False):
                    g_dmg = grp[grp["type"] == "تلفيات"]
                    g_inj = grp[grp["type"] == "إصابات"]
                    g_fat = grp[grp["type"] == "وفيات"]
                    daily_rows.append({
                        "التاريخ": d_val,
                        "الطريق": r_val,
                        "عدد التلفيات": len(g_dmg),
                        "حوادث الإصابات": len(g_inj),
                        "عدد المصابين": int(g_inj["injuries"].sum()) if not g_inj.empty else 0,
                        "حوادث الوفيات": len(g_fat),
                        "عدد المتوفين": int(g_fat["deaths"].sum()) if not g_fat.empty else 0,
                        "المصابين بحوادث الوفيات": int(g_fat["injuries"].sum()) if not g_fat.empty else 0,
                        "أرقام أبشر": " - ".join(grp["absher_no"].astype(str).tolist()),
                    })
                st.dataframe(pd.DataFrame(daily_rows), use_container_width=True)

            summary_text = (
                f"إحصائية الحوادث المرورية - قسم مرور محافظة العارضة\n"
                f"الطريق / النطاق: {q_road}\n"
                f"الفترة: من {start_d} إلى {end_d} | إجمالي الحوادث: ({len(sub)})\n"
                f"----------------------------------------\n"
                f"1) حوادث التلفيات: ({len(dmg_df)})\n"
                f"   - الطريق: {dmg_roads}\n"
                f"   - أرقام أبشر: [{dmg_ids}]\n\n"
                f"2) حوادث الإصابات: ({len(inj_df)})\n"
                f"   - الطريق: {inj_roads}\n"
                f"   - عدد المصابين: ({inj_total})\n"
                f"   - أرقام أبشر: [{inj_ids}]\n\n"
                f"3) حوادث الوفيات: ({len(fat_df)})\n"
                f"   - الطريق: {fat_roads}\n"
                f"   - عدد المتوفين: ({fat_deaths_total}) | عدد المصابين في الحادث: ({fat_inj_total})\n"
                f"   - أرقام أبشر: [{fat_ids}]\n"
                f"----------------------------------------\n"
                f"تفصيل حوادث الوفيات:\n{fatal_details_text}"
            )
            st.markdown("** بيان جاهز للنسخ الفوري (اضغط أيقونة النسخ أعلى يمين المربع):**")
            st.code(summary_text, language=None)

            with st.expander(" فتح نموذج الطباعة الرسمي A4 (خلفية بيضاء موفرة للحبر)"):
                rows_html = ""
                for idx, (_, r_item) in enumerate(sub.iterrows(), start=1):
                    rows_html += (
                        f"<tr>"
                        f"<td>{idx}</td>"
                        f"<td>{html.escape(str(r_item['date']))}</td>"
                        f"<td><b>{html.escape(str(r_item['absher_no']))}</b></td>"
                        f"<td>{html.escape(str(r_item['road']))}</td>"
                        f"<td>{html.escape(str(r_item['type']))}</td>"
                        f"<td>{int(r_item['injuries'])}</td>"
                        f"<td>{int(r_item['deaths'])}</td>"
                        f"</tr>"
                    )
                if not rows_html:
                    rows_html = "<tr><td colspan='7'>لا توجد حوادث مسجلة في هذه الفترة</td></tr>"

                print_doc = f"""
                <div dir="rtl" style="font-family: Tahoma, Arial, sans-serif; background:#FFFFFF; color:#111; padding:18px; border:2px solid #14532d; border-top:6px solid #c5a059;">
                    <style>
                        @media print {{ .no-print {{ display:none !important; }} body {{ background:#FFFFFF !important; }} }}
                        table.p-tbl {{ width:100%; border-collapse:collapse; margin-top:12px; font-size:13px; }}
                        table.p-tbl th {{ background:#FFFFFF; color:#14532d; border:1.5px solid #14532d; border-bottom:3px solid #c5a059; padding:7px; }}
                        table.p-tbl td {{ border:1px solid #888; padding:6px; text-align:center; }}
                    </style>
                    <div class="no-print" style="text-align:left; margin-bottom:10px;">
                        <button onclick="window.print()" style="background:#14532d; color:#fff; border:2px solid #c5a059; padding:8px 18px; border-radius:6px; cursor:pointer; font-weight:bold;">
                             طباعة الكشف الرسمي (A4)
                        </button>
                    </div>
                    <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #c5a059; padding-bottom:10px;">
                        <div style="line-height:1.6; font-weight:bold; color:#14532d; font-size:14px;">
                            المملكة العربية السعودية<br>وزارة الداخلية - الأمن العام<br>إدارة مرور منطقة جازان<br>قسم مرور محافظة العارضة - وحدة الحوادث
                        </div>
                        <div style="text-align:center;">
                            <h3 style="margin:0; color:#14532d;">بيان إحصائية الحوادث المرورية المرصودة في نظام أبشر</h3>
                            <p style="margin:5px 0 0 0; color:#9a7b2c; font-weight:bold;">الطريق: {html.escape(q_road)} | الفترة: {start_d} إلى {end_d}</p>
                        </div>
                    </div>
                    <table class="p-tbl">
                        <thead>
                            <tr>
                                <th>التصنيف</th>
                                <th>عدد الحوادث</th>
                                <th>التفاصيل البشرية</th>
                                <th>أرقام الحوادث في نظام أبشر</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td><b>حوادث التلفيات</b></td>
                                <td>{len(dmg_df)}</td>
                                <td>بدون إصابات</td>
                                <td>{html.escape(dmg_ids)}</td>
                            </tr>
                            <tr>
                                <td><b>حوادث الإصابات</b></td>
                                <td>{len(inj_df)}</td>
                                <td>عدد المصابين: ({inj_total})</td>
                                <td>{html.escape(inj_ids)}</td>
                            </tr>
                            <tr>
                                <td><b>حوادث الوفيات</b></td>
                                <td>{len(fat_df)}</td>
                                <td>المتوفين: ({fat_deaths_total}) | المصابين بالحادث: ({fat_inj_total})</td>
                                <td>{html.escape(fat_ids)}</td>
                            </tr>
                        </tbody>
                    </table>
                    <h4 style="color:#14532d; margin:16px 0 6px 0;">الكشف التفصيلي للحوادث:</h4>
                    <table class="p-tbl">
                        <thead>
                            <tr>
                                <th>م</th><th>التاريخ</th><th>رقم الحادث (أبشر)</th><th>الطريق</th><th>التصنيف</th><th>المصابين</th><th>المتوفين</th>
                            </tr>
                        </thead>
                        <tbody>{rows_html}</tbody>
                    </table>
                </div>
                """
                components.html(print_doc, height=540, scrolling=True)

    # ================= 3. تبويب السجل والتعديل والحذف =================
    with t_manage:
        records = _load_meta(db_path, META_RECORDS_KEY, [])
        if not records:
            st.info("السجل فارغ حالياً.")
        else:
            df_all = pd.DataFrame(records).sort_values(by="date", ascending=False)
            st.dataframe(df_all, use_container_width=True)

            absher_choices = ["اختر رقم الحادث..."] + [str(r.get("absher_no", "")) for r in records]
            edit_id = st.selectbox("اختر رقم حادث أبشر للتعديل أو الحذف", absher_choices, key="ra_edit_select")

            if edit_id != "اختر رقم الحادث...":
                target_rec = next((r for r in records if str(r.get("absher_no", "")) == edit_id), None)
                if target_rec:
                    with st.form("ra_edit_form"):
                        ec1, ec2 = st.columns(2)
                        with ec1:
                            cur_road = target_rec.get("road", roads_list[0])
                            e_roads = roads_list if cur_road in roads_list else [cur_road] + roads_list
                            new_r = st.selectbox("الطريق", e_roads, index=e_roads.index(cur_road))
                            new_d = st.date_input("التاريخ", value=pd.to_datetime(target_rec.get("date", str(date.today()))).date())
                        with ec2:
                            new_inj = st.number_input("عدد المصابين", min_value=0, step=1, value=int(target_rec.get("injuries", 0)))
                            new_fat = st.number_input("عدد المتوفين", min_value=0, step=1, value=int(target_rec.get("deaths", 0)))
                        new_notes = st.text_input("ملاحظات", value=str(target_rec.get("notes", "")))
                        upd_btn = st.form_submit_button(" حفظ التعديلات")

                        if upd_btn:
                            target_rec["road"] = new_r
                            target_rec["date"] = str(new_d)
                            target_rec["injuries"] = int(new_inj)
                            target_rec["deaths"] = int(new_fat)
                            target_rec["type"] = classify_accident(int(new_fat), int(new_inj))
                            target_rec["notes"] = new_notes.strip()
                            _save_meta(db_path, META_RECORDS_KEY, records)
                            st.success(f"تم تحديث بيانات الحادث رقم ({edit_id}).")
                            _rerun()

                    confirm_del = st.checkbox(f"تأكيد حذف الحادث رقم ({edit_id}) نهائياً", key="ra_del_chk")
                    if confirm_del and st.button(" تنفيذ الحذف", key="ra_del_btn"):
                        updated_list = [r for r in records if str(r.get("absher_no", "")) != edit_id]
                        _save_meta(db_path, META_RECORDS_KEY, updated_list)
                        st.success(f"تم حذف الحادث رقم ({edit_id}).")
                        _rerun()