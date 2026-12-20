import html
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය - ගුරු තොරතුරු පද්ධතිය",
    page_icon="🏫",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .main-header {
            background: linear-gradient(90deg, #1e3a8a 0%, #2563eb 100%);
            color: #fff;
            padding: 14px 22px;
            border-radius: 10px;
            margin-bottom: 14px;
            text-align: center;
        }
        .duration-box {
            background: #f0f9ff;
            border-left: 4px solid #0284c7;
            padding: 8px 12px;
            border-radius: 5px;
            font-weight: 600;
            color: #0369a1;
            margin-top: 4px;
            margin-bottom: 8px;
        }
        .census-box {
            background: #f0fdf4;
            border-left: 4px solid #16a34a;
            padding: 8px 12px;
            border-radius: 5px;
            font-weight: 600;
            color: #15803d;
            margin-top: 26px;
        }
        section[data-testid="stSidebar"] {
            background-color: #f8fafc;
            border-right: 1px solid #e2e8f0;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

SHEET_NAME = "Wellawaya_Teacher_Info"

TEACHER_COLS = [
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

COL_LABELS_SI = {
    "Timestamp": "ඇතුළත් කළ වේලාව",
    "Division": "කොට්ඨාසය",
    "School": "පාසලේ නම",
    "Census_No": "සංගණන අංකය",
    "Teacher_Name": "ගුරුභවතාගේ නම",
    "Gender": "ස්ත්‍රී/පුරුෂ",
    "NIC": "ජා.හැ. අංකය",
    "DOB": "උපන් දිනය",
    "Phone": "දුරකථන අංකය",
    "Address": "ලිපිනය",
    "Qualification": "සුදුසුකම",
    "First_Appointment_Date": "මුල් පත්වීම් දිනය",
    "Total_Service_Duration": "මුළු සේවා කාලය",
    "Present_School_Date": "පාසලට පැමිණි දිනය",
    "School_Service_Duration": "පාසලේ සේවා කාලය",
    "Appointment_Subject": "පත්වීම් විෂය",
    "Appointment_Subject_Other": "වෙනත් ගුරුවරුන් හේතුව",
    "Other_Subject_1": "වෙනත් විෂය 1",
    "Other_Subject_2": "වෙනත් විෂය 2",
    "Other_Subject_3": "වෙනත් විෂය 3",
    "Transfer_Request": "මාරුවීම් ඉල්ලුම්",
    "Other_Details": "වෙනත් විස්තර",
}

DEFAULT_LISTS = {
    "Divisions": ["වැල්ලවාය", "බුත්තල"],
    "Subjects": [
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
        "වෙනත් ගුරුවරුන්",
    ],
    "Qualifications": [
        "ජාතික අධ්‍යාපන විද්‍යාපීඨ ඩිප්ලෝමා (NCOE)",
        "විද්‍යාපීඨ / ගුරු අභ්‍යාස විද්‍යාල සහතිකය",
        "උපාධිය (B.A. / B.Sc. / B.Com.)",
        "පශ්චාත් උපාධි අධ්‍යාපන ඩිප්ලෝමා (PGDE)",
        "ශ්‍රී ලංකා ගුරු සේවා ඩිප්ලෝමා / අධ්‍යාපනපති (M.Ed.)",
        "වෙනත්",
    ],
    "Transfer_Types": [
        "ඉල්ලුම් කර නැත",
        "අන්තර් කලාප",
        "අන්තර් පළාත්",
        "ජාතික පාසල්",
    ],
}


def enable_keyboard_nav():
    components.html(
        """
        <script>
        const doc = window.parent.document;
        if (!doc.__wellawayaKeyNav) {
            doc.__wellawayaKeyNav = true;
            doc.addEventListener("keydown", function(e) {
                const el = doc.activeElement;
                if (!el) return;
                const tag = el.tagName.toLowerCase();
                if (tag === "textarea" && e.key === "Enter") return;
                if (tag === "button") return;
                if (el.getAttribute("role") === "combobox" && (e.key === "ArrowDown" || e.key === "ArrowUp")) return;

                if (e.key === "Enter" || e.key === "ArrowDown" || e.key === "ArrowUp") {
                    if (e.key === "Enter") e.preventDefault();
                    const list = Array.from(doc.querySelectorAll('input:not([disabled]):not([type="hidden"]), textarea:not([disabled])'));
                    const i = list.indexOf(el);
                    if (i === -1) return;
                    if (e.key === "ArrowUp" && i > 0) {
                        e.preventDefault();
                        list[i - 1].focus();
                    } else if ((e.key === "Enter" || e.key === "ArrowDown") && i < list.length - 1) {
                        e.preventDefault();
                        list[i + 1].focus();
                    }
                }
            });
        }
        </script>
        """,
        height=0,
        width=0,
    )


@st.cache_resource
def get_client():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    if "gcp_service_account" in st.secrets:
        creds = Credentials.from_service_account_info(dict(st.secrets["gcp_service_account"]), scopes=scopes)
    else:
        creds = Credentials.from_service_account_file("credentials.json", scopes=scopes)
    return gspread.authorize(creds)


def get_sheet():
    return get_client().open(SHEET_NAME)


def load_sheet_data():
    sh = get_sheet()

    try:
        ws_t = sh.worksheet("Teachers")
    except gspread.WorksheetNotFound:
        ws_t = sh.add_worksheet(title="Teachers", rows=1000, cols=30)
        ws_t.update("A1", [TEACHER_COLS])

    t_vals = ws_t.get_all_values()
    if len(t_vals) > 1:
        header = [h.strip() for h in t_vals[0]]
        df_t = pd.DataFrame(t_vals[1:], columns=header)
        for c in TEACHER_COLS:
            if c not in df_t.columns:
                df_t[c] = ""
        df_t = df_t[TEACHER_COLS].fillna("").astype(str)
    else:
        if not t_vals:
            ws_t.update("A1", [TEACHER_COLS])
        df_t = pd.DataFrame(columns=TEACHER_COLS)

    try:
        ws_s = sh.worksheet("Schools")
    except gspread.WorksheetNotFound:
        ws_s = sh.add_worksheet(title="Schools", rows=300, cols=5)
        ws_s.update("A1", [["Division", "School", "Census_No"]])

    s_vals = ws_s.get_all_values()
    if len(s_vals) > 1:
        df_s = pd.DataFrame(s_vals[1:], columns=[h.strip() for h in s_vals[0]])
        for c in ["Division", "School", "Census_No"]:
            if c not in df_s.columns:
                df_s[c] = ""
        df_s = df_s[["Division", "School", "Census_No"]].fillna("").astype(str)
    else:
        df_s = pd.DataFrame(columns=["Division", "School", "Census_No"])

    try:
        ws_l = sh.worksheet("Lists")
    except gspread.WorksheetNotFound:
        ws_l = sh.add_worksheet(title="Lists", rows=200, cols=10)

    l_vals = ws_l.get_all_values()
    lists_dict = {k: list(v) for k, v in DEFAULT_LISTS.items()}
    if len(l_vals) > 1 and "Divisions" in l_vals[0]:
        df_l = pd.DataFrame(l_vals[1:], columns=[h.strip() for h in l_vals[0]])
        for k in DEFAULT_LISTS:
            if k in df_l.columns:
                vals = [x.strip() for x in df_l[k].tolist() if x.strip()]
                if vals:
                    lists_dict[k] = vals
    else:
        save_lists(lists_dict, update_session=False)

    if "වෙනත් ගුරුවරුන්" not in lists_dict["Subjects"]:
        lists_dict["Subjects"].append("වෙනත් ගුරුවරුන්")

    return df_t, df_s, lists_dict


def ensure_sheet_capacity(ws, rows_needed, cols_needed):
    if ws.row_count < rows_needed:
        ws.add_rows(rows_needed - ws.row_count + 200)
    if ws.col_count < cols_needed:
        ws.add_cols(cols_needed - ws.col_count + 5)


def save_lists(lists_dict, update_session=True):
    sh = get_sheet()
    ws_l = sh.worksheet("Lists")
    keys = ["Divisions", "Subjects", "Qualifications", "Transfer_Types"]
    max_len = max(len(lists_dict[k]) for k in keys)
    rows = [keys] + [[lists_dict[k][i] if i < len(lists_dict[k]) else "" for k in keys] for i in range(max_len)]
    ensure_sheet_capacity(ws_l, len(rows) + 5, len(keys))
    ws_l.clear()
    ws_l.update("A1", rows, value_input_option="USER_ENTERED")
    if update_session:
        st.session_state["lists_dict"] = lists_dict


def save_teachers(df_t):
    sh = get_sheet()
    ws_t = sh.worksheet("Teachers")
    for c in TEACHER_COLS:
        if c not in df_t.columns:
            df_t[c] = ""
    df_clean = df_t[TEACHER_COLS].fillna("").astype(str)
    rows = [TEACHER_COLS] + df_clean.values.tolist()
    ensure_sheet_capacity(ws_t, len(rows) + 5, len(TEACHER_COLS))
    ws_t.clear()
    ws_t.update("A1", rows, value_input_option="USER_ENTERED")
    st.session_state["df_teachers"] = df_clean.copy()


def save_schools(df_s):
    sh = get_sheet()
    ws_s = sh.worksheet("Schools")
    df_clean = df_s[["Division", "School", "Census_No"]].fillna("").astype(str)
    rows = [["Division", "School", "Census_No"]] + df_clean.values.tolist()
    ensure_sheet_capacity(ws_s, len(rows) + 5, 3)
    ws_s.clear()
    ws_s.update("A1", rows, value_input_option="USER_ENTERED")
    st.session_state["df_schools"] = df_clean.copy()


def calc_duration(d):
    if not d or not isinstance(d, date):
        return ""
    today = date.today()
    if d > today:
        return "වලංගු නොවන දිනයකි"
    diff = relativedelta(today, d)
    return f"වසර {diff.years}, මාස {diff.months}, දින {diff.days}"


def split_subjects_cell(text):
    parts = [p.strip() for p in str(text).replace("/", ",").replace("\n", ",").split(",") if p.strip()]
    return (
        parts[0] if len(parts) > 0 else "",
        parts[1] if len(parts) > 1 else "",
        parts[2] if len(parts) > 2 else "",
    )


def build_print_html(df_view, cols, paper_size="A4 landscape", font_px=10, title_suffix="A4 Landscape"):
    th = "".join(f"<th>{html.escape(COL_LABELS_SI.get(c, str(c)))}</th>" for c in cols)
    trs = []
    for idx, (_, r) in enumerate(df_view.iterrows(), start=1):
        tds = f"<td>{idx}</td>" + "".join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols)
        trs.append(f"<tr>{tds}</tr>")
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            @page {{ size: {paper_size}; margin: 8mm; }}
            body {{ font-family: Arial, "Noto Sans Sinhala", sans-serif; margin: 6px; color: #111827; }}
            .bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
            .btn {{ background: #1e3a8a; color: #fff; border: none; padding: 7px 15px; border-radius: 5px; cursor: pointer; font-weight: 600; }}
            table {{ width: 100%; border-collapse: collapse; font-size: {font_px}px; table-layout: auto; }}
            th, td {{ border: 1px solid #333; padding: 3px 5px; text-align: left; word-break: break-word; vertical-align: top; }}
            th {{ background: #e5e7eb; font-weight: bold; }}
            @media print {{
                .btn {{ display: none; }}
                body {{ margin: 0; }}
            }}
        </style>
    </head>
    <body>
        <div class="bar">
            <div>
                <b>වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය — ගුරු තොරතුරු වාර්තාව ({title_suffix})</b><br>
                <small>මුද්‍රණය කළ දිනය: {now_s} | මුළු ගණන: {len(df_view)}</small>
            </div>
            <button class="btn" onclick="window.print()">🖨️ Print ({title_suffix})</button>
        </div>
        <table>
            <thead><tr><th>අංකය</th>{th}</tr></thead>
            <tbody>{"".join(trs)}</tbody>
        </table>
    </body>
    </html>
    """


if "loaded" not in st.session_state:
    try:
        t_df, s_df, l_dict = load_sheet_data()
        st.session_state["df_teachers"] = t_df
        st.session_state["df_schools"] = s_df
        st.session_state["lists_dict"] = l_dict
        st.session_state["loaded"] = True
    except Exception as e:
        st.error(f"Google Sheet සම්බන්ධ වීමේ දෝෂයක්: {e}")
        st.stop()

st.session_state.setdefault("reset_id", 0)
st.session_state.setdefault("nav", "📝 ඇතුළත් කිරීම")

with st.sidebar:
    st.markdown("### 🏫 කාර්යාල පද්ධතිය")
    st.caption("වම් කෙළවරේ ඇති **< / >** බොත්තමෙන් මෙනුව හකුළන්න / දිගහරින්න.")
    nav = st.radio(
        "ප්‍රධාන මෙනුව",
        [
            "📝 ඇතුළත් කිරීම",
            "📋 නාමලේඛනය & Print",
            "🏫 පාසල් & සංගණන",
            "⚙️ Master Dropdowns",
            "📤 Excel Upload",
        ],
        key="nav",
    )
    st.divider()
    if st.button("🔄 Sheet Reload", use_container_width=True):
        t_df, s_df, l_dict = load_sheet_data()
        st.session_state["df_teachers"] = t_df
        st.session_state["df_schools"] = s_df
        st.session_state["lists_dict"] = l_dict
        st.toast("Sheet data reloaded")

st.markdown(
    """
    <div class="main-header">
        <h2>🏫 වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය</h2>
        <p style="margin:0;">ගුරු තොරතුරු කළමනාකරණ පද්ධතිය</p>
    </div>
    """,
    unsafe_allow_html=True,
)

enable_keyboard_nav()

df_teachers = st.session_state["df_teachers"]
df_schools = st.session_state["df_schools"]
lists_dict = st.session_state["lists_dict"]
rid = st.session_state["reset_id"]

# 1. ENTRY FORM
if nav == "📝 ඇතුළත් කිරීම":
    st.subheader("📝 ගුරු තොරතුරු ඇතුළත් කිරීමේ පෝරමය")

    divs = lists_dict["Divisions"]
    c1, c2, c3 = st.columns([2, 3, 2])
    with c1:
        division = st.selectbox("කොට්ඨාසය *", divs, key=f"div_{rid}")
    sch_df = df_schools[df_schools["Division"] == division].sort_values("School")
    sch_opts = ["-- පාසල තෝරන්න --"] + sch_df["School"].tolist()
    with c2:
        school = st.selectbox("පාසලේ නම *", sch_opts, key=f"sch_{rid}")
    census_no = ""
    if school != "-- පාසල තෝරන්න --":
        m = sch_df[sch_df["School"] == school]
        if not m.empty:
            census_no = str(m.iloc[0]["Census_No"]).strip()
    with c3:
        st.markdown(f'<div class="census-box">සංගණන අංකය: {census_no or "---"}</div>', unsafe_allow_html=True)

    p1, p2, p3 = st.columns([3, 1.5, 2])
    with p1:
        name = st.text_input("ගුරුභවතාගේ සම්පූර්ණ නම *", key=f"name_{rid}")
    with p2:
        gender = st.selectbox("ස්ත්‍රී / පුරුෂ භාවය", ["ස්ත්‍රී", "පුරුෂ"], key=f"gen_{rid}")
    with p3:
        nic = st.text_input("ජාතික හැඳුනුම්පත් අංකය (NIC) *", key=f"nic_{rid}")

    p4, p5, p6 = st.columns([2, 2, 3])
    with p4:
        dob = st.date_input("උපන් දිනය", value=None, min_value=date(1955, 1, 1), max_value=date.today(), key=f"dob_{rid}")
    with p5:
        phone = st.text_input("දුරකථන අංකය", key=f"phone_{rid}")
    with p6:
        address = st.text_input("පෞද්ගලික ලිපිනය", key=f"addr_{rid}")

    s1, s2 = st.columns([3, 2])
    with s1:
        qual = st.selectbox("සුදුසුකම", lists_dict["Qualifications"], key=f"qual_{rid}")
    with s2:
        transfer = st.selectbox("මාරුවීම් ඉල්ලුම්", lists_dict["Transfer_Types"], key=f"tr_{rid}")

    d1, d2 = st.columns(2)
    with d1:
        first_date = st.date_input("මුල් පත්වීම් දිනය", value=None, min_value=date(1975, 1, 1), max_value=date.today(), key=f"fd_{rid}")
        total_dur = calc_duration(first_date)
        st.markdown(f'<div class="duration-box">මුළු සේවා කාලය: {total_dur or "---"}</div>', unsafe_allow_html=True)
    with d2:
        sch_date = st.date_input("පාසලට පැමිණි දිනය", value=None, min_value=date(1975, 1, 1), max_value=date.today(), key=f"sd_{rid}")
        sch_dur = calc_duration(sch_date)
        st.markdown(f'<div class="duration-box">පාසලේ සේවා කාලය: {sch_dur or "---"}</div>', unsafe_allow_html=True)

    master_subjects = lists_dict["Subjects"]
    opt_subjects = ["නැත"] + master_subjects

    sub1, sub2 = st.columns([2, 2])
    with sub1:
        app_sub = st.selectbox("පත්වීම් විෂය *", master_subjects, key=f"asub_{rid}")
    with sub2:
        app_sub_other = ""
        if app_sub in ("වෙනත් ගුරුවරුන්", "වෙනත්"):
            app_sub_other = st.text_input("පත්වීම් විෂය 'වෙනත් ගුරුවරුන්' නම් හේතුව සඳහන් කරන්න *", key=f"asub_o_{rid}")

    st.markdown("**ඉගැන්විය හැකි වෙනත් විෂයන් 3ක්:**")
    o1, o2, o3 = st.columns(3)
    with o1:
        os1 = st.selectbox("වෙනත් විෂය 1", opt_subjects, key=f"os1_{rid}")
    with o2:
        os2 = st.selectbox("වෙනත් විෂය 2", opt_subjects, key=f"os2_{rid}")
    with o3:
        os3 = st.selectbox("වෙනත් විෂය 3", opt_subjects, key=f"os3_{rid}")

    other_details = st.text_area("වෙනත් විස්තර (ගුරුභවතාට අදාළ අමතර සටහන්)", height=80, key=f"od_{rid}")

    b1, b2 = st.columns([2, 1])
    with b1:
        if st.button("💾 Save & Clear All", type="primary", use_container_width=True):
            if school == "-- පාසල තෝරන්න --" or not name.strip() or not nic.strip():
                st.error("⚠️ පාසල, නම සහ NIC අනිවාර්යයි.")
            elif app_sub in ("වෙනත් ගුරුවරුන්", "වෙනත්") and not app_sub_other.strip():
                st.error("⚠️ 'වෙනත් ගුරුවරුන්' සඳහා හේතුව ඇතුළත් කරන්න.")
            else:
                row = pd.DataFrame(
                    [
                        {
                            "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "Division": division,
                            "School": school,
                            "Census_No": census_no,
                            "Teacher_Name": name.strip(),
                            "Gender": gender,
                            "NIC": nic.strip(),
                            "DOB": dob.strftime("%Y-%m-%d") if dob else "",
                            "Phone": phone.strip(),
                            "Address": address.strip(),
                            "Qualification": qual,
                            "First_Appointment_Date": first_date.strftime("%Y-%m-%d") if first_date else "",
                            "Total_Service_Duration": total_dur,
                            "Present_School_Date": sch_date.strftime("%Y-%m-%d") if sch_date else "",
                            "School_Service_Duration": sch_dur,
                            "Appointment_Subject": app_sub,
                            "Appointment_Subject_Other": app_sub_other.strip() if app_sub in ("වෙනත් ගුරුවරුන්", "වෙනත්") else "",
                            "Other_Subject_1": "" if os1 == "නැත" else os1,
                            "Other_Subject_2": "" if os2 == "නැත" else os2,
                            "Other_Subject_3": "" if os3 == "නැත" else os3,
                            "Transfer_Request": transfer,
                            "Other_Details": other_details.strip(),
                        }
                    ]
                )
                save_teachers(pd.concat([df_teachers, row], ignore_index=True))
                st.session_state["reset_id"] += 1
                st.success("✅ Save විය. Dates ඇතුළු සියලුම fields clear විය.")
                st.rerun()
    with b2:
        if st.button("🧹 Clear Form", use_container_width=True):
            st.session_state["reset_id"] += 1
            st.rerun()

# 2. RECORDS, ANY-FIELD SEARCH & PRINT
elif nav == "📋 නාමලේඛනය & Print":
    st.subheader("📋 ගුරු නාමලේඛනය, සෙවීම සහ Print (A3 & A4 Landscape)")
    if df_teachers.empty:
        st.info("දත්ත නැත.")
    else:
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            fd = st.selectbox("කොට්ඨාසය", ["සියල්ල"] + sorted([x for x in df_teachers["Division"].dropna().unique() if str(x).strip()] + lists_dict["Divisions"]), key="r_div")
        with f2:
            fs = st.selectbox("ස්ථිර පාසල", ["සියල්ල"] + sorted([s for s in df_teachers["School"].dropna().unique() if str(s).strip()]), key="r_sch")
        with f3:
            fsub = st.selectbox("පත්වීම් විෂය", ["සියල්ල"] + sorted([s for s in df_teachers["Appointment_Subject"].dropna().unique() if str(s).strip()]), key="r_sub")
        with f4:
            ftr = st.selectbox("මාරුවීම් ඉල්ලුම්", ["සියල්ල"] + sorted([s for s in df_teachers["Transfer_Request"].dropna().unique() if str(s).strip()]), key="r_tr")

        g1, g2, g3, g4 = st.columns([2, 2, 3, 1])
        with g1:
            field_opts = ["සියලුම Fields"] + [c for c in TEACHER_COLS if c != "Timestamp"]
            f_col = st.selectbox("Field එක තෝරන්න", field_opts, format_func=lambda x: "සියලුම Fields" if x == "සියල්ුම Fields" else f"{COL_LABELS_SI.get(x, x)} ({x})", key="r_col")
        with g2:
            f_val = st.text_input("තෝරාගත් Field අගය", key="r_val")
        with g3:
            fq = st.text_input("පොදු සෙවුම (නම / NIC / පාසල / සංගණන / විෂය)", key="r_q")
        with g4:
            st.write("")
            st.write("")
            if st.button("Reset", use_container_width=True):
                for k in ["r_div", "r_sch", "r_sub", "r_tr", "r_col", "r_val", "r_q"]:
                    st.session_state.pop(k, None)
                st.rerun()

        view_df = df_teachers.copy()
        if fd != "සියල්ල":
            view_df = view_df[view_df["Division"] == fd]
        if fs != "සියල්ල":
            view_df = view_df[view_df["School"] == fs]
        if fsub != "සියල්ල":
            view_df = view_df[view_df["Appointment_Subject"] == fsub]
        if ftr != "සියල්ල":
            view_df = view_df[view_df["Transfer_Request"] == ftr]

        if f_col != "සියලුම Fields" and f_val.strip():
            fv = f_val.strip().lower()
            view_df = view_df[view_df[f_col].astype(str).str.lower().str.contains(fv, na=False)]

        if fq.strip():
            q = fq.strip().lower()
            mask = pd.Series(False, index=view_df.index)
            for col in TEACHER_COLS:
                if col in view_df.columns:
                    mask = mask | view_df[col].astype(str).str.lower().str.contains(q, na=False)
            view_df = view_df[mask]

        is_filtered = (
            fd != "සියල්ල"
            or fs != "සියල්ල"
            or fsub != "සියල්ල"
            or ftr != "සියල්ල"
            or (f_col != "සියලුම Fields" and bool(f_val.strip()))
            or bool(fq.strip())
        )

        st.caption(f"හමුවූ වාර්තා: {len(view_df)} / {len(df_teachers)}")

        edited = st.data_editor(view_df, num_rows="dynamic", use_container_width=True)
        if st.button("💾 Save Table Changes", type="primary"):
            if not is_filtered:
                save_teachers(edited)
            else:
                rem = df_teachers.drop(view_df.index)
                save_teachers(pd.concat([rem, edited], ignore_index=True))
            st.success("✅ Save විය.")

        st.divider()
        st.markdown("### 🖨️ Print වාර්තා ලබාගැනීම")
        print_mode = st.radio(
            "Print ක්‍රමය තෝරන්න:",
            [
                "📄 A4 Landscape (තෝරාගත් Fields පමණක්)",
                "🗞️ A3 Landscape (මුළු Sheet එකම - සියලුම Fields)",
            ],
            horizontal=True,
        )

        if print_mode == "🗞️ A3 Landscape (මුළු Sheet එකම - සියලුම Fields)":
            full_cols = [c for c in TEACHER_COLS if c != "Timestamp"]
            if not edited.empty:
                components.html(
                    build_print_html(edited, full_cols, paper_size="A3 landscape", font_px=8, title_suffix="A3 Landscape - Full Sheet"),
                    height=500,
                    scrolling=True,
                )
        else:
            default_a4_cols = [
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
            selectable = [c for c in TEACHER_COLS if c != "Timestamp"]
            sel_cols = st.multiselect(
                "A4 Landscape Print සඳහා අවශ්‍ය Fields තෝරන්න:",
                options=selectable,
                default=[c for c in default_a4_cols if c in selectable],
                format_func=lambda x: f"{COL_LABELS_SI.get(x, x)} ({x})",
            )
            if sel_cols and not edited.empty:
                components.html(
                    build_print_html(edited, sel_cols, paper_size="A4 landscape", font_px=10, title_suffix="A4 Landscape"),
                    height=500,
                    scrolling=True,
                )

# 3. SCHOOLS & CENSUS
elif nav == "🏫 පාසල් & සංගණන":
    st.subheader("🏫 පාසල් සහ සංගණන අංක")
    c1, c2, c3, c4 = st.columns([2, 3, 2, 1.5])
    with c1:
        sd = st.selectbox("කොට්ඨාසය", lists_dict["Divisions"])
    with c2:
        sn = st.text_input("පාසලේ නම")
    with c3:
        sc = st.text_input("සංගණන අංකය")
    with c4:
        st.write("")
        st.write("")
        if st.button("➕ Add", use_container_width=True) and sn.strip():
            new_s = pd.DataFrame([{"Division": sd, "School": sn.strip(), "Census_No": sc.strip()}])
            merged = pd.concat([df_schools, new_s], ignore_index=True).drop_duplicates(subset=["Division", "School"], keep="last")
            save_schools(merged)
            st.success("✅ එකතු විය.")
            st.rerun()

    ed_s = st.data_editor(df_schools, num_rows="dynamic", use_container_width=True)
    if st.button("💾 Save Schools", type="primary"):
        save_schools(ed_s)
        st.success("✅ Save විය.")

# 4. MASTER DROPDOWNS
elif nav == "⚙️ Master Dropdowns":
    st.subheader("⚙️ Single Master Dropdown Lists")
    c1, c2 = st.columns(2)
    with c1:
        div_t = st.text_area("කොට්ඨාස (Divisions)", "\n".join(lists_dict["Divisions"]), height=120)
        tr_t = st.text_area("මාරුවීම් (Transfer Types)", "\n".join(lists_dict["Transfer_Types"]), height=120)
    with c2:
        sub_t = st.text_area("විෂයයන් (පත්වීම් + ඉගැන්විය හැකි 3ටම ඒකයි)", "\n".join(lists_dict["Subjects"]), height=220)
        qual_t = st.text_area("සුදුසුකම් (Qualifications)", "\n".join(lists_dict["Qualifications"]), height=130)

    if st.button("💾 Save Master Lists", type="primary"):
        new_l = {
            "Divisions": [x.strip() for x in div_t.splitlines() if x.strip()],
            "Transfer_Types": [x.strip() for x in tr_t.splitlines() if x.strip()],
            "Subjects": [x.strip() for x in sub_t.splitlines() if x.strip()],
            "Qualifications": [x.strip() for x in qual_t.splitlines() if x.strip()],
        }
        save_lists(new_l, update_session=True)
        st.success("✅ Save විය.")

# 5. EXCEL UPLOAD
elif nav == "📤 Excel Upload":
    st.subheader("📤 Excel (.xlsx) Bulk Upload")
    up = st.file_uploader("Excel ගොනුව තෝරන්න", type=["xlsx"])
    if up:
        xl = pd.ExcelFile(up)
        u1, u2 = st.columns([3, 1])
        with u1:
            sh_name = st.selectbox("Sheet", xl.sheet_names)
        with u2:
            hdr_row = st.number_input("Header row (0-based)", min_value=0, max_value=20, value=0, step=1)

        df_xl = pd.read_excel(up, sheet_name=sh_name, header=int(hdr_row), dtype=str).fillna("")
        df_xl.columns = [str(c).strip() for c in df_xl.columns]
        st.caption(f"Excel rows: {len(df_xl)} | Columns: {len(df_xl.columns)}")
        st.dataframe(df_xl.head(5), use_container_width=True)

        if st.button("📥 Excel වලින් Dropdowns + Schools Sync කරන්න"):
            c_div = next((c for c in df_xl.columns if "කොට්ඨාස" in c), None)
            c_sch = next((c for c in df_xl.columns if "පාසලේ නම" in c), None)
            c_cen = next((c for c in df_xl.columns if "සංගණන" in c), None)
            c_qual = next((c for c in df_xl.columns if "සුදුසුකම" in c), None)
            c_subs = [c for c in df_xl.columns if "විෂය" in c]

            if c_div:
                vals = [str(x).strip() for x in df_xl[c_div].unique() if str(x).strip()]
                lists_dict["Divisions"] = sorted(list(set(lists_dict["Divisions"] + vals)))
            if c_qual:
                vals = [str(x).strip() for x in df_xl[c_qual].unique() if str(x).strip()]
                lists_dict["Qualifications"] = sorted(list(set(lists_dict["Qualifications"] + vals)))

            subs = set()
            for sc in c_subs:
                for val in df_xl[sc]:
                    for p in str(val).replace("/", ",").replace("\n", ",").split(","):
                        if p.strip():
                            subs.add(p.strip())
            if subs:
                lists_dict["Subjects"] = sorted(list(set(lists_dict["Subjects"] + list(subs))))
            if "වෙනත් ගුරුවරුන්" not in lists_dict["Subjects"]:
                lists_dict["Subjects"].append("වෙනත් ගුරුවරුන්")
            save_lists(lists_dict, update_session=True)

            if c_sch:
                rows_s = []
                for _, r in df_xl.iterrows():
                    sn = str(r[c_sch]).strip()
                    if not sn:
                        continue
                    dn = str(r[c_div]).strip() if c_div else lists_dict["Divisions"][0]
                    cn = str(r[c_cen]).strip() if c_cen else ""
                    rows_s.append({"Division": dn, "School": sn, "Census_No": cn})
                if rows_s:
                    merged_s = pd.concat([df_schools, pd.DataFrame(rows_s)], ignore_index=True).drop_duplicates(subset=["Division", "School"], keep="last")
                    save_schools(merged_s)
            st.success("✅ Sync විය.")

        aliases = {
            "Census_No": ["සංගණන අංකය"],
            "Division": ["කොට්ඨාසය"],
            "School": ["පාසලේ නම"],
            "Teacher_Name": ["ගුරු භවතාගේ නම", "ගුරුභවතාගේ නම", "නම"],
            "Gender": ["ස්ත්‍රී/පුරුෂ භාවය", "ස්ත්‍රී / පුරුෂ"],
            "Appointment_Subject": ["පත්වීම් ලිපියට අනුව විෂය", "පත්වීම් විෂය"],
            "Other_Subject_1": ["ඉගැන්විය හැකි වෙනත් විෂයයන්"],
            "Address": ["පෞද්ගලික ලිපිනය", "ලිපිනය"],
            "DOB": ["උපන්දිනය", "උපන් දිනය"],
            "Qualification": ["සුදුසුකම"],
            "NIC": ["ජා.හැ. අංකය", "NIC"],
            "First_Appointment_Date": ["මුල් පත්වීම් දිනය"],
            "Present_School_Date": ["පාසලට පැමිණි දිනය"],
            "Phone": ["දුරකථන අංකය"],
        }

        xl_cols = ["-- Skip --"] + df_xl.columns.tolist()
        targets = [c for c in TEACHER_COLS if c != "Timestamp"]
        mapping = {}
        ui_cols = st.columns(3)
        for i, f in enumerate(targets):
            with ui_cols[i % 3]:
                idx_def = 0
                cands = [x.lower().strip() for x in aliases.get(f, [f])]
                for idx, xc in enumerate(xl_cols):
                    if xc.lower().strip() in cands:
                        idx_def = idx
                        break
                mapping[f] = st.selectbox(f, xl_cols, index=idx_def, key=f"m_{f}")

        if st.button("🚀 Upload Excel Data", type="primary"):
            now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            recs = []
            blank_rows = 0
            for _, r in df_xl.iterrows():
                rec = {"Timestamp": now_s}
                for f in targets:
                    mc = mapping[f]
                    rec[f] = str(r[mc]).strip() if mc != "-- Skip --" else ""

                if not any(rec[f] for f in targets):
                    blank_rows += 1
                    continue

                if rec["Other_Subject_1"] and not rec["Other_Subject_2"] and not rec["Other_Subject_3"]:
                    s1, s2, s3 = split_subjects_cell(rec["Other_Subject_1"])
                    rec["Other_Subject_1"], rec["Other_Subject_2"], rec["Other_Subject_3"] = s1, s2, s3

                if not rec["Census_No"] and rec["School"]:
                    m = df_schools[df_schools["School"].str.strip() == rec["School"]]
                    if not m.empty:
                        rec["Census_No"] = str(m.iloc[0]["Census_No"]).strip()

                for d_col, dur_col in [
                    ("First_Appointment_Date", "Total_Service_Duration"),
                    ("Present_School_Date", "School_Service_Duration"),
                ]:
                    if rec[d_col] and not rec[dur_col]:
                        try:
                            pd_d = pd.to_datetime(rec[d_col]).date()
                            rec[d_col] = pd_d.strftime("%Y-%m-%d")
                            rec[dur_col] = calc_duration(pd_d)
                        except Exception:
                            pass
                recs.append(rec)

            if recs:
                save_teachers(pd.concat([df_teachers, pd.DataFrame(recs)], ignore_index=True))
                st.success(f"✅ {len(recs)} rows uploaded (blank skipped: {blank_rows}).")
            else:
                st.warning("⚠️ Upload කරන්න valid rows හමු වුණේ නෑ. Header row හෝ column mapping පරීක්ෂා කරන්න.")
