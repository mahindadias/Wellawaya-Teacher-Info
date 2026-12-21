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

# =========================================================
# Single Sheet & Single Tab Configuration (Teachers only)
# =========================================================
SHEET_NAME = "Wellawaya_Teacher_Info"
TEACHERS_WS_NAME = "Teachers"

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


def _normalize_service_account_info(raw_info: dict) -> dict:
    info = dict(raw_info)
    pk = info.get("private_key", "")
    if isinstance(pk, str):
        pk = (
            pk.replace("\r\n", "\n")
            .replace("\\r\\n", "\n")
            .replace("\\n", "\n")
            .strip()
        )
        if pk and not pk.endswith("\n"):
            pk += "\n"
        info["private_key"] = pk
    return info


@st.cache_resource
def get_client():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    if "gcp_service_account" in st.secrets:
        info = _normalize_service_account_info(st.secrets["gcp_service_account"])
        creds = Credentials.from_service_account_info(info, scopes=scopes)
    else:
        creds = Credentials.from_service_account_file("credentials.json", scopes=scopes)
    return gspread.authorize(creds)


def get_sheet():
    return get_client().open(SHEET_NAME)


def ensure_ws(sh, title: str, headers: list[str], rows: int = 1000):
    try:
        ws = sh.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=title, rows=rows, cols=max(25, len(headers) + 3))
        ws.update("A1", [headers], value_input_option="USER_ENTERED")
        return ws

    existing = [str(h).strip() for h in ws.row_values(1)]
    if not existing:
        ws.update("A1", [headers], value_input_option="USER_ENTERED")
    return ws


def load_sheet_data():
    sh = get_sheet()

    ws_t = ensure_ws(sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1000)
    t_vals = ws_t.get_all_values()
    if len(t_vals) > 1:
        raw_hdrs = [str(h).strip() for h in t_vals[0]]
        df_t = pd.DataFrame(
            [(list(r) + [""] * len(raw_hdrs))[: len(raw_hdrs)] for r in t_vals[1:]],
            columns=raw_hdrs,
        )
        for c in TEACHER_COLS:
            if c not in df_t.columns:
                df_t[c] = ""
        df_t = df_t[TEACHER_COLS].fillna("").astype(str)
    else:
        df_t = pd.DataFrame(columns=TEACHER_COLS)

    ws_s = ensure_ws(sh, "Schools", ["Division", "School", "Census_No"], rows=300)
    s_vals = ws_s.get_all_values()
    if len(s_vals) > 1:
        s_hdrs = [str(h).strip() for h in s_vals[0]]
        df_s = pd.DataFrame(
            [(list(r) + [""] * len(s_hdrs))[: len(s_hdrs)] for r in s_vals[1:]],
            columns=s_hdrs,
        )
        for c in ["Division", "School", "Census_No"]:
            if c not in df_s.columns:
                df_s[c] = ""
        df_s = df_s[["Division", "School", "Census_No"]].fillna("").astype(str)
    else:
        df_s = pd.DataFrame(columns=["Division", "School", "Census_No"])

    ws_l = ensure_ws(sh, "Lists", ["Divisions", "Subjects", "Qualifications", "Transfer_Types"], rows=200)
    l_vals = ws_l.get_all_values()
    lists_dict = {k: list(v) for k, v in DEFAULT_LISTS.items()}
    if len(l_vals) > 1 and "Divisions" in [str(x).strip() for x in l_vals[0]]:
        l_hdrs = [str(h).strip() for h in l_vals[0]]
        df_l = pd.DataFrame(
            [(list(r) + [""] * len(l_hdrs))[: len(l_hdrs)] for r in l_vals[1:]],
            columns=l_hdrs,
        )
        for k in DEFAULT_LISTS:
            if k in df_l.columns:
                vals = [str(x).strip() for x in df_l[k].tolist() if str(x).strip()]
                if vals:
                    lists_dict[k] = list(dict.fromkeys(vals))
    else:
        save_lists(lists_dict, update_session=False)

    if "වෙනත් ගුරුවරුන්" not in lists_dict["Subjects"]:
        lists_dict["Subjects"].append("වෙනත් ගුරුවරුන්")

    return df_t, df_s, lists_dict


def save_lists(lists_dict, update_session=True):
    sh = get_sheet()
    ws_l = ensure_ws(sh, "Lists", ["Divisions", "Subjects", "Qualifications", "Transfer_Types"], rows=200)
    keys = ["Divisions", "Subjects", "Qualifications", "Transfer_Types"]
    max_len = max(len(lists_dict[k]) for k in keys)
    rows = [keys] + [[lists_dict[k][i] if i < len(lists_dict[k]) else "" for k in keys] for i in range(max_len)]
    ws_l.clear()
    ws_l.update("A1", rows, value_input_option="USER_ENTERED")
    if update_session:
        st.session_state["lists_dict"] = lists_dict


def save_teachers(df_t: pd.DataFrame):
    sh = get_sheet()
    ws_t = ensure_ws(sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1000)
    df_clean = df_t.copy()
    for c in TEACHER_COLS:
        if c not in df_clean.columns:
            df_clean[c] = ""
    df_clean = df_clean[TEACHER_COLS].fillna("").astype(str)
    rows = [TEACHER_COLS] + df_clean.values.tolist()
    ws_t.clear()
    ws_t.update("A1", rows, value_input_option="USER_ENTERED")
    st.session_state["df_teachers"] = df_clean.copy()


def append_teacher_row(row_dict: dict):
    sh = get_sheet()
    ws_t = ensure_ws(sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1000)
    ordered = [str(row_dict.get(c, "")).strip() for c in TEACHER_COLS]
    ws_t.append_row(ordered, value_input_option="USER_ENTERED")
    cur_df = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS))
    st.session_state["df_teachers"] = pd.concat(
        [cur_df, pd.DataFrame([ordered], columns=TEACHER_COLS)], ignore_index=True
    )


def save_schools(df_s: pd.DataFrame):
    sh = get_sheet()
    ws_s = ensure_ws(sh, "Schools", ["Division", "School", "Census_No"], rows=300)
    df_clean = df_s[["Division", "School", "Census_No"]].fillna("").astype(str)
    rows = [["Division", "School", "Census_No"]] + df_clean.values.tolist()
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


def build_grouped_print_html(
    df_view: pd.DataFrame,
    cols: list[str],
    paper_size: str = "A4 landscape",
    font_px: float = 9.5,
    title_suffix: str = "School-wise Grouped Report",
) -> str:
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    df_sorted = df_view.copy()
    df_sorted["_school_sort"] = df_sorted["School"].astype(str).str.strip()
    df_sorted = df_sorted.sort_values(by=["_school_sort", "Teacher_Name"], kind="stable")

    th = "".join(f"<th>{html.escape(COL_LABELS_SI.get(c, str(c)))}</th>" for c in cols)
    sections_html = []

    for school_name, grp in df_sorted.groupby("_school_sort", sort=False):
        div_val = ", ".join(sorted({str(x).strip() for x in grp["Division"] if str(x).strip()}))
        cen_val = ", ".join(sorted({str(x).strip() for x in grp["Census_No"] if str(x).strip()}))

        subj_counts = (
            grp["Appointment_Subject"]
            .astype(str)
            .replace("", "සඳහන් කර නැත")
            .value_counts()
        )
        subj_summary = " | ".join(
            f"{html.escape(k)}: <b>{v}</b>" for k, v in subj_counts.items()
        )

        trs = []
        for idx, (_, r) in enumerate(grp.iterrows(), start=1):
            tds = f"<td>{idx}</td>" + "".join(
                f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols
            )
            trs.append(f"<tr>{tds}</tr>")

        sections_html.append(
            f"""
            <div class="school-block">
                <div class="school-header">
                    <div>
                        <span class="school-title">🏫 {html.escape(school_name or 'පාසල සඳහන් කර නැත')}</span>
                        <span class="meta"> | කොට්ඨාසය: {html.escape(div_val or '-')} | සංගණන අංකය: {html.escape(cen_val or '-')} | මුළු ගුරුවරු: <b>{len(grp)}</b></span>
                    </div>
                    <div class="subj-totals"><b>විෂය Total:</b> {subj_summary}</div>
                </div>
                <table>
                    <thead><tr><th>අංකය</th>{th}</tr></thead>
                    <tbody>{"".join(trs)}</tbody>
                </table>
            </div>
            """
        )

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            @page {{ size: {paper_size}; margin: 8mm; }}
            body {{ font-family: Arial, "Noto Sans Sinhala", sans-serif; margin: 6px; color: #111827; }}
            .bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
            .btn {{ background: #1e3a8a; color: #fff; border: none; padding: 7px 15px; border-radius: 5px; cursor: pointer; font-weight: 600; }}
            .school-block {{ margin-bottom: 16px; page-break-inside: avoid; }}
            .school-header {{ background: #eff6ff; border: 1px solid #93c5fd; border-left: 5px solid #1d4ed8; padding: 6px 10px; border-radius: 4px; margin-bottom: 4px; }}
            .school-title {{ font-size: 13px; font-weight: 700; color: #1e3a8a; }}
            .meta {{ font-size: 11px; color: #374151; }}
            .subj-totals {{ font-size: 11px; color: #0f172a; margin-top: 3px; }}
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
                <b>වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය — පාසල් අනුපිළිවෙළට ගුරු වාර්තාව ({title_suffix})</b><br>
                <small>මුද්‍රණය කළ දිනය: {now_s} | මුළු පාසල්: {df_sorted["_school_sort"].nunique()} | මුළු ගුරුවරු: {len(df_sorted)}</small>
            </div>
            <button class="btn" onclick="window.print()">🖨️ Print ({title_suffix})</button>
        </div>
        {"".join(sections_html)}
    </body>
    </html>
    """


def build_subject_summary_df(
    df_view: pd.DataFrame, include_other_subjects: bool = False
) -> pd.DataFrame:
    if df_view.empty:
        return pd.DataFrame(columns=["Subject", "Schools_Count", "Teachers_Count"])

    records = []
    for _, r in df_view.iterrows():
        school = str(r.get("School", "")).strip() or "සඳහන් කර නැත"
        main_sub = str(r.get("Appointment_Subject", "")).strip() or "සඳහන් කර නැත"
        records.append((school, main_sub))

        if include_other_subjects:
            for col in ("Other_Subject_1", "Other_Subject_2", "Other_Subject_3"):
                sub = str(r.get(col, "")).strip()
                if sub and sub != "නැත":
                    records.append((school, sub))

    sub_df = pd.DataFrame(records, columns=["School", "Subject"])
    summary = (
        sub_df.groupby("Subject", as_index=False)
        .agg(
            Schools_Count=("School", "nunique"),
            Teachers_Count=("School", "count"),
        )
        .sort_values(by=["Teachers_Count", "Subject"], ascending=[False, True], kind="stable")
        .reset_index(drop=True)
    )
    return summary


def build_school_subject_matrix(
    df_view: pd.DataFrame, include_other_subjects: bool = False
) -> pd.DataFrame:
    if df_view.empty:
        return pd.DataFrame()

    rows = []
    for _, r in df_view.iterrows():
        school = str(r.get("School", "")).strip() or "සඳහන් කර නැත"
        main_sub = str(r.get("Appointment_Subject", "")).strip() or "සඳහන් කර නැත"
        rows.append({"School": school, "Subject": main_sub})
        if include_other_subjects:
            for col in ("Other_Subject_1", "Other_Subject_2", "Other_Subject_3"):
                sub = str(r.get(col, "")).strip()
                if sub and sub != "නැත":
                    rows.append({"School": school, "Subject": sub})

    m_df = pd.DataFrame(rows)
    matrix = pd.crosstab(m_df["School"], m_df["Subject"])
    matrix["Total"] = matrix.sum(axis=1)
    matrix = matrix.sort_index()
    totals_row = matrix.sum(axis=0).to_frame().T
    totals_row.index = ["TOTAL (සියලුම පාසල්)"]
    return pd.concat([matrix, totals_row], axis=0)


def build_subject_summary_a4_html(
    summary_df: pd.DataFrame,
    title_suffix: str = "A4 Summary",
    orientation: str = "portrait",
    filters_note: str = "",
) -> str:
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    total_teachers = int(summary_df["Teachers_Count"].sum()) if not summary_df.empty else 0

    trs = []
    for idx, (_, r) in enumerate(summary_df.iterrows(), start=1):
        trs.append(
            f"<tr>"
            f"<td class='num'>{idx}</td>"
            f"<td>{html.escape(str(r['Subject']))}</td>"
            f"<td class='num'>{int(r['Schools_Count'])}</td>"
            f"<td class='num'><b>{int(r['Teachers_Count'])}</b></td>"
            f"</tr>"
        )

    total_row = (
        f"<tr class='total-row'>"
        f"<td colspan='2'><b>මුළු එකතුව (Grand Total)</b></td>"
        f"<td class='num'>-</td>"
        f"<td class='num'><b>{total_teachers}</b></td>"
        f"</tr>"
    )

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            @page {{ size: A4 {orientation}; margin: 12mm; }}
            body {{ font-family: Arial, "Noto Sans Sinhala", sans-serif; margin: 10px; color: #111827; }}
            .bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; border-bottom: 2px solid #1e3a8a; padding-bottom: 8px; }}
            .btn {{ background: #1e3a8a; color: #fff; border: none; padding: 7px 15px; border-radius: 5px; cursor: pointer; font-weight: 600; }}
            .meta {{ font-size: 11px; color: #4b5563; margin-top: 2px; }}
            table {{ width: 100%; border-collapse: collapse; font-size: 11px; }}
            th, td {{ border: 1px solid #333; padding: 5px 8px; vertical-align: middle; }}
            th {{ background: #e5e7eb; font-weight: 700; text-align: left; }}
            td.num, th.num {{ text-align: right; }}
            tr.total-row td {{ background: #dbeafe; font-size: 12px; border-top: 2px solid #1e3a8a; }}
            @media print {{
                .btn {{ display: none; }}
                body {{ margin: 0; }}
            }}
        </style>
    </head>
    <body>
        <div class="bar">
            <div>
                <div style="font-size:15px; font-weight:700; color:#1e3a8a;">
                    වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය — විෂය Total Summary ({title_suffix})
                </div>
                <div class="meta">මුද්‍රණය කළ දිනය: {now_s} | {html.escape(filters_note)}</div>
            </div>
            <button class="btn" onclick="window.print()">🖨️ Print A4 Summary</button>
        </div>
        <table>
            <thead>
                <tr>
                    <th style="width:55px;">අංකය</th>
                    <th>විෂය (Subject Category)</th>
                    <th class="num" style="width:110px;">පාසල් ගණන</th>
                    <th class="num" style="width:120px;">ගුරුවරු ගණන</th>
                </tr>
            </thead>
            <tbody>
                {"".join(trs)}
                {total_row}
            </tbody>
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

# ---------------------------------------------------------
# COLLAPSIBLE SIDEBAR NAVIGATION
# ---------------------------------------------------------
with st.sidebar:
    st.markdown("### 🏫 කාර්යාල පද්ධතිය")
    st.caption("වම් කෙළවරේ ඇති **< / >** බොත්තමෙන් මෙම මෙනුව හකුළන්න / දිගහරින්න පුළුවන්.")
    nav = st.radio(
        "ප්‍රධාන මෙනුව",
        [
            "📝 ඇතුළත් කිරීම",
            "🔍 සෙවීම (Search Only)",
            "📋 නාමලේඛනය & Print",
            "🏫 පාසල් & සංගණන",
            "⚙️ Master Dropdowns",
            "📤 Excel Upload",
        ],
        key="nav",
    )
    st.divider()
    st.caption(f"Sheet: **{SHEET_NAME}**")
    st.caption(f"Tab: **{TEACHERS_WS_NAME}** (Single Tab)")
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

# ---------------------------------------------------------
# 1. ENTRY FORM (Teachers tab only)
# ---------------------------------------------------------
if nav == "📝 ඇතුළත් කිරීම":
    st.subheader("📝 ගුරු තොරතුරු ඇතුළත් කිරීමේ පෝරමය (Teachers Tab පමණි)")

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
                row_dict = {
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
                append_teacher_row(row_dict)
                st.session_state["reset_id"] += 1
                st.success(f"✅ `{SHEET_NAME}` → `{TEACHERS_WS_NAME}` tab එකට Save විය. Fields clear විය.")
                st.rerun()
    with b2:
        if st.button("🧹 Clear Form", use_container_width=True):
            st.session_state["reset_id"] += 1
            st.rerun()

# ---------------------------------------------------------
# 2. SEARCH ONLY BAR (NO EDIT / NO DELETE)
# ---------------------------------------------------------
elif nav == "🔍 සෙවීම (Search Only)":
    st.subheader("🔍 ගුරු තොරතුරු සෙවීම (Search Only)")
    st.caption("මෙම පිටුව සෙවීම සඳහා පමණි — දත්ත වෙනස් කිරීම හෝ මැකීම සිදු නොවේ.")

    if df_teachers.empty:
        st.info("දත්ත නැත.")
    else:
        s_col1, s_col2 = st.columns([3, 1])
        with s_col1:
            search_text = st.text_input(
                "Search Bar (නම / NIC / පාසල / සංගණන අංකය / විෂය / දුරකථන අංකය)",
                placeholder="උදා: 945241519V හෝ වෙහෙරයාය හෝ ගණිතය...",
            )
        with s_col2:
            search_div = st.selectbox("කොට්ඨාසය", ["සියල්ල"] + lists_dict["Divisions"])

        res_df = df_teachers.copy()
        if search_div != "සියල්ල":
            res_df = res_df[res_df["Division"] == search_div]

        q = search_text.strip().lower()
        if q:
            mask = pd.Series(False, index=res_df.index)
            for c in TEACHER_COLS:
                mask = mask | res_df[c].astype(str).str.lower().str.contains(q, na=False, regex=False)
            res_df = res_df[mask]

        st.markdown(f"**හමු වූ වාර්තා ගණන:** {len(res_df)}")
        display_cols = [c for c in TEACHER_COLS if c != "Timestamp"]
        st.dataframe(
            res_df[display_cols].rename(columns=COL_LABELS_SI),
            use_container_width=True,
            hide_index=True,
            height=460,
        )

# ---------------------------------------------------------
# 3. RECORDS & PRINT (SCHOOL-WISE + A3/A4 + SUBJECT SUMMARY)
# ---------------------------------------------------------
elif nav == "📋 නාමලේඛනය & Print":
    st.subheader("📋 ගුරු නාමලේඛනය (පාසල් අනුපිළිවෙළට) & Print")
    if df_teachers.empty:
        st.info("දත්ත නැත.")
    else:
        f1, f2, f3 = st.columns(3)
        with f1:
            fd = st.selectbox("කොට්ඨාසය", ["සියල්ල"] + lists_dict["Divisions"])
        with f2:
            fs = st.selectbox("පාසල", ["සියල්ල"] + sorted(df_teachers["School"].dropna().unique().tolist()))
        with f3:
            fq = st.text_input("නම / NIC සොයන්න")

        view_df = df_teachers.copy()
        if fd != "සියල්ල":
            view_df = view_df[view_df["Division"] == fd]
        if fs != "සියල්ල":
            view_df = view_df[view_df["School"] == fs]
        if fq.strip():
            q = fq.strip().lower()
            view_df = view_df[
                view_df["Teacher_Name"].str.lower().str.contains(q, na=False)
                | view_df["NIC"].str.lower().str.contains(q, na=False)
            ]

        view_df = view_df.sort_values(by=["School", "Teacher_Name"], kind="stable")

        st.markdown("### 🏫 පාසල් අනුව විෂය Total & ගුරු විස්තර (Screen View)")
        for school_name, grp in view_df.groupby("School", sort=False):
            subj_counts = (
                grp["Appointment_Subject"]
                .astype(str)
                .replace("", "සඳහන් කර නැත")
                .value_counts()
            )
            subj_text = " | ".join(f"**{k}**: {v}" for k, v in subj_counts.items())
            census_val = ", ".join(sorted({str(x).strip() for x in grp["Census_No"] if str(x).strip()}))

            with st.expander(
                f"🏫 {school_name or 'පාසල සඳහන් කර නැත'}  (සංගණන: {census_val or '-'} | ගුරුවරු: {len(grp)})",
                expanded=True,
            ):
                st.markdown(f"**විෂය Total:** {subj_text}")
                show_cols = [c for c in TEACHER_COLS if c != "Timestamp"]
                st.dataframe(
                    grp[show_cols].rename(columns=COL_LABELS_SI),
                    use_container_width=True,
                    hide_index=True,
                )

        st.divider()
        st.markdown("### 🖨️ Print වාර්තා ලබාගැනීම (පාසල් අනුපිළිවෙළට)")
        print_mode = st.radio(
            "Print ක්‍රමය තෝරන්න:",
            [
                "📄 A4 Landscape (ඔයා තෝරන Fields පමණක්)",
                "🗞️ A3 Landscape (මුළු Sheet එකම - සියලුම Fields)",
            ],
            horizontal=True,
        )

        if print_mode == "🗞️ A3 Landscape (මුළු Sheet එකම - සියලුම Fields)":
            full_cols = [c for c in TEACHER_COLS if c != "Timestamp"]
            if not view_df.empty:
                components.html(
                    build_grouped_print_html(
                        view_df,
                        full_cols,
                        paper_size="A3 landscape",
                        font_px=7.5,
                        title_suffix="A3 Landscape - School-wise Full",
                    ),
                    height=580,
                    scrolling=True,
                )
        else:
            default_a4_cols = [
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
            selectable = [c for c in TEACHER_COLS if c != "Timestamp"]
            sel_cols = st.multiselect(
                "A4 Landscape Print සඳහා අවශ්‍ය Fields තෝරන්න:",
                options=selectable,
                default=[c for c in default_a4_cols if c in selectable],
                format_func=lambda x: f"{COL_LABELS_SI.get(x, x)} ({x})",
            )
            if sel_cols and not view_df.empty:
                components.html(
                    build_grouped_print_html(
                        view_df,
                        sel_cols,
                        paper_size="A4 landscape",
                        font_px=9.5,
                        title_suffix="A4 Landscape - School-wise",
                    ),
                    height=580,
                    scrolling=True,
                )

        st.divider()
        st.markdown("### 📊 විෂය Total Summary (Category Wise — A4 කොළයට Print)")

        sc1, sc2, sc3 = st.columns([2, 2, 2])
        with sc1:
            inc_other_subs = st.checkbox(
                "Other_Subject_1..3 විෂයනුත් ඇතුළත් කරන්න",
                value=False,
                key="inc_other_subs",
            )
        with sc2:
            a4_orient = st.radio(
                "A4 Print Orientation",
                ["portrait", "landscape"],
                horizontal=True,
                key="a4_sum_orient",
            )
        with sc3:
            show_matrix = st.checkbox(
                "පාසල් × විෂය Matrix Table පෙන්වන්න",
                value=False,
                key="show_school_sub_matrix",
            )

        summary_df = build_subject_summary_df(view_df, include_other_subjects=inc_other_subs)
        if not summary_df.empty:
            summary_si = summary_df.rename(
                columns={
                    "Subject": "විෂය",
                    "Schools_Count": "පාසල් ගණන",
                    "Teachers_Count": "ගුරුවරු ගණන",
                }
            )
            st.dataframe(summary_si, use_container_width=True, hide_index=True)

            filter_note = f"කොට්ඨාසය: {fd} | පාසල: {fs} | ගුරුවරු: {len(view_df)}"
            sum_title = "All Assigned Subjects" if inc_other_subs else "Appointment Subjects"
            components.html(
                build_subject_summary_a4_html(
                    summary_df,
                    title_suffix=sum_title,
                    orientation=a4_orient,
                    filters_note=filter_note,
                ),
                height=440,
                scrolling=True,
            )

            if show_matrix:
                matrix_df = build_school_subject_matrix(
                    view_df, include_other_subjects=inc_other_subs
                )
                if not matrix_df.empty:
                    st.markdown("#### 🏫 පාසල් අනුව විෂය Total Matrix")
                    st.dataframe(matrix_df, use_container_width=True)

# ---------------------------------------------------------
# 4. SCHOOLS & CENSUS
# ---------------------------------------------------------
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
            merged = pd.concat([df_schools, new_s], ignore_index=True).drop_duplicates(
                subset=["Division", "School"], keep="last"
            )
            save_schools(merged)
            st.success("✅ එකතු විය.")
            st.rerun()

    ed_s = st.data_editor(df_schools, num_rows="dynamic", use_container_width=True)
    if st.button("💾 Save Schools", type="primary"):
        save_schools(ed_s)
        st.success("✅ Save විය.")

# ---------------------------------------------------------
# 5. MASTER DROPDOWNS
# ---------------------------------------------------------
elif nav == "⚙️ Master Dropdowns":
    st.subheader("⚙️ Single Master Dropdown Lists")
    c1, c2 = st.columns(2)
    with c1:
        div_t = st.text_area("කොට්ඨාස (Divisions)", "\n".join(lists_dict["Divisions"]), height=120)
        tr_t = st.text_area("මාරුවීම් (Transfer Types)", "\n".join(lists_dict["Transfer_Types"]), height=120)
    with c2:
        sub_t = st.text_area(
            "විෂයයන් (පත්වීම් + ඉගැන්විය හැකි 3ටම ඒකයි)",
            "\n".join(lists_dict["Subjects"]),
            height=220,
        )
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

# ---------------------------------------------------------
# 6. EXCEL UPLOAD
# ---------------------------------------------------------
elif nav == "📤 Excel Upload":
    st.subheader("📤 Excel (.xlsx) Bulk Upload")
    up = st.file_uploader("Excel ගොනුව තෝරන්න", type=["xlsx"])
    if up:
        xl = pd.ExcelFile(up)
        sh_name = st.selectbox("Sheet", xl.sheet_names)
        df_xl = pd.read_excel(up, sheet_name=sh_name, dtype=str).fillna("")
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
                    merged_s = pd.concat([df_schools, pd.DataFrame(rows_s)], ignore_index=True).drop_duplicates(
                        subset=["Division", "School"], keep="last"
                    )
                    save_schools(merged_s)
            st.success("✅ Sync විය.")

        aliases = {
            "Census_No": ["සංගණන අංකය"],
            "Division": ["කොට්ඨාසය"],
            "School": ["පාසලේ නම"],
            "Teacher_Name": ["ගුරු භවතාගේ නම", "ගුරුභවතාගේ නම"],
            "Gender": ["ස්ත්‍රී/පුරුෂ භාවය"],
            "Appointment_Subject": ["පත්වීම් ලිපියට අනුව විෂය"],
            "Other_Subject_1": ["ඉගැන්විය හැකි වෙනත් විෂයයන්"],
            "Address": ["පෞද්ගලික ලිපිනය"],
            "DOB": ["උපන්දිනය"],
            "Qualification": ["සුදුසුකම"],
            "NIC": ["ජා.හැ. අංකය"],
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
            for _, r in df_xl.iterrows():
                rec = {"Timestamp": now_s}
                for f in targets:
                    mc = mapping[f]
                    rec[f] = str(r[mc]).strip() if mc != "-- Skip --" else ""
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

            save_teachers(pd.concat([df_teachers, pd.DataFrame(recs)], ignore_index=True))
            st.success(f"✅ {len(recs)} rows uploaded to `{TEACHERS_WS_NAME}`.")
