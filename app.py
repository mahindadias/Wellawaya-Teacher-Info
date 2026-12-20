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


@st.cache_data(ttl=300, show_spinner="Google Sheet දත්ත ලබාගනිමින් පවතී...")
def load_teachers_df(sheet_name: str, worksheet_name: str) -> pd.DataFrame:
    creds = load_gcp_credentials()
    client = gspread.authorize(creds)

    spreadsheet = client.open(sheet_name)
    try:
        ws = spreadsheet.worksheet(worksheet_name)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.sheet1

    records = ws.get_all_records()
    df = pd.DataFrame(records)
    if df.empty:
        return df

    df.columns = [str(c).strip() for c in df.columns]
    for col in df.columns:
        df[col] = df[col].astype(str).replace("nan", "").str.strip()
    return df


def build_excel_bytes(df: pd.DataFrame, paper_mode: str) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Teachers")
        ws = writer.sheets["Teachers"]
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = (
            ws.PAPERSIZE_A4 if "A4" in paper_mode else ws.PAPERSIZE_A3
        )
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    return buffer.getvalue()


st.title("📋 ගුරු නාමලේඛනය, සෙවීම සහ Print (A3 & A4 Landscape)")

top_left, top_right = st.columns([3, 1])
with top_right:
    if st.button("🔄 Sheet Reload", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

try:
    df = load_teachers_df(SHEET_NAME, WORKSHEET_NAME)
except Exception as e:
    st.error(f"Google Sheet සම්බන්ධ වීමේ දෝෂයක්: {e}")
    st.stop()

if df.empty:
    st.warning("Sheet එකේ දත්ත හමු නොවීය.")
    st.stop()

total_count = len(df)
filtered_df = df.copy()

# Filters
f1, f2, f3, f4 = st.columns(4)

def apply_filter(col_ui, col_name: str, label: str):
    global filtered_df
    if col_name in filtered_df.columns:
        options = ["සියල්ල"] + sorted([v for v in filtered_df[col_name].unique() if v])
        selected = col_ui.selectbox(label, options)
        if selected != "සියල්ල":
            filtered_df = filtered_df[filtered_df[col_name] == selected]

apply_filter(f1, "Division", "කොට්ඨාසය")
apply_filter(f2, "School", "ස්ථිර පාසල")
apply_filter(f3, "Appointment_Subject", "පත්වීම් විෂය")
apply_filter(f4, "Transfer_Request", "මාරුවීම් ඉල්ලුම්")

# Field & value filter
fd1, fd2 = st.columns(2)
all_cols = list(df.columns)
field_choice = fd1.selectbox("Field එක තෝරන්න", ["(කිසිවක් නැත)"] + all_cols)

if field_choice != "(කිසිවක් නැත)":
    field_vals = ["සියල්ල"] + sorted([v for v in filtered_df[field_choice].unique() if v])
    val_choice = fd2.selectbox("තෝරාගත් Field අගය", field_vals)
    if val_choice != "සියල්ල":
        filtered_df = filtered_df[filtered_df[field_choice] == val_choice]
else:
    fd2.selectbox("තෝරාගත් Field අගය", ["සියල්ල"], disabled=True)

# Global search
search_q = st.text_input(
    "පොදු සෙවුම (නම / NIC / පාසල / සංගණන / විෂය)",
    placeholder="සෙවීමට අකුරු හෝ අංකයක් ඇතුළත් කරන්න...",
).strip()

if search_q:
    mask = pd.Series(False, index=filtered_df.index)
    for col in filtered_df.columns:
        mask = mask | filtered_df[col].str.contains(
            search_q, case=False, na=False, regex=False
        )
    filtered_df = filtered_df[mask]

st.markdown(f"### හමුවූ වාර්තා: **{len(filtered_df)} / {total_count}**")

# Print & Download section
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

available_defaults = [c for c in DEFAULT_FIELDS if c in all_cols] or all_cols

if "A4" in print_mode:
    selected_fields = st.multiselect(
        "A4 Landscape Print සඳහා අවශ්‍ය Fields තෝරන්න:",
        options=all_cols,
        default=available_defaults,
    )
    export_df = filtered_df[selected_fields].copy() if selected_fields else filtered_df.copy()
else:
    export_df = filtered_df.copy()

# Always visible table preview
st.dataframe(export_df, use_container_width=True, height=420)

# Download buttons (CSV + Excel)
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
