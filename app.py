import io
import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

st.set_page_config(
    page_title="වැල්ලවාය ගුරු නාමලේඛනය",
    page_icon="📋",
    layout="wide",
)

SHEET_NAME = "guru thorathuru systam 12-20 - Normalized"
WORKSHEET_NAME = "Teachers"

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


def get_worksheet(sheet_name: str, worksheet_name: str):
    creds = load_gcp_credentials()
    client = gspread.authorize(creds)
    spreadsheet = client.open(sheet_name)
    try:
        return spreadsheet.worksheet(worksheet_name)
    except gspread.WorksheetNotFound:
        return spreadsheet.sheet1


@st.cache_data(ttl=120, show_spinner="Google Sheet දත්ත ලබාගනිමින් පවතී...")
def load_teachers_df(sheet_name: str, worksheet_name: str) -> tuple[pd.DataFrame, list[str]]:
    ws = get_worksheet(sheet_name, worksheet_name)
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


def build_excel_bytes(df: pd.DataFrame, paper_mode: str) -> bytes:
    clean_df = df.drop(columns=["_row_num"], errors="ignore")
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        clean_df.to_excel(writer, index=False, sheet_name="Teachers")
        ws = writer.sheets["Teachers"]
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = (
            ws.PAPERSIZE_A4 if "A4" in paper_mode else ws.PAPERSIZE_A3
        )
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    return buffer.getvalue()


st.title("📋 ගුරු නාමලේඛනය, Form, සෙවීම සහ Print (A3 & A4 Landscape)")

top_left, top_right = st.columns([3, 1])
with top_right:
    if st.button("🔄 Sheet Reload", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

try:
    df, headers = load_teachers_df(SHEET_NAME, WORKSHEET_NAME)
except Exception as e:
    st.error(f"Google Sheet සම්බන්ධ වීමේ දෝෂයක්: {e}")
    st.stop()

data_cols = [c for c in headers if c != "_row_num"]

tab_list, tab_add, tab_edit = st.tabs(
    [
        "📊 නාමලේඛනය සහ Print/Download",
        "➕ අලුත් ගුරුවරයෙක් Form",
        "✏️ Edit / Delete Form",
    ]
)

# ---------------------------------------------------------
# TAB 1: List, Filter, Print & Download
# ---------------------------------------------------------
with tab_list:
    if df.empty:
        st.warning("Sheet එකේ දත්ත හමු නොවීය.")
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

        st.dataframe(export_df, use_container_width=True, height=420)

        dl1, dl2 = st.columns(2)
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
            xlsx_bytes = build_excel_bytes(export_df, print_mode)
            with dl2:
                st.download_button(
                    label="📊 Excel (.xlsx) බාගන්න (A4/A3 Landscape)",
                    data=xlsx_bytes,
                    file_name="wellawaya_teachers_report.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )
        except Exception as e:
            with dl2:
                st.warning(f"Excel export සඳහා openpyxl අවශ්‍යයි: {e}")

# ---------------------------------------------------------
# TAB 2: Add New Teacher Form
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
                ws = get_worksheet(SHEET_NAME, WORKSHEET_NAME)
                row_to_append = [str(form_values.get(h, "")).strip() for h in data_cols]
                ws.append_row(row_to_append, value_input_option="USER_ENTERED")
                st.cache_data.clear()
                st.success("අලුත් ගුරු වාර්තාව Google Sheet එකට සාර්ථකව Save වුණා!")
                st.rerun()
            except Exception as e:
                st.error(f"Save කිරීමේ දෝෂයක්: {e}")

# ---------------------------------------------------------
# TAB 3: Edit / Delete Teacher Form
# ---------------------------------------------------------
with tab_edit:
    st.subheader("✏️ පවතින ගුරු වාර්තාවක් Edit හෝ Delete කිරීම")
    if df.empty or "_row_num" not in df.columns:
        st.info("Edit කිරීමට වාර්තා නොමැත.")
    else:
        edit_search = st.text_input(
            "සොයන්න (නම / NIC / Census_No)",
            key="edit_search_input",
        ).strip()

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
                    ws = get_worksheet(SHEET_NAME, WORKSHEET_NAME)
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
                    ws = get_worksheet(SHEET_NAME, WORKSHEET_NAME)
                    ws.delete_rows(target_row_num)
                    st.cache_data.clear()
                    st.success(f"Row {target_row_num} Delete වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Delete කිරීමේ දෝෂයක්: {e}")
