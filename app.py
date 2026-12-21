import html
import io
from datetime import date, datetime
import gspread
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from google.oauth2.service_account import Credentials

st.set_page_config(
    page_title="වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය - ගුරු තොරතුරු පද්ධතිය",
    page_icon="📋",
    layout="wide",
)

# =========================================================
# 1. Single Google Sheet Configuration (Tabs inside 1 Sheet)
# =========================================================
SHEET_NAME = "Wellawaya_Teacher_Info"

PRIMARY_TEACHERS_WS = "Teachers"
SECONDARY_TEACHERS_WS = "Normalized_Teachers"  # Sheet එක ඇතුළේම අලුත් Tab එක
SCHOOLS_WS = "Schools"
LISTS_WS = "Lists"

PRIMARY_HEADERS = [
    "Timestamp",
    "Division",
    "School",
    "Census_No",
    "Teacher_Name",
    "Gender",
    "NIC",
    "DOB",
    "Phone",
    "Address",
    "Qualification",
    "First_Appointment_Date",
    "Total_Service_Duration",
    "Present_School_Date",
    "School_Service_Duration",
    "Appointment_Subject",
    "Appointment_Subject_Other",
    "Other_Subject_1",
    "Other_Subject_2",
    "Other_Subject_3",
    "Transfer_Request",
    "Other_Details",
]

SECONDARY_HEADERS = [
    "Serial_No",
    "Census_No",
    "Division",
    "School",
    "Teacher_Name",
    "Gender",
    "Appointed_Subject",
    "Teaching_Subject",
    "Other_Subject_1",
    "Other_Subject_2",
    "Other_Subject_3",
    "Address",
    "DOB",
    "Qualification",
    "NIC",
    "First_Appointment_Date",
    "School_Joined_Date",
    "Phone",
    "Other_Details",
]

A4_DEFAULT_FIELDS = [
    "Census_No",
    "Division",
    "School",
    "Teacher_Name",
    "NIC",
    "Appointment_Subject",
    "Other_Subject_1",
    "Other_Subject_2",
    "Other_Subject_3",
    "Total_Service_Duration",
    "School_Service_Duration",
    "Transfer_Request",
]

DEFAULT_DIVISIONS = ["වැල්ලවාය", "බුත්තල"]
DEFAULT_SUBJECTS = [
    "සිංහල භාෂාව හා සාහිත්‍යය",
    "දෙමළ භාෂාව",
    "ඉංග්‍රීසි භාෂාව",
    "ගණිතය",
    "විද්‍යාව",
    "ඉතිහාසය",
    "භූගෝල විද්‍යාව",
    "පුරවැසි අධ්‍යාපනය",
    "බුද්ධ ධර්මය",
    "තොරතුරු හා සන්නිවේදන තාක්ෂණය (ICT)",
    "වාණිජ්‍යය හා ගිණුම්කරණය",
    "සෞඛ්‍ය හා ශාරීරික අධ්‍යාපනය",
    "සෞන්දර්ය (සංගීතය / නර්තනය / චිත්‍ර)",
    "ප්‍රාථමික අධ්‍යාපනය",
    "වෙනත්",
    "වෙනත් ගුරුවරුන්",
]
DEFAULT_QUALIFICATIONS = [
    "ජාතික අධ්‍යාපන විද්‍යාපීඨ ඩිප්ලෝමා (NCOE)",
    "විද්‍යාපීඨ / ගුරු අභ්‍යාස විද්‍යාල සහතිකය",
    "උපාධිය (B.A. / B.Sc. / B.Com.)",
    "පශ්චාත් උපාධි අධ්‍යාපන ඩිප්ලෝමා (PGDE)",
    "ශ්‍රී ලංකා ගුරු සේවා ඩිප්ලෝමා / අධ්‍යාපනපති",
    "වෙනත්",
]
DEFAULT_TRANSFER_TYPES = [
    "ඉල්ලුම් කර නැත",
    "අන්තර් කලාප",
    "අන්තර් පළාත්",
    "ජාතික පාසල්",
]
GENDER_OPTIONS = ["මිය", "මයා", "හිමි", "වෙනත්"]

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


def ensure_worksheet(ss, title: str, headers: list[str]):
    try:
        ws = ss.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = ss.add_worksheet(title=title, rows=1000, cols=max(20, len(headers)))
        ws.append_row(headers, value_input_option="USER_ENTERED")
        return ws

    existing_hdrs = [str(h).strip() for h in ws.row_values(1)]
    if not existing_hdrs:
        ws.update("A1", [headers], value_input_option="USER_ENTERED")
    return ws


def calc_service_duration(start_str: str) -> str:
    s = str(start_str).strip()
    if not s:
        return ""
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            d1 = datetime.strptime(s[:10], fmt).date()
            today = date.today()
            if d1 > today:
                return "0 අවු. 0 මාස"
            years = today.year - d1.year
            months = today.month - d1.month
            if today.day < d1.day:
                months -= 1
            if months < 0:
                years -= 1
                months += 12
            return f"{years} අවු. {months} මාස"
        except Exception:
            continue
    return ""


def parse_worksheet_df(ws, fallback_headers: list[str], skip_timestamp_only: bool = False) -> pd.DataFrame:
    vals = ws.get_all_values()
    if not vals:
        return pd.DataFrame(columns=fallback_headers + ["_row_num"])
    hdrs = [str(h).strip() for h in vals[0]] or fallback_headers
    rows = []
    for idx, r in enumerate(vals[1:], start=2):
        padded = (list(r) + [""] * len(hdrs))[: len(hdrs)]
        if skip_timestamp_only:
            non_ts = [padded[i].strip() for i in range(len(hdrs)) if hdrs[i] != "Timestamp"]
            if not any(non_ts):
                continue
        else:
            if not any(x.strip() for x in padded):
                continue
        rec = {hdrs[i]: padded[i].strip() for i in range(len(hdrs))}
        rec["_row_num"] = idx
        rows.append(rec)
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=hdrs + ["_row_num"])


@st.cache_data(ttl=120, show_spinner="Wellawaya_Teacher_Info දත්ත ලබාගනිමින් පවතී...")
def load_single_sheet_data():
    ss = get_spreadsheet()

    ws_primary = ensure_worksheet(ss, PRIMARY_TEACHERS_WS, PRIMARY_HEADERS)
    ws_secondary = ensure_worksheet(ss, SECONDARY_TEACHERS_WS, SECONDARY_HEADERS)

    primary_df = parse_worksheet_df(ws_primary, PRIMARY_HEADERS, skip_timestamp_only=True)
    secondary_df = parse_worksheet_df(ws_secondary, SECONDARY_HEADERS, skip_timestamp_only=False)

    # Schools tab
    schools_records = []
    try:
        ws_s = ss.worksheet(SCHOOLS_WS)
        s_vals = ws_s.get_all_values()
        if len(s_vals) > 1:
            sh = [str(h).strip() for h in s_vals[0]]
            for r in s_vals[1:]:
                if any(str(c).strip() for c in r):
                    p = (list(r) + [""] * len(sh))[: len(sh)]
                    schools_records.append({sh[i]: p[i].strip() for i in range(len(sh))})
    except gspread.WorksheetNotFound:
        pass

    # Lists tab
    lists_dict = {
        "Divisions": list(DEFAULT_DIVISIONS),
        "Subjects": list(DEFAULT_SUBJECTS),
        "Qualifications": list(DEFAULT_QUALIFICATIONS),
        "Transfer_Types": list(DEFAULT_TRANSFER_TYPES),
    }
    try:
        ws_l = ss.worksheet(LISTS_WS)
        l_vals = ws_l.get_all_values()
        if len(l_vals) > 1:
            lh = [str(h).strip() for h in l_vals[0]]
            for ci, cn in enumerate(lh):
                if cn in lists_dict:
                    items = [
                        str(r[ci]).strip()
                        for r in l_vals[1:]
                        if ci < len(r) and str(r[ci]).strip()
                    ]
                    if items:
                        lists_dict[cn] = list(dict.fromkeys(items))
    except gspread.WorksheetNotFound:
        pass

    return primary_df, secondary_df, pd.DataFrame(schools_records), lists_dict


def build_excel_bytes(df: pd.DataFrame, paper_mode: str) -> bytes:
    clean_df = df.drop(columns=["_row_num"], errors="ignore")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        clean_df.to_excel(writer, index=False, sheet_name="Teachers")
        ws = writer.sheets["Teachers"]
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = ws.PAPERSIZE_A4 if "A4" in paper_mode else ws.PAPERSIZE_A3
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    return buf.getvalue()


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


st.title("📋 වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය - ගුරු තොරතුරු පද්ධතිය")

top_l, top_r = st.columns([3, 1])
with top_r:
    if st.button("🔄 Sheet Reload", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

try:
    primary_df, secondary_df, schools_df, lists_dict = load_single_sheet_data()
except Exception as e:
    st.error(f"Google Sheet සම්බන්ධ වීමේ දෝෂයක්: {e}")
    st.stop()

c_info1, c_info2 = st.columns(2)
c_info1.caption(f"Sheet: `{SHEET_NAME}` → Tab `{PRIMARY_TEACHERS_WS}`: {len(primary_df)} rows")
c_info2.caption(f"Sheet: `{SHEET_NAME}` → Tab `{SECONDARY_TEACHERS_WS}`: {len(secondary_df)} rows")

divisions_list = lists_dict["Divisions"]
subjects_list = lists_dict["Subjects"]
qualifications_list = lists_dict["Qualifications"]
transfer_types_list = lists_dict["Transfer_Types"]

school_to_census: dict[str, str] = {}
div_to_schools: dict[str, list[str]] = {d: [] for d in divisions_list}

for src_df in (schools_df, primary_df, secondary_df):
    if not src_df.empty and "School" in src_df.columns:
        for _, r in src_df.iterrows():
            s_name = str(r.get("School", "")).strip()
            d_name = str(r.get("Division", "")).strip()
            c_no = str(r.get("Census_No", "")).strip()
            if s_name:
                if c_no and s_name not in school_to_census:
                    school_to_census[s_name] = c_no
                if d_name:
                    div_to_schools.setdefault(d_name, [])
                    if s_name not in div_to_schools[d_name]:
                        div_to_schools[d_name].append(s_name)

for k in div_to_schools:
    div_to_schools[k] = sorted(div_to_schools[k])

tab_form, tab_report, tab_edit = st.tabs(
    [
        "📝 නව ගුරු තොරතුරු ඇතුළත් කිරීම (Form)",
        "📊 ගුරු නාමලේඛනය, සෙවීම සහ Print (A3 & A4 Landscape)",
        "✏️ තොරතුරු සංශෝධනය / මැකීම (Edit / Delete)",
    ]
)

# =========================================================
# TAB 1: Entry Form (Single Google Sheet, Dual/Single Tab)
# =========================================================
with tab_form:
    st.subheader("📝 නව ගුරු තොරතුරු ඇතුළත් කිරීමේ පෝරමය")

    save_mode = st.radio(
        "Save කරන්නේ කුමන Tab එකටද? (එකම Google Sheet එක ඇතුළේ)",
        [
            "🔄 Tabs දෙකටම එකවර (Teachers + Normalized_Teachers)",
            "1️⃣ Teachers tab එකට පමණක්",
            "2️⃣ Normalized_Teachers tab එකට පමණක්",
        ],
        horizontal=True,
    )

    c1, c2, c3 = st.columns(3)
    division = c1.selectbox("කොට්ඨාසය (Division) *", divisions_list)
    available_schools = div_to_schools.get(division, [])
    school_choice = c2.selectbox(
        "ස්ථිර පාසල (School) *",
        available_schools + ["(ලැයිස්තුවේ නැති පාසලක් - පහළින් ලියන්න)"],
    )
    if school_choice == "(ලැයිස්තුවේ නැති පාසලක් - පහළින් ලියන්න)":
        school_name = c2.text_input("නව පාසලේ නම *")
        default_census = ""
    else:
        school_name = school_choice
        default_census = school_to_census.get(school_name, "")
    census_no = c3.text_input("සංගණන අංකය (Census_No)", value=default_census)

    with st.form("single_sheet_teacher_form", clear_on_submit=True):
        r1c1, r1c2, r1c3 = st.columns([2, 1, 1])
        teacher_name = r1c1.text_input("ගුරුභවතාගේ සම්පූර්ණ නම *")
        gender = r1c2.selectbox("Gender", GENDER_OPTIONS)
        nic = r1c3.text_input("ජා.හැ. අංකය (NIC) *")

        r2c1, r2c2, r2c3 = st.columns(3)
        dob = r2c1.date_input("DOB", value=date(1985, 1, 1), min_value=date(1950, 1, 1), max_value=date.today())
        phone = r2c2.text_input("දුරකථන අංකය (Phone)")
        qualification = r2c3.selectbox("සුදුසුකම (Qualification)", qualifications_list)

        address = st.text_input("පෞද්ගලික ලිපිනය (Address)")

        r3c1, r3c2 = st.columns(2)
        first_app_date = r3c1.date_input("මුල් පත්වීම් දිනය", value=date(2015, 1, 1), min_value=date(1975, 1, 1), max_value=date.today())
        present_school_date = r3c2.date_input("වත්මන් පාසලට පැමිණි දිනය", value=date(2020, 1, 1), min_value=date(1975, 1, 1), max_value=date.today())

        r4c1, r4c2, r4c3 = st.columns(3)
        app_subject = r4c1.selectbox("පත්වීම් විෂය (Appointment_Subject)", subjects_list)
        teaching_subject = r4c2.text_input("දැනට උගන්වන විෂය (Teaching_Subject)", value=app_subject)
        app_subject_other = r4c3.text_input("වෙනත් විෂය විස්තරය (Appointment_Subject_Other)")

        r5c1, r5c2, r5c3 = st.columns(3)
        other_sub_1 = r5c1.selectbox("Other_Subject_1", [""] + subjects_list)
        other_sub_2 = r5c2.selectbox("Other_Subject_2", [""] + subjects_list)
        other_sub_3 = r5c3.selectbox("Other_Subject_3", [""] + subjects_list)

        r6c1, r6c2 = st.columns(2)
        transfer_req = r6c1.selectbox("Transfer_Request", transfer_types_list)
        other_details = r6c2.text_input("Other_Details")

        submitted = st.form_submit_button("💾 Save කරන්න", use_container_width=True)

    if submitted:
        if not teacher_name.strip() or not nic.strip() or not school_name.strip():
            st.error("පාසල, ගුරුභවතාගේ නම සහ NIC අනිවාර්යයෙන් ඇතුළත් කරන්න.")
        else:
            try:
                ss = get_spreadsheet()
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                total_srv = calc_service_duration(first_app_date.isoformat())
                school_srv = calc_service_duration(present_school_date.isoformat())

                save_1 = "දෙකටම" in save_mode or "1️⃣" in save_mode
                save_2 = "දෙකටම" in save_mode or "2️⃣" in save_mode
                saved_tabs = []

                if save_1:
                    ws1 = ensure_worksheet(ss, PRIMARY_TEACHERS_WS, PRIMARY_HEADERS)
                    hdrs1 = [str(h).strip() for h in ws1.row_values(1)] or PRIMARY_HEADERS
                    map1 = {
                        "Timestamp": now_str,
                        "Division": division.strip(),
                        "School": school_name.strip(),
                        "Census_No": census_no.strip(),
                        "Teacher_Name": teacher_name.strip(),
                        "Gender": gender.strip(),
                        "NIC": nic.strip(),
                        "DOB": dob.isoformat(),
                        "Phone": phone.strip(),
                        "Address": address.strip(),
                        "Qualification": qualification.strip(),
                        "First_Appointment_Date": first_app_date.isoformat(),
                        "Total_Service_Duration": total_srv,
                        "Present_School_Date": present_school_date.isoformat(),
                        "School_Service_Duration": school_srv,
                        "Appointment_Subject": app_subject.strip(),
                        "Appointment_Subject_Other": app_subject_other.strip(),
                        "Other_Subject_1": other_sub_1.strip(),
                        "Other_Subject_2": other_sub_2.strip(),
                        "Other_Subject_3": other_sub_3.strip(),
                        "Transfer_Request": transfer_req.strip(),
                        "Other_Details": other_details.strip(),
                    }
                    ws1.append_row([map1.get(h, "") for h in hdrs1], value_input_option="USER_ENTERED")
                    saved_tabs.append(PRIMARY_TEACHERS_WS)

                if save_2:
                    ws2 = ensure_worksheet(ss, SECONDARY_TEACHERS_WS, SECONDARY_HEADERS)
                    hdrs2 = [str(h).strip() for h in ws2.row_values(1)] or SECONDARY_HEADERS
                    next_serial = len(secondary_df) + 1
                    map2 = {
                        "Serial_No": str(next_serial),
                        "Census_No": census_no.strip(),
                        "Division": division.strip(),
                        "School": school_name.strip(),
                        "Teacher_Name": teacher_name.strip(),
                        "Gender": gender.strip(),
                        "Appointed_Subject": app_subject.strip(),
                        "Teaching_Subject": teaching_subject.strip(),
                        "Other_Subject_1": other_sub_1.strip(),
                        "Other_Subject_2": other_sub_2.strip(),
                        "Other_Subject_3": other_sub_3.strip(),
                        "Address": address.strip(),
                        "DOB": dob.isoformat(),
                        "Qualification": qualification.strip(),
                        "NIC": nic.strip(),
                        "First_Appointment_Date": first_app_date.isoformat(),
                        "School_Joined_Date": present_school_date.isoformat(),
                        "Phone": phone.strip(),
                        "Other_Details": other_details.strip(),
                    }
                    ws2.append_row([map2.get(h, "") for h in hdrs2], value_input_option="USER_ENTERED")
                    saved_tabs.append(SECONDARY_TEACHERS_WS)

                st.cache_data.clear()
                st.success(f"✅ `{SHEET_NAME}` sheet එකේ ({', '.join(saved_tabs)}) tabs වල Save වුණා!")
                st.rerun()
            except Exception as e:
                st.error(f"Save කිරීමේ දෝෂයක්: {e}")

# =========================================================
# TAB 2: Reports, Filter & A3/A4 Landscape Print
# =========================================================
with tab_report:
    st.subheader("📊 ගුරු නාමලේඛනය, සෙවීම සහ Print (A3 & A4 Landscape)")

    report_tab = st.radio(
        "වාර්තාව ගන්නේ කුමන Tab එකෙන්ද?",
        [f"1️⃣ {PRIMARY_TEACHERS_WS}", f"2️⃣ {SECONDARY_TEACHERS_WS}"],
        horizontal=True,
    )
    active_df = primary_df if "1️⃣" in report_tab else secondary_df

    if active_df.empty:
        st.warning("තෝරාගත් Tab එකේ වාර්තා හමු නොවීය.")
    else:
        cols_avail = [c for c in active_df.columns if c != "_row_num"]
        filtered_df = active_df.copy()

        f1, f2, f3 = st.columns(3)
        for col_ui, cname, lbl in [
            (f1, "Division", "කොට්ඨාසය"),
            (f2, "School", "ස්ථිර පාසල"),
            (f3, "NIC", "NIC"),
        ]:
            if cname in filtered_df.columns:
                opts = ["සියල්ල"] + sorted([v for v in filtered_df[cname].astype(str).unique() if v])
                sel = col_ui.selectbox(lbl, opts, key=f"rep_{cname}")
                if sel != "සියල්ල":
                    filtered_df = filtered_df[filtered_df[cname] == sel]

        search_q = st.text_input("පොදු සෙවුම (නම / NIC / පාසල / විෂය)", key="rep_search").strip()
        if search_q:
            mask = pd.Series(False, index=filtered_df.index)
            for c in cols_avail:
                mask = mask | filtered_df[c].astype(str).str.contains(search_q, case=False, na=False, regex=False)
            filtered_df = filtered_df[mask]

        print_mode = st.radio(
            "Print ක්‍රමය:",
            ["📄 A4 Landscape (තෝරාගත් Fields)", "🗞️ A3 Landscape (සියලුම Fields)"],
            horizontal=True,
        )
        defaults = [c for c in A4_DEFAULT_FIELDS if c in cols_avail] or cols_avail
        if "A4" in print_mode:
            chosen_cols = st.multiselect("Fields තෝරන්න:", cols_avail, default=defaults)
            export_df = filtered_df[chosen_cols or cols_avail].copy()
        else:
            export_df = filtered_df[cols_avail].copy()

        st.dataframe(export_df, use_container_width=True, height=380)

        dl1, dl2, dl3 = st.columns(3)
        with dl1:
            st.download_button(
                "⬇️ CSV බාගන්න",
                data=export_df.to_csv(index=False).encode("utf-8-sig"),
                file_name="wellawaya_teachers_report.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with dl2:
            st.download_button(
                "📊 Excel (.xlsx) බාගන්න",
                data=build_excel_bytes(export_df, print_mode),
                file_name="wellawaya_teachers_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with dl3:
            show_print = st.toggle("🖨️ Print Preview", value=False)

        if show_print:
            components.html(
                build_printable_html(export_df, print_mode, "වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය"),
                height=500,
                scrolling=True,
            )

# =========================================================
# TAB 3: Edit / Delete
# =========================================================
with tab_edit:
    st.subheader("✏️ Edit / Delete")
    edit_tab_choice = st.radio(
        "Tab එක තෝරන්න:",
        [f"1️⃣ {PRIMARY_TEACHERS_WS}", f"2️⃣ {SECONDARY_TEACHERS_WS}"],
        horizontal=True,
        key="edit_tab_radio",
    )
    is_primary = "1️⃣" in edit_tab_choice
    target_df = primary_df if is_primary else secondary_df
    target_ws_name = PRIMARY_TEACHERS_WS if is_primary else SECONDARY_TEACHERS_WS

    if target_df.empty or "_row_num" not in target_df.columns:
        st.info("වාර්තා නොමැත.")
    else:
        cols_t = [c for c in target_df.columns if c != "_row_num"]
        q = st.text_input("සොයන්න (නම / NIC / පාසල)", key="edit_q").strip()
        cand = target_df.copy()
        if q:
            m = pd.Series(False, index=cand.index)
            for c in [x for x in ["Teacher_Name", "NIC", "School", "Census_No"] if x in cand.columns]:
                m = m | cand[c].astype(str).str.contains(q, case=False, na=False, regex=False)
            cand = cand[m]

        if cand.empty:
            st.warning("ගැළපෙන වාර්තාවක් හමු නොවීය.")
        else:
            opt_map = {
                f"Row {int(r['_row_num'])} | {r.get('Teacher_Name', '')} | {r.get('NIC', '')}": int(r["_row_num"])
                for _, r in cand.head(150).iterrows()
            }
            sel_lbl = st.selectbox("වාර්තාව තෝරන්න", list(opt_map.keys()))
            row_num = opt_map[sel_lbl]
            cur = target_df[target_df["_row_num"] == row_num].iloc[0]

            with st.form("edit_single_sheet_form"):
                upd = {}
                grid = st.columns(2)
                for i, c in enumerate(cols_t):
                    upd[c] = grid[i % 2].text_input(c, value=str(cur.get(c, "")), key=f"u_{target_ws_name}_{row_num}_{c}")
                b1, b2 = st.columns(2)
                do_upd = b1.form_submit_button("✏️ Update", use_container_width=True)
                do_del = b2.form_submit_button("🗑️ Delete", use_container_width=True)

            if do_upd:
                try:
                    ss = get_spreadsheet()
                    ws = ss.worksheet(target_ws_name)
                    vals = [str(upd.get(c, "")).strip() for c in cols_t]
                    end_col = gspread.utils.rowcol_to_a1(1, len(cols_t)).replace("1", "")
                    ws.update(f"A{row_num}:{end_col}{row_num}", [vals], value_input_option="USER_ENTERED")
                    st.cache_data.clear()
                    st.success(f"`{target_ws_name}` Row {row_num} Update වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Update Error: {e}")

            if do_del:
                try:
                    ss = get_spreadsheet()
                    ws = ss.worksheet(target_ws_name)
                    ws.delete_rows(row_num)
                    st.cache_data.clear()
                    st.success(f"`{target_ws_name}` Row {row_num} Delete වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Delete Error: {e}")
