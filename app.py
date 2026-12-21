import html
import io
from datetime import date, datetime
import gspread
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from google.oauth2.service_account import Credentials

st.set_page_config(
    page_title="වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය - Dual Sheet ගුරු පද්ධතිය",
    page_icon="📋",
    layout="wide",
)

# =========================================================
# 1. Google Sheets Configuration (Sheet 1 & Sheet 2)
# =========================================================
SHEET_PRIMARY_NAME = "Wellawaya_Teacher_Info"
SHEET_SECONDARY_NAME = "guru thorathuru systam 12-20 - Normalized"

PRIMARY_TEACHERS_WS = "Teachers"
PRIMARY_SCHOOLS_WS = "Schools"
PRIMARY_LISTS_WS = "Lists"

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


def get_client():
    return gspread.authorize(load_gcp_credentials())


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


def get_secondary_worksheet(ss):
    titles = [ws.title for ws in ss.worksheets()]
    if PRIMARY_TEACHERS_WS in titles:
        return ss.worksheet(PRIMARY_TEACHERS_WS)
    return ss.worksheet(titles[0])


@st.cache_data(ttl=120, show_spinner="Sheet දෙකේම දත්ත ලබාගනිමින් පවතී...")
def load_dual_data():
    gc = get_client()
    status = {"primary_ok": False, "secondary_ok": False, "errors": []}

    # --- Primary: Wellawaya_Teacher_Info ---
    primary_df = pd.DataFrame(columns=PRIMARY_HEADERS + ["_row_num"])
    schools_records = []
    lists_dict = {
        "Divisions": list(DEFAULT_DIVISIONS),
        "Subjects": list(DEFAULT_SUBJECTS),
        "Qualifications": list(DEFAULT_QUALIFICATIONS),
        "Transfer_Types": list(DEFAULT_TRANSFER_TYPES),
    }

    try:
        ss1 = gc.open(SHEET_PRIMARY_NAME)
        ws1 = ss1.worksheet(PRIMARY_TEACHERS_WS)
        vals1 = ws1.get_all_values()
        if vals1:
            hdrs1 = [str(h).strip() for h in vals1[0]]
            rows1 = []
            for idx, r in enumerate(vals1[1:], start=2):
                padded = (list(r) + [""] * len(hdrs1))[: len(hdrs1)]
                non_ts = [padded[i].strip() for i in range(len(hdrs1)) if hdrs1[i] != "Timestamp"]
                if not any(non_ts):
                    continue
                rec = {hdrs1[i]: padded[i].strip() for i in range(len(hdrs1))}
                rec["_row_num"] = idx
                rows1.append(rec)
            primary_df = pd.DataFrame(rows1) if rows1 else pd.DataFrame(columns=hdrs1 + ["_row_num"])

        try:
            ws_s = ss1.worksheet(PRIMARY_SCHOOLS_WS)
            s_vals = ws_s.get_all_values()
            if len(s_vals) > 1:
                sh = [str(h).strip() for h in s_vals[0]]
                for r in s_vals[1:]:
                    if any(str(c).strip() for c in r):
                        p = (list(r) + [""] * len(sh))[: len(sh)]
                        schools_records.append({sh[i]: p[i].strip() for i in range(len(sh))})
        except gspread.WorksheetNotFound:
            pass

        try:
            ws_l = ss1.worksheet(PRIMARY_LISTS_WS)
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

        status["primary_ok"] = True
    except Exception as e:
        status["errors"].append(f"Primary ({SHEET_PRIMARY_NAME}): {e}")

    # --- Secondary: guru thorathuru systam 12-20 - Normalized ---
    secondary_df = pd.DataFrame(columns=SECONDARY_HEADERS + ["_row_num"])
    try:
        ss2 = gc.open(SHEET_SECONDARY_NAME)
        ws2 = get_secondary_worksheet(ss2)
        vals2 = ws2.get_all_values()
        if vals2:
            hdrs2 = [str(h).strip() for h in vals2[0]]
            rows2 = []
            for idx, r in enumerate(vals2[1:], start=2):
                padded = (list(r) + [""] * len(hdrs2))[: len(hdrs2)]
                if not any(x.strip() for x in padded):
                    continue
                rec = {hdrs2[i]: padded[i].strip() for i in range(len(hdrs2))}
                rec["_row_num"] = idx
                rows2.append(rec)
            secondary_df = pd.DataFrame(rows2) if rows2 else pd.DataFrame(columns=hdrs2 + ["_row_num"])
        status["secondary_ok"] = True
    except Exception as e:
        status["errors"].append(f"Secondary ({SHEET_SECONDARY_NAME}): {e}")

    return primary_df, secondary_df, pd.DataFrame(schools_records), lists_dict, status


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


st.title("📋 වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය - Dual Sheet ගුරු තොරතුරු පද්ධතිය")

top_l, top_r = st.columns([3, 1])
with top_r:
    if st.button("🔄 Reload Both Sheets", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

primary_df, secondary_df, schools_df, lists_dict, status = load_dual_data()

s1_col, s2_col = st.columns(2)
s1_col.caption(
    f"Sheet 1 (`{SHEET_PRIMARY_NAME}`): "
    + ("✅ Connected" if status["primary_ok"] else "❌ Error")
    + f" | Rows: {len(primary_df)}"
)
s2_col.caption(
    f"Sheet 2 (`{SHEET_SECONDARY_NAME}`): "
    + ("✅ Connected" if status["secondary_ok"] else "❌ Error")
    + f" | Rows: {len(secondary_df)}"
)
for err in status["errors"]:
    st.warning(err)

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
        "📝 නව ගුරු තොරතුරු ඇතුළත් කිරීම (Dual Sync)",
        "📊 වාර්තා, සෙවීම සහ Print (A3 & A4 Landscape)",
        "✏️ තොරතුරු සංශෝධනය / මැකීම (Edit / Delete)",
    ]
)

# =========================================================
# TAB 1: Dual Sheet Entry Form
# =========================================================
with tab_form:
    st.subheader("📝 නව ගුරු තොරතුරු ඇතුළත් කිරීම (Sheet දෙකටම එකවර)")

    sync_mode = st.radio(
        "Save කරන්නේ කුමන Sheet එකටද?",
        [
            "🔄 Sheet දෙකටම එකවර Save කරන්න (Recommended)",
            "1️⃣ Wellawaya_Teacher_Info පමණක්",
            "2️⃣ guru thorathuru systam 12-20 - Normalized පමණක්",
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

    with st.form("dual_teacher_form", clear_on_submit=True):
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
        app_subject = r4c1.selectbox("පත්වීම් විෂය (Appointed_Subject)", subjects_list)
        teaching_subject = r4c2.text_input("දැනට උගන්වන විෂය (Teaching_Subject)", value=app_subject)
        app_subject_other = r4c3.text_input("වෙනත් විෂය විස්තරය (Sheet 1)")

        r5c1, r5c2, r5c3 = st.columns(3)
        other_sub_1 = r5c1.selectbox("Other_Subject_1", [""] + subjects_list)
        other_sub_2 = r5c2.selectbox("Other_Subject_2", [""] + subjects_list)
        other_sub_3 = r5c3.selectbox("Other_Subject_3", [""] + subjects_list)

        r6c1, r6c2 = st.columns(2)
        transfer_req = r6c1.selectbox("Transfer_Request (Sheet 1)", transfer_types_list)
        other_details = r6c2.text_input("Other_Details")

        submitted = st.form_submit_button("💾 Save කරන්න", use_container_width=True)

    if submitted:
        if not teacher_name.strip() or not nic.strip() or not school_name.strip():
            st.error("පාසල, ගුරුභවතාගේ නම සහ NIC අනිවාර්යයෙන් ඇතුළත් කරන්න.")
        else:
            gc = get_client()
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            total_srv = calc_service_duration(first_app_date.isoformat())
            school_srv = calc_service_duration(present_school_date.isoformat())
            saved_msgs = []

            save_to_1 = "දෙකටම" in sync_mode or "1️⃣" in sync_mode
            save_to_2 = "දෙකටම" in sync_mode or "2️⃣" in sync_mode

            if save_to_1:
                try:
                    ss1 = gc.open(SHEET_PRIMARY_NAME)
                    ws1 = ss1.worksheet(PRIMARY_TEACHERS_WS)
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
                    saved_msgs.append(f"✅ `{SHEET_PRIMARY_NAME}`")
                except Exception as e:
                    st.error(f"Sheet 1 Save Error: {e}")

            if save_to_2:
                try:
                    ss2 = gc.open(SHEET_SECONDARY_NAME)
                    ws2 = get_secondary_worksheet(ss2)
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
                    saved_msgs.append(f"✅ `{SHEET_SECONDARY_NAME}`")
                except Exception as e:
                    st.error(f"Sheet 2 Save Error: {e}")

            if saved_msgs:
                st.cache_data.clear()
                st.success("Save වුණා: " + " & ".join(saved_msgs))
                st.rerun()

# =========================================================
# TAB 2: Reports, Filter & A3/A4 Landscape Print
# =========================================================
with tab_report:
    st.subheader("📊 ගුරු නාමලේඛනය, සෙවීම සහ Print (A3 & A4 Landscape)")

    report_source = st.radio(
        "වාර්තාව ගන්නේ කුමන Sheet එකෙන්ද?",
        [
            "1️⃣ Wellawaya_Teacher_Info",
            "2️⃣ guru thorathuru systam 12-20 - Normalized",
        ],
        horizontal=True,
    )
    active_df = primary_df if "1️⃣" in report_source else secondary_df

    if active_df.empty:
        st.warning("තෝරාගත් Sheet එකේ වාර්තා හමු නොවීය.")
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
# TAB 3: Edit / Delete (Sheet 1 or Sheet 2)
# =========================================================
with tab_edit:
    st.subheader("✏️ Edit / Delete")
    edit_target = st.radio(
        "Sheet එක තෝරන්න:",
        [
            "1️⃣ Wellawaya_Teacher_Info",
            "2️⃣ guru thorathuru systam 12-20 - Normalized",
        ],
        horizontal=True,
        key="edit_sheet_radio",
    )
    target_df = primary_df if "1️⃣" in edit_target else secondary_df
    target_sheet_name = SHEET_PRIMARY_NAME if "1️⃣" in edit_target else SHEET_SECONDARY_NAME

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

            with st.form("edit_dual_form"):
                upd = {}
                grid = st.columns(2)
                for i, c in enumerate(cols_t):
                    upd[c] = grid[i % 2].text_input(c, value=str(cur.get(c, "")), key=f"u_{target_sheet_name}_{row_num}_{c}")
                b1, b2 = st.columns(2)
                do_upd = b1.form_submit_button("✏️ Update", use_container_width=True)
                do_del = b2.form_submit_button("🗑️ Delete", use_container_width=True)

            if do_upd:
                try:
                    gc = get_client()
                    ss = gc.open(target_sheet_name)
                    ws = ss.worksheet(PRIMARY_TEACHERS_WS) if "1️⃣" in edit_target else get_secondary_worksheet(ss)
                    vals = [str(upd.get(c, "")).strip() for c in cols_t]
                    end_col = gspread.utils.rowcol_to_a1(1, len(cols_t)).replace("1", "")
                    ws.update(f"A{row_num}:{end_col}{row_num}", [vals], value_input_option="USER_ENTERED")
                    st.cache_data.clear()
                    st.success(f"Row {row_num} Update වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Update Error: {e}")

            if do_del:
                try:
                    gc = get_client()
                    ss = gc.open(target_sheet_name)
                    ws = ss.worksheet(PRIMARY_TEACHERS_WS) if "1️⃣" in edit_target else get_secondary_worksheet(ss)
                    ws.delete_rows(row_num)
                    st.cache_data.clear()
                    st.success(f"Row {row_num} Delete වුණා!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Delete Error: {e}")
