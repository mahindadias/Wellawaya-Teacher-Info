import html
import io
from datetime import date
import gspread
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from google.oauth2.service_account import Credentials

st.set_page_config(
    page_title="වැල්ලවාය ගුරු නාමලේඛනය සහ Attachment System",
    page_icon="📋",
    layout="wide",
)

SHEET_NAME = "guru thorathuru systam 12-20 - Normalized"
TEACHERS_WORKSHEET = "Teachers"
ATTACHMENTS_WORKSHEET = "Attachments"

TRANSFER_TYPES = [
    "ස්ථිර මාරුවීම (Permanent Transfer)",
    "අනියුක්ත කිරීම (Attachment)",
    "අනියුක්තය දීර්ඝ කිරීම (Attachment Extension)",
    "වැඩබලන පත්වීම (Acting Appointment)",
    "වෙනත් කාර්යාලීය යෙදවීම (Special Duty)",
]

DEFAULT_FIELDS = [
    "Census_No",
    "Division",
    "School",
    "Teacher_Name",
    "NIC",
    "Appointment_Subject",
    "Appointment_Subject_Other",
    "Other_Subject_1",
    "Other_Subject_2",
    "Other_Subject_3",
    "Total_Service_Duration",
    "School_Service_Duration",
    "Transfer_Request",
]

ATTACHMENT_HEADERS = [
    "Timestamp_Date",
    "Transfer_Type",
    "Census_No",
    "NIC",
    "Teacher_Name",
    "Division",
    "Current_School",
    "Target_School_Or_Office",
    "Zone_Or_Province",
    "Start_Date",
    "End_Date",
    "Letter_Ref",
    "Letter_Date",
    "Remarks",
]

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def load_gcp_credentials() -> Credentials:
    if "gcp_service_account" not in st.secrets:
        raise RuntimeError("Secrets වල [gcp_service_account] හමු නොවීය.")

    info = dict(st.secrets["gcp_service_account"])
    private_key = info.get("private_key", "")
    if isinstance(private_key, str):
        private_key = (
            private_key.replace("\r\n", "\n")
            .replace("\\r\\n", "\n")
            .replace("\\n", "\n")
            .strip()
        )
        if private_key and not private_key.endswith("\n"):
            private_key += "\n"
        info["private_key"] = private_key

    return Credentials.from_service_account_info(info, scopes=SCOPES)


def get_spreadsheet():
    creds = load_gcp_credentials()
    client = gspread.authorize(creds)
    return client.open(SHEET_NAME)


def get_or_create_worksheet(title: str, headers: list[str] | None = None):
    ss = get_spreadsheet()
    try:
        return ss.worksheet(title)
    except gspread.WorksheetNotFound:
        if headers:
            ws = ss.add_worksheet(title=title, rows=1000, cols=max(20, len(headers)))
            ws.append_row(headers, value_input_option="USER_ENTERED")
            return ws
        return ss.sheet1


@st.cache_data(ttl=120, show_spinner="Google Sheet දත්ත ලබාගනිමින් පවතී...")
def load_teachers_df() -> tuple[pd.DataFrame, list[str]]:
    ws = get_or_create_worksheet(TEACHERS_WORKSHEET)
    values = ws.get_all_values()
    if not values:
        return pd.DataFrame(), DEFAULT_FIELDS

    headers = [str(h).strip() for h in values[0]]
    rows = values[1:]
    normalized_rows = []

    for idx, row in enumerate(rows, start=2):
        padded = list(row) + [""] * max(0, len(headers) - len(row))
        padded = padded[: len(headers)]
        if not any(str(c).strip() for c in padded):
            continue
        rec = {headers[i]: str(padded[i]).strip() for i in range(len(headers))}
        rec["_row_num"] = idx
        normalized_rows.append(rec)

    df = pd.DataFrame(normalized_rows)
    if df.empty:
        df = pd.DataFrame(columns=headers + ["_row_num"])
    return df, headers


@st.cache_data(ttl=120, show_spinner="Attachment වාර්තා ලබාගනිමින් පවතී...")
def load_attachments_df() -> pd.DataFrame:
    ws = get_or_create_worksheet(ATTACHMENTS_WORKSHEET, ATTACHMENT_HEADERS)
    values = ws.get_all_values()
    if len(values) <= 1:
        return pd.DataFrame(columns=ATTACHMENT_HEADERS + ["_row_num"])

    headers = [str(h).strip() for h in values[0]]
    normalized_rows = []
    for idx, row in enumerate(values[1:], start=2):
        padded = list(row) + [""] * max(0, len(headers) - len(row))
        padded = padded[: len(headers)]
        if not any(str(c).strip() for c in padded):
            continue
        rec = {headers[i]: str(padded[i]).strip() for i in range(len(headers))}
        rec["_row_num"] = idx
        normalized_rows.append(rec)

    if not normalized_rows:
        return pd.DataFrame(columns=headers + ["_row_num"])
    return pd.DataFrame(normalized_rows)


def build_excel_bytes(df: pd.DataFrame, paper_mode: str, sheet_label: str = "Report") -> bytes:
    clean_df = df.drop(columns=["_row_num"], errors="ignore")
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        clean_df.to_excel(writer, index=False, sheet_name=sheet_label[:31])
        ws = writer.sheets[sheet_label[:31]]
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = (
            ws.PAPERSIZE_A4 if "A4" in paper_mode else ws.PAPERSIZE_A3
        )
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    return buffer.getvalue()


def build_printable_html(df: pd.DataFrame, paper_mode: str, title: str) -> str:
    clean_df = df.drop(columns=["_row_num"], errors="ignore")
    page_size = "A4 landscape" if "A4" in paper_mode else "A3 landscape"
    font_size = "10px" if "A4" in paper_mode else "8.5px"

    ths = "".join(f"<th>{html.escape(str(col))}</th>" for col in clean_df.columns)
    trs = []
    for idx, (_, row) in enumerate(clean_df.iterrows(), start=1):
        tds = f"<td>{idx}</td>" + "".join(
            f"<td>{html.escape(str(row[col]))}</td>" for col in clean_df.columns
        )
        trs.append(f"<tr>{tds}</tr>")

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8" />
    <style>
      @page {{ size: {page_size}; margin: 8mm; }}
      body {{ font-family: 'Noto Sans Sinhala', Arial, sans-serif; margin: 0; padding: 8px; }}
      .header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
      h3 {{ margin: 0; font-size: 14px; }}
      .btn-print {{
        background: #0f766e; color: white; border: none; padding: 6px 14px;
        border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: bold;
      }}
      table {{ border-collapse: collapse; width: 100%; font-size: {font_size}; }}
      th, td {{ border: 1px solid #333; padding: 3px 5px; text-align: left; vertical-align: top; }}
      th {{ background-color: #f1f5f9; font-weight: bold; }}
      @media print {{ .no-print {{ display: none !important; }} }}
    </style>
    </head>
    <body>
      <div class="header">
        <h3>{html.escape(title)} (වාර්තා ගණන: {len(clean_df)})</h3>
        <button class="btn-print no-print" onclick="window.print()">🖨️ දැන් Print කරන්න</button>
      </div>
      <table>
        <thead><tr><th>#</th>{ths}</tr></thead>
        <tbody>{"".join(trs)}</tbody>
      </table>
    </body>
    </html>
    """


st.title("📋 වැල්ලවාය ගුරු නාමලේඛනය, Attachment Form සහ Print")

top_left, top_right = st.columns([3, 1])
with top_right:
    if st.button("🔄 Sheet Reload", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

try:
    df, headers = load_teachers_df()
    att_df = load_attachments_df()
except Exception as e:
    st.error(f"Google Sheet සම්බන්ධ වීමේ දෝෂයක්: {e}")
    st.stop()

data_cols = [c for c in headers if c != "_row_num"]

school_list = (
    sorted([s for s in df["School"].astype(str).unique() if s])
    if (not df.empty and "School" in df.columns)
    else []
)

tab_list, tab_attach, tab_add, tab_edit = st.tabs(
    [
        "📊 නාමලේඛනය සහ Print/Download",
        "📝 Attachment / Transfer Form",
        "➕ අලුත් ගුරුවරයෙක් (Teachers)",
        "✏️ Edit / Delete (Teachers)",
    ]
)

# ---------------------------------------------------------
# TAB 1: List, Filter, Print & Download
# ---------------------------------------------------------
with tab_list:
    if df.empty:
        st.warning("Teachers sheet එකේ දත්ත හමු නොවීය.")
    else:
        total_count = len(df)
        filtered_df = df.copy()

        f1, f2, f3, f4 = st.columns(4)

        def apply_filter(col_ui, col_name: str, label: str):
            global filtered_df
            if col_name in filtered_df.columns:
                options = ["සියල්ල"] + sorted(
                    [v for v in filtered_df[col_name].astype(str).unique() if v]
                )
                selected = col_ui.selectbox(label, options)
                if selected != "සියල්ල":
                    filtered_df = filtered_df[filtered_df[col_name] == selected]

        apply_filter(f1, "Division", "කොට්ඨාසය")
        apply_filter(f2, "School", "ස්ථිර පාසල")
        apply_filter(f3, "Appointment_Subject", "පත්වීම් විෂය")
        apply_filter(f4, "Transfer_Request", "මාරුවීම් ඉල්ලුම්")

        fd1, fd2 = st.columns(2)
        field_choice = fd1.selectbox("Field එක තෝරන්න", ["(කිසිවක් නැත)"] + data_cols)

        if field_choice != "(කිසිවක් නැත)":
            field_vals = ["සියල්ල"] + sorted(
                [v for v in filtered_df[field_choice].astype(str).unique() if v]
            )
            val_choice = fd2.selectbox("තෝරාගත් Field අගය", field_vals)
            if val_choice != "සියල්ල":
                filtered_df = filtered_df[filtered_df[field_choice] == val_choice]
        else:
            fd2.selectbox("තෝරාගත් Field අගය", ["සියල්ල"], disabled=True)

        search_q = st.text_input(
            "පොදු සෙවුම (නම / NIC / පාසල / සංගණන / විෂය)",
            placeholder="සෙවීමට අකුරු හෝ අංකයක් ඇතුළත් කරන්න...",
        ).strip()

        if search_q:
            mask = pd.Series(False, index=filtered_df.index)
            for col in data_cols:
                if col in filtered_df.columns:
                    mask = mask | filtered_df[col].astype(str).str.contains(
                        search_q, case=False, na=False, regex=False
                    )
            filtered_df = filtered_df[mask]

        st.markdown(f"### හමුවූ වාර්තා: **{len(filtered_df)} / {total_count}**")

        st.divider()
        st.subheader("🖨️ Print / Download වාර්තා ලබාගැනීම")

        print_mode = st.radio(
            "Print ක්‍රමය තෝරන්න:",
            [
                "📄 A4 Landscape (තෝරාගත් Fields පමණක්)",
                "🗞️ A3 Landscape (මුළු Sheet එකම - සියලුම Fields)",
            ],
            horizontal=True,
        )

        available_defaults = [c for c in DEFAULT_FIELDS if c in data_cols] or data_cols
        if "A4" in print_mode:
            selected_fields = st.multiselect(
                "A4 Landscape Print සඳහා අවශ්‍ය Fields තෝරන්න:",
                options=data_cols,
                default=available_defaults,
            )
            cols_to_show = selected_fields if selected_fields else data_cols
            export_df = filtered_df[cols_to_show].copy()
        else:
            export_df = filtered_df[data_cols].copy()

        st.dataframe(export_df, use_container_width=True, height=380)

        dl1, dl2, dl3 = st.columns(3)
        csv_bytes = export_df.to_csv(index=False).encode("utf-8-sig")
        with dl1:
            st.download_button(
                label="⬇️ CSV බාගන්න (Sinhala Safe)",
                data=csv_bytes,
                file_name="wellawaya_teachers_report.csv",
                mime="text/csv",
                use_container_width=True,
            )

        try:
            xlsx_bytes = build_excel_bytes(export_df, print_mode, "Teachers")
            with dl2:
                st.download_button(
                    label="📊 Excel (.xlsx) බාගන්න",
                    data=xlsx_bytes,
                    file_name="wellawaya_teachers_report.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )
        except Exception as e:
            with dl2:
                st.warning(f"Excel export සඳහා openpyxl අවශ්‍යයි: {e}")

        with dl3:
            show_print_view = st.toggle("🖨️ Print Preview පෙන්වන්න", value=False)

        if show_print_view:
            st.info(
                "පහළ '🖨️ දැන් Print කරන්න' button එක ඔබන්න (හෝ Ctrl+P ඔබා Landscape / A4-A3 තෝරන්න)."
            )
            printable_html = build_printable_html(
                export_df,
                print_mode,
                "වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය - ගුරු නාමලේඛනය",
            )
            components.html(printable_html, height=520, scrolling=True)

# ---------------------------------------------------------
# TAB 2: Attachment / Transfer / Extension Form
# ---------------------------------------------------------
with tab_attach:
    st.subheader("📝 ගුරු Attachment / Extension / Transfer Form")

    teacher_options = ["(අතින් ඇතුළත් කරන්න)"]
    teacher_lookup = {}
    if not df.empty:
        for _, r in df.iterrows():
            label = (
                f"{r.get('Teacher_Name', '')} | NIC: {r.get('NIC', '')} | "
                f"Census: {r.get('Census_No', '')} | {r.get('School', '')}"
            )
            teacher_options.append(label)
            teacher_lookup[label] = r

    picked_teacher = st.selectbox("ගුරුවරයා තෝරන්න (Auto-fill)", teacher_options)
    prefill = teacher_lookup.get(picked_teacher, {})

    with st.form("attachment_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        transfer_type = c1.selectbox("Transfer / Attachment වර්ගය", TRANSFER_TYPES)
        census_no = c2.text_input("Census_No", value=str(prefill.get("Census_No", "")))
        nic = c3.text_input("NIC", value=str(prefill.get("NIC", "")))

        c4, c5, c6 = st.columns(3)
        teacher_name = c4.text_input("Teacher_Name", value=str(prefill.get("Teacher_Name", "")))
        division = c5.text_input("Division", value=str(prefill.get("Division", "")))
        current_school = c6.text_input("Current_School", value=str(prefill.get("School", "")))

        c7, c8, c9 = st.columns(3)
        target_school_pick = c7.selectbox(
            "Target පාසල (ලැයිස්තුවෙන් තෝරන්න)",
            ["(පහළ කොටුවේ අතින් ලියන්න)"] + school_list,
        )
        target_custom = c8.text_input("Target School / Office (අතින් ලියන්න)")
        zone_province = c9.text_input("Zone / Province (අවශ්‍ය නම්)")

        d1, d2, d3, d4 = st.columns(4)
        start_date = d1.date_input("Start_Date", value=date.today())
        end_date = d2.date_input("End_Date", value=date.today())
        letter_ref = d3.text_input("Letter_Ref")
        letter_date = d4.date_input("Letter_Date", value=date.today())

        remarks = st.text_area("Remarks / Notes")
        save_att = st.form_submit_button("💾 Attachment වාර්තාව Save කරන්න", use_container_width=True)

    if save_att:
        final_target = (
            target_custom.strip()
            if target_custom.strip()
            else (
                target_school_pick
                if target_school_pick != "(පහළ කොටුවේ අතින් ලියන්න)"
                else ""
            )
        )
        if not teacher_name.strip() and not nic.strip():
            st.error("ගුරුභවතාගේ නම හෝ NIC අංකය ඇතුළත් කරන්න.")
        else:
            try:
                ws_att = get_or_create_worksheet(ATTACHMENTS_WORKSHEET, ATTACHMENT_HEADERS)
                row_data = [
                    date.today().isoformat(),
                    transfer_type,
                    census_no.strip(),
                    nic.strip(),
                    teacher_name.strip(),
                    division.strip(),
                    current_school.strip(),
                    final_target,
                    zone_province.strip(),
                    start_date.isoformat(),
                    end_date.isoformat(),
                    letter_ref.strip(),
                    letter_date.isoformat(),
                    remarks.strip(),
                ]
                ws_att.append_row(row_data, value_input_option="USER_ENTERED")
                st.cache_data.clear()
                st.success("Attachment / Transfer වාර්තාව Google Sheet එකට Save වුණා!")
                st.rerun()
            except Exception as e:
                st.error(f"Save කිරීමේ දෝෂයක්: {e}")

    st.divider()
    st.markdown("### Saved Attachment / Transfer Records")
    clean_att_df = att_df.drop(columns=["_row_num"], errors="ignore")
    st.dataframe(clean_att_df, use_container_width=True, height=260)

    if not clean_att_df.empty:
        a_dl1, a_dl2 = st.columns(2)
        with a_dl1:
            st.download_button(
                "⬇️ Attachments CSV බාගන්න",
                data=clean_att_df.to_csv(index=False).encode("utf-8-sig"),
                file_name="wellawaya_attachments.csv",
                mime="text/csv",
                use_container_width=True,
            )
        try:
            att_xlsx = build_excel_bytes(clean_att_df, "A4 Landscape", "Attachments")
            with a_dl2:
                st.download_button(
                    "📊 Attachments Excel (.xlsx) බාගන්න",
                    data=att_xlsx,
                    file_name="wellawaya_attachments.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )
        except Exception:
            pass

        with st.expander("✏️ Attachment වාර්තාවක් Edit / Extend / Delete කරන්න"):
            att_opts = {}
            for _, r in att_df.iterrows():
                r_num = int(r["_row_num"])
                lbl = (
                    f"Row {r_num} | {r.get('Teacher_Name', '')} | "
                    f"{r.get('Transfer_Type', '')} | {r.get('End_Date', '')}"
                )
                att_opts[lbl] = r_num

            sel_att_lbl = st.selectbox("Attachment වාර්තාව තෝරන්න", list(att_opts.keys()))
            att_row_num = att_opts[sel_att_lbl]
            cur_att = att_df[att_df["_row_num"] == att_row_num].iloc[0]

            with st.form("edit_attachment_form"):
                e_cols = st.columns(2)
                upd_att = {}
                att_edit_cols = [c for c in ATTACHMENT_HEADERS if c in att_df.columns]
                for idx, col in enumerate(att_edit_cols):
                    upd_att[col] = e_cols[idx % 2].text_input(
                        col,
                        value=str(cur_att.get(col, "")),
                        key=f"att_edit_{att_row_num}_{col}",
                    )
                u1, u2 = st.columns(2)
                btn_att_upd = u1.form_submit_button("✏️ Attachment Update", use_container_width=True)
                btn_att_del = u2.form_submit_button("🗑️ Attachment Delete", use_container_width=True)

            if btn_att_upd:
                try:
                    ws_att = get_or_create_worksheet(ATTACHMENTS_WORKSHEET, ATTACHMENT_HEADERS)
                    row_vals = [str(upd_att.get(h, "")).strip() for h in att_edit_cols]
                    end_col = gspread.utils.rowcol_to_a1(1, len(att_edit_cols)).replace("1", "")
                    ws_att.update(
                        f"A{att_row_num}:{end_col}{att_row_num}",
                        [row_vals],
                        value_input_option="USER_ENTERED",
                    )
                    st.cache_data.clear()
                    st.success("Attachment වාර්තාව Update වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Update දෝෂයක්: {e}")

            if btn_att_del:
                try:
                    ws_att = get_or_create_worksheet(ATTACHMENTS_WORKSHEET, ATTACHMENT_HEADERS)
                    ws_att.delete_rows(att_row_num)
                    st.cache_data.clear()
                    st.success("Attachment වාර්තාව Delete වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Delete දෝෂයක්: {e}")

# ---------------------------------------------------------
# TAB 3: Add New Teacher Form (Teachers Sheet)
# ---------------------------------------------------------
with tab_add:
    st.subheader("➕ අලුත් ගුරුවරයෙක් ඇතුළත් කිරීමේ Form")
    with st.form("add_teacher_form", clear_on_submit=True):
        form_values = {}
        cols = st.columns(2)
        for i, col in enumerate(data_cols):
            target = cols[i % 2]
            form_values[col] = target.text_input(col, key=f"add_{col}")
        submitted = st.form_submit_button("💾 Google Sheet එකට Save කරන්න", use_container_width=True)

    if submitted:
        if not str(form_values.get("Teacher_Name", "")).strip() and not str(
            form_values.get("NIC", "")
        ).strip():
            st.error("අවම වශයෙන් ගුරුභවතාගේ නම හෝ NIC අංකය ඇතුළත් කරන්න.")
        else:
            try:
                ws = get_or_create_worksheet(TEACHERS_WORKSHEET)
                row_to_append = [str(form_values.get(h, "")).strip() for h in data_cols]
                ws.append_row(row_to_append, value_input_option="USER_ENTERED")
                st.cache_data.clear()
                st.success("අලුත් ගුරු වාර්තාව Google Sheet එකට සාර්ථකව Save වුණා!")
                st.rerun()
            except Exception as e:
                st.error(f"Save කිරීමේ දෝෂයක්: {e}")

# ---------------------------------------------------------
# TAB 4: Edit / Delete Teacher Form (Teachers Sheet)
# ---------------------------------------------------------
with tab_edit:
    st.subheader("✏️ පවතින ගුරු වාර්තාවක් Edit හෝ Delete කිරීම")
    if df.empty or "_row_num" not in df.columns:
        st.info("Edit කිරීමට වාර්තා නොමැත.")
    else:
        edit_search = st.text_input("සොයන්න (නම / NIC / Census_No)", key="edit_search_input").strip()
        candidate_df = df.copy()
        if edit_search:
            mask = pd.Series(False, index=candidate_df.index)
            for col in [c for c in ["Teacher_Name", "NIC", "Census_No", "School"] if c in candidate_df.columns]:
                mask = mask | candidate_df[col].astype(str).str.contains(
                    edit_search, case=False, na=False, regex=False
                )
            candidate_df = candidate_df[mask]

        if candidate_df.empty:
            st.warning("ගැළපෙන වාර්තාවක් හමු නොවීය.")
        else:
            options_map = {}
            for _, r in candidate_df.iterrows():
                row_num = int(r["_row_num"])
                label = (
                    f"Row {row_num} | {r.get('Teacher_Name', '')} | "
                    f"NIC: {r.get('NIC', '')} | {r.get('School', '')}"
                )
                options_map[label] = row_num

            selected_label = st.selectbox("වාර්තාව තෝරන්න", list(options_map.keys()))
            target_row_num = options_map[selected_label]
            current_row = df[df["_row_num"] == target_row_num].iloc[0]

            with st.form("edit_teacher_form"):
                updated_values = {}
                cols = st.columns(2)
                for i, col in enumerate(data_cols):
                    target = cols[i % 2]
                    updated_values[col] = target.text_input(
                        col,
                        value=str(current_row.get(col, "")),
                        key=f"edit_{target_row_num}_{col}",
                    )

                b_update, b_delete = st.columns(2)
                do_update = b_update.form_submit_button("✏️ Update කරන්න", use_container_width=True)
                do_delete = b_delete.form_submit_button("🗑️ Delete කරන්න", use_container_width=True)

            if do_update:
                try:
                    ws = get_or_create_worksheet(TEACHERS_WORKSHEET)
                    row_values = [str(updated_values.get(h, "")).strip() for h in data_cols]
                    end_col_letter = gspread.utils.rowcol_to_a1(1, len(data_cols)).replace("1", "")
                    ws.update(
                        f"A{target_row_num}:{end_col_letter}{target_row_num}",
                        [row_values],
                        value_input_option="USER_ENTERED",
                    )
                    st.cache_data.clear()
                    st.success(f"Row {target_row_num} සාර්ථකව Update වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Update කිරීමේ දෝෂයක්: {e}")

            if do_delete:
                try:
                    ws = get_or_create_worksheet(TEACHERS_WORKSHEET)
                    ws.delete_rows(target_row_num)
                    st.cache_data.clear()
                    st.success(f"Row {target_row_num} Delete වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Delete කිරීමේ දෝෂයක්: {e}")
