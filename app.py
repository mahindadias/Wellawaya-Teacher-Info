import re
from datetime import date, datetime
import gspread
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from oauth2client.service_account import ServiceAccountCredentials

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="ගුරු තොරතුරු පද්ධතිය - වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය",
    page_icon="🏫",
    layout="wide",
)

SHEET_NAME = "Wellawaya_Teacher_Info"

DEFAULT_DIVISIONS = ["වැල්ලවාය", "බුත්තල", "තණමල්විල", "සියඹලාණ්ඩුව"]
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
    "ශ්‍රී ලංකා ගුරු සේවා ඩිප්ලෝමා / අධ්‍යාපනපති (M.Ed.)",
    "වෙනත්",
]

COLUMNS = [
    "Timestamp",
    "Census_No",
    "Division",
    "School",
    "Teacher_Name",
    "Gender",
    "Appointment_Subject",
    "Teaching_Subject",
    "Other_Subjects",
    "Address",
    "DOB",
    "Qualification",
    "NIC",
    "First_Appointment_Date",
    "Present_School_Date",
    "Phone",
    "Service_Duration",
    "Birth_Year",
    "Retirement_Date",
]


# --- KEYBOARD NAVIGATION (ENTER & ARROW KEYS) ---
def enable_keyboard_navigation():
    js_code = """
    <script>
    const doc = window.parent.document;
    if (!window.parent.__wellawayaNavBound) {
        window.parent.__wellawayaNavBound = true;
        doc.addEventListener('keydown', function(e) {
            const active = doc.activeElement;
            if (!active) return;

            const tag = active.tagName.toLowerCase();
            if (tag === 'textarea' && e.key === 'Enter' && !e.ctrlKey) return;

            if (e.key === 'Enter' || e.key === 'ArrowDown' || e.key === 'ArrowUp') {
                if (active.getAttribute('aria-expanded') === 'true' && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
                    return;
                }
                if (tag === 'button' && e.key === 'Enter') return;

                const inputs = Array.from(doc.querySelectorAll(
                    'input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled]), button[kind="secondaryFormSubmit"], button[kind="primaryFormSubmit"]'
                )).filter(el => el.offsetParent !== null);

                const idx = inputs.indexOf(active);
                if (idx === -1) return;

                e.preventDefault();
                if (e.key === 'ArrowUp') {
                    if (idx > 0) inputs[idx - 1].focus();
                } else {
                    if (idx < inputs.length - 1) inputs[idx + 1].focus();
                }
            }
        });
    }
    </script>
    """
    components.html(js_code, height=0, width=0)


# --- HELPERS: NIC, DOB, SERVICE DURATION, RETIREMENT ---
def parse_nic_dob(nic_raw: str):
    """Old (9-digit + V/X) සහ New (12-digit) NIC වලින් උපන්දිනය හඳුනාගනී."""
    nic = re.sub(r"\s+", "", (nic_raw or "").upper())
    year = None
    day_of_year = None

    if re.fullmatch(r"\d{9}[VX]", nic):
        year = 1900 + int(nic[0:2])
        day_of_year = int(nic[2:5])
    elif re.fullmatch(r"\d{12}", nic):
        year = int(nic[0:4])
        day_of_year = int(nic[4:7])
    else:
        return None

    if day_of_year > 500:
        day_of_year -= 500

    # Leap-year-safe day mapping (Sri Lanka NIC standard uses 366-day table)
    month_days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    month = 1
    rem = day_of_year
    for m_idx, md in enumerate(month_days, start=1):
        if rem <= md:
            month = m_idx
            break
        rem -= md

    day = max(1, min(rem, month_days[month - 1]))
    try:
        return date(year, month, day)
    except ValueError:
        return None


def calc_retirement_60(dob_val: date, nic_raw: str = ""):
    parsed_nic_dob = parse_nic_dob(nic_raw)
    base_dob = parsed_nic_dob or dob_val
    if not base_dob:
        return None, None
    try:
        ret_date = date(base_dob.year + 60, base_dob.month, base_dob.day)
    except ValueError:
        ret_date = date(base_dob.year + 60, 2, 28)
    return base_dob.year, ret_date


def calc_duration_ym(start_d: date, cutoff_d: date) -> str:
    if cutoff_d < start_d:
        return "0 අවුරුදු 0 මාස 0 දින"
    years = cutoff_d.year - start_d.year
    months = cutoff_d.month - start_d.month
    days = cutoff_d.day - start_d.day

    if days < 0:
        months -= 1
        prev_month = 12 if cutoff_d.month == 1 else cutoff_d.month - 1
        prev_year = cutoff_d.year - 1 if cutoff_d.month == 1 else cutoff_d.year
        days += (date(prev_year + (1 if prev_month == 12 else 0), 1 if prev_month == 12 else prev_month + 1, 1) - date(prev_year, prev_month, 1)).days

    if months < 0:
        years -= 1
        months += 12

    return f"{years} අවුරුදු {months} මාස {days} දින"


# --- GOOGLE SHEETS CONNECTION ---
@st.cache_resource
def init_connection():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    if "gcp_service_account" in st.secrets:
        creds_dict = dict(st.secrets["gcp_service_account"])
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
    else:
        creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
    return gspread.authorize(creds)


def get_or_create_ws(spreadsheet, title, headers):
    try:
        ws = spreadsheet.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=title, rows=500, cols=max(20, len(headers)))
        ws.append_row(headers)
    values = ws.get_all_values()
    if not values:
        ws.append_row(headers)
    return ws


def load_sheet_bundle():
    client = init_connection()
    ss = client.open(SHEET_NAME)
    teachers_ws = get_or_create_ws(ss, "Teachers", COLUMNS)
    schools_ws = get_or_create_ws(ss, "Schools", ["Division", "School", "Census_No"])
    lists_ws = get_or_create_ws(
        ss,
        "Lists",
        ["Appointment_Subjects", "Teaching_Subjects", "Other_Subjects", "Qualifications"],
    )

    t_records = teachers_ws.get_all_records()
    teachers_df = pd.DataFrame(t_records) if t_records else pd.DataFrame(columns=COLUMNS)
    for c in COLUMNS:
        if c not in teachers_df.columns:
            teachers_df[c] = ""

    s_records = schools_ws.get_all_records()
    schools_df = (
        pd.DataFrame(s_records)
        if s_records
        else pd.DataFrame(columns=["Division", "School", "Census_No"])
    )

    l_records = lists_ws.get_all_records()
    lists_df = (
        pd.DataFrame(l_records)
        if l_records
        else pd.DataFrame(
            columns=["Appointment_Subjects", "Teaching_Subjects", "Other_Subjects", "Qualifications"]
        )
    )
    return teachers_ws, schools_ws, lists_ws, teachers_df, schools_df, lists_df


def extract_list(df, col_name, fallback):
    vals = []
    if df is not None and not df.empty and col_name in df.columns:
        vals = [str(v).strip() for v in df[col_name].tolist() if str(v).strip()]
    merged = list(dict.fromkeys(vals + fallback))
    return sorted(merged)


def save_new_list_item(lists_ws, col_name, new_val):
    new_val = (new_val or "").strip()
    if not new_val:
        return
    headers = lists_ws.row_values(1)
    if col_name not in headers:
        return
    col_idx = headers.index(col_name) + 1
    existing = [v.strip() for v in lists_ws.col_values(col_idx)[1:] if v.strip()]
    if new_val in existing:
        return
    next_row = len(existing) + 2
    lists_ws.update_cell(next_row, col_idx, new_val)


# --- HEADER & KEYBOARD NAV ---
st.markdown(
    """
    <style>
    .main-header {
        background: linear-gradient(90deg, #1E3A8A, #0F766E);
        color: white;
        padding: 16px;
        border-radius: 10px;
        text-align: center;
        margin-bottom: 18px;
    }
    </style>
    <div class="main-header">
        <h2>කලාප අධ්‍යාපන කාර්යාලය - වැල්ලවාය</h2>
        <h4>ගුරු තොරතුරු රැස්කිරීමේ පද්ධතිය (Teacher Information System)</h4>
    </div>
    """,
    unsafe_allow_html=True,
)
enable_keyboard_navigation()

try:
    teachers_ws, schools_ws, lists_ws, teachers_df, schools_df, lists_df = load_sheet_bundle()
except Exception as e:
    st.error(f"Google Sheet සම්බන්ධ වීමේ දෝෂයක්: {e}")
    st.stop()

is_shared_form = st.query_params.get("mode") == "form"

if is_shared_form:
    menu = "📝 ගුරු තොරතුරු පෝරමය"
    st.info("💡 **Enter / ↓** මඟින් ඊළඟ කොටුවටත්, **↑** මඟින් කලින් කොටුවටත් යා හැක.")
else:
    with st.sidebar:
        st.header("ප්‍රධාන මෙනුව")
        menu = st.radio(
            "තෝරන්න:",
            [
                "📝 ගුරු තොරතුරු පෝරමය",
                "📊 වාර්තා, Edit & Delete",
                "🏫 ලැයිස්තු Edit / Add (Schools & Dropdowns)",
                "🔗 Share Link (WhatsApp)",
            ],
        )

app_subj_list = extract_list(lists_df, "Appointment_Subjects", DEFAULT_SUBJECTS)
teach_subj_list = extract_list(lists_df, "Teaching_Subjects", DEFAULT_SUBJECTS)
other_subj_list = extract_list(lists_df, "Other_Subjects", DEFAULT_SUBJECTS)
qual_list = extract_list(lists_df, "Qualifications", DEFAULT_QUALIFICATIONS)

# ==========================================
# 1. DATA ENTRY FORM (ALL 19 FIELDS)
# ==========================================
if menu == "📝 ගුරු තොරතුරු පෝරමය":
    st.subheader("ගුරු තොරතුරු ඇතුළත් කිරීම")

    # Division & School dynamic lookup (outside form for instant filtering)
    sheet_divs = (
        sorted([str(x).strip() for x in schools_df["Division"].dropna().unique() if str(x).strip()])
        if not schools_df.empty and "Division" in schools_df.columns
        else []
    )
    divisions = sorted(list(dict.fromkeys(sheet_divs + DEFAULT_DIVISIONS)))

    c_top1, c_top2, c_top3 = st.columns([1.2, 1.8, 1])
    with c_top1:
        division = st.selectbox("කොට්ඨාසය *", divisions)
    with c_top2:
        if not schools_df.empty and "Division" in schools_df.columns:
            sch_rows = schools_df[schools_df["Division"].astype(str).str.strip() == division]
            school_opts = sorted([str(x).strip() for x in sch_rows["School"].dropna().unique() if str(x).strip()])
        else:
            school_opts = []
        if not school_opts:
            school_opts = ["පාසලක් ඇතුළත් කර නැත"]
        school = st.selectbox("පාසලේ නම *", school_opts)
    with c_top3:
        auto_census = ""
        if not schools_df.empty and "School" in schools_df.columns and "Census_No" in schools_df.columns:
            match_s = schools_df[schools_df["School"].astype(str).str.strip() == school]
            if not match_s.empty:
                auto_census = str(match_s.iloc[0]["Census_No"]).strip()
        census_no = st.text_input("පාසලේ සංගණන අංකය *", value=auto_census)

    st.markdown("##### සේවා කාලය ගණනය කිරීමේ කඩඉම් දිනය (Cut-off Date)")
    cutoff_date = st.date_input("Cut-off Date (දැනට පාසලේ සේවා කාලය ගණනය කිරීමට)", value=date.today())

    with st.form("teacher_form", clear_on_submit=True):
        col1, col2 = st.columns(2)

        with col1:
            teacher_name = st.text_input("ගුරු භවතාගේ නම *")
            gender = st.radio("ස්ත්‍රී/පුරුෂ භාවය *", ["පුරුෂ", "ස්ත්‍රී"], horizontal=True)

            app_subject = st.selectbox("පත්වීම් ලිපියට අනුව විෂය *", app_subj_list)
            app_subject_custom = st.text_input("↳ පත්වීම් විෂය (අලුත් එකක් නම් මෙහි ටයිප් කරන්න)")

            teaching_subject = st.selectbox("දැනට උගන්වන විෂය *", teach_subj_list)
            teaching_subject_custom = st.text_input("↳ දැනට උගන්වන විෂය (අලුත් එකක් නම් මෙහි ටයිප් කරන්න)")

            other_subjects = st.multiselect("ඉගැන්විය හැකි වෙනත් විෂයයන්", other_subj_list)
            other_subject_custom = st.text_input("↳ වෙනත් විෂය (කොමාවෙන් වෙන් කර ටයිප් කරන්න)")

            address = st.text_area("පෞද්ගලික ලිපිනය *", height=75)

        with col2:
            nic = st.text_input("ජා.හැ. අංකය (NIC - Duplicate විය නොහැක) *").strip().upper()
            dob = st.date_input("උපන්දිනය *", value=date(1985, 1, 1), min_value=date(1955, 1, 1), max_value=date.today())

            qualification = st.selectbox("සුදුසුකම *", qual_list)
            qualification_custom = st.text_input("↳ සුදුසුකම (අලුත් එකක් නම් මෙහි ටයිප් කරන්න)")

            first_app_date = st.date_input("මුල් පත්වීම් දිනය *", value=date(2010, 1, 1), min_value=date(1975, 1, 1))
            present_school_date = st.date_input("පාසලට පැමිණි දිනය *", value=date.today(), min_value=date(1975, 1, 1))
            phone = st.text_input("දුරකථන අංකය *")

        submitted = st.form_submit_button("💾 තොරතුරු සුරකින්න (Save)", use_container_width=True)

        if submitted:
            final_app_subj = app_subject_custom.strip() or app_subject
            final_teach_subj = teaching_subject_custom.strip() or teaching_subject
            final_qual = qualification_custom.strip() or qualification

            extra_other = [x.strip() for x in other_subject_custom.split(",") if x.strip()]
            final_other_subj = ", ".join(list(dict.fromkeys(other_subjects + extra_other)))

            errors = []
            if not census_no.strip():
                errors.append("පාසලේ සංගණන අංකය අවශ්‍යයි.")
            if not teacher_name.strip():
                errors.append("ගුරු භවතාගේ නම අවශ්‍යයි.")
            if not nic:
                errors.append("ජා.හැ. අංකය අවශ්‍යයි.")
            if not phone.strip():
                errors.append("දුරකථන අංකය අවශ්‍යයි.")

            existing_nics = (
                set(teachers_df["NIC"].astype(str).str.strip().str.upper().tolist())
                if not teachers_df.empty
                else set()
            )
            if nic in existing_nics:
                errors.append(f"මෙම ජා.හැ. අංකය ({nic}) දැනටමත් පද්ධතියේ ඇත (Duplicate විය නොහැක).")

            if errors:
                for err in errors:
                    st.error(f"❌ {err}")
            else:
                birth_year, ret_date = calc_retirement_60(dob, nic)
                service_duration = calc_duration_ym(present_school_date, cutoff_date)

                # Save any new dropdown items to Lists tab
                if app_subject_custom.strip():
                    save_new_list_item(lists_ws, "Appointment_Subjects", final_app_subj)
                if teaching_subject_custom.strip():
                    save_new_list_item(lists_ws, "Teaching_Subjects", final_teach_subj)
                if qualification_custom.strip():
                    save_new_list_item(lists_ws, "Qualifications", final_qual)
                for item in extra_other:
                    save_new_list_item(lists_ws, "Other_Subjects", item)

                row = [
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    census_no.strip(),
                    division,
                    school,
                    teacher_name.strip(),
                    gender,
                    final_app_subj,
                    final_teach_subj,
                    final_other_subj,
                    address.strip(),
                    str(dob),
                    final_qual,
                    nic,
                    str(first_app_date),
                    str(present_school_date),
                    phone.strip(),
                    service_duration,
                    str(birth_year or ""),
                    str(ret_date or ""),
                ]
                teachers_ws.append_row(row)
                st.cache_resource.clear()
                st.success(
                    f"✅ **{teacher_name}** ගේ තොරතුරු සුරැකිණි! | "
                    f"සේවා කාලය: **{service_duration}** | "
                    f"උපන් වර්ෂය: **{birth_year}** | "
                    f"විශ්‍රාම (60): **{ret_date}**"
                )

# ==========================================
# 2. REPORTS, EDIT & DELETE
# ==========================================
elif menu == "📊 වාර්තා, Edit & Delete":
    st.subheader("ගුරු තොරතුරු වාර්තා / සංශෝධනය / මැකීම")

    cutoff_view = st.date_input("සේවා කාලය නැවත ගණනය කිරීමේ Cut-off Date", value=date.today())

    if teachers_df.empty:
        st.info("තවමත් දත්ත ඇතුළත් කර නැත.")
    else:
        df_view = teachers_df.copy()

        def recompute_row(r):
            nic_val = str(r.get("NIC", "")).strip()
            dob_parsed = pd.to_datetime(r.get("DOB"), errors="coerce")
            dob_d = dob_parsed.date() if pd.notna(dob_parsed) else None
            by, rd = calc_retirement_60(dob_d, nic_val)
            r["Birth_Year"] = str(by or r.get("Birth_Year", ""))
            r["Retirement_Date"] = str(rd or r.get("Retirement_Date", ""))

            psd_parsed = pd.to_datetime(r.get("Present_School_Date"), errors="coerce")
            if pd.notna(psd_parsed):
                r["Service_Duration"] = calc_duration_ym(psd_parsed.date(), cutoff_view)
            return r

        df_view = df_view.apply(recompute_row, axis=1)

        f1, f2, f3 = st.columns(3)
        with f1:
            q_text = st.text_input("NIC හෝ නම සොයන්න:")
        with f2:
            f_div = st.selectbox("කොට්ඨාසය:", ["සියල්ල"] + sorted(df_view["Division"].dropna().unique().tolist()))
        with f3:
            f_sch = st.selectbox("පාසල:", ["සියල්ල"] + sorted(df_view["School"].dropna().unique().tolist()))

        filtered = df_view.copy()
        if q_text.strip():
            s = q_text.strip().lower()
            filtered = filtered[
                filtered["NIC"].astype(str).str.lower().str.contains(s, na=False)
                | filtered["Teacher_Name"].astype(str).str.lower().str.contains(s, na=False)
            ]
        if f_div != "සියල්ල":
            filtered = filtered[filtered["Division"] == f_div]
        if f_sch != "සියල්ල":
            filtered = filtered[filtered["School"] == f_sch]

        st.dataframe(filtered, use_container_width=True)

        csv_bytes = filtered.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "📥 Excel/CSV බාගත කරන්න",
            data=csv_bytes,
            file_name=f"Wellawaya_Teachers_{cutoff_view}.csv",
            mime="text/csv",
        )

        st.markdown("---")
        st.markdown("### ✏️ Record Edit / Delete")
        nic_options = teachers_df["NIC"].astype(str).tolist()
        if nic_options:
            selected_nic = st.selectbox("සංශෝධනය කිරීමට / මැකීමට NIC තෝරන්න:", nic_options)
            row_idx = nic_options.index(selected_nic) + 2  # +1 header, +1 1-based
            current_row = teachers_df.iloc[row_idx - 2].to_dict()

            with st.form("edit_teacher_form"):
                e1, e2, e3 = st.columns(3)
                with e1:
                    e_name = st.text_input("ගුරු භවතාගේ නම", value=str(current_row.get("Teacher_Name", "")))
                    e_school = st.text_input("පාසලේ නම", value=str(current_row.get("School", "")))
                    e_census = st.text_input("සංගණන අංකය", value=str(current_row.get("Census_No", "")))
                with e2:
                    e_gender = st.selectbox("ස්ත්‍රී/පුරුෂ භාවය", ["පුරුෂ", "ස්ත්‍රී"], index=0 if current_row.get("Gender") != "ස්ත්‍රී" else 1)
                    e_qual = st.text_input("සුදුසුකම", value=str(current_row.get("Qualification", "")))
                    e_phone = st.text_input("දුරකථන අංකය", value=str(current_row.get("Phone", "")))
                with e3:
                    e_app_s = st.text_input("පත්වීම් විෂය", value=str(current_row.get("Appointment_Subject", "")))
                    e_teach_s = st.text_input("දැනට උගන්වන විෂය", value=str(current_row.get("Teaching_Subject", "")))
                    e_other_s = st.text_input("වෙනත් විෂයයන්", value=str(current_row.get("Other_Subjects", "")))

                b_save, b_del = st.columns(2)
                with b_save:
                    do_update = st.form_submit_button("💾 Update Record", use_container_width=True)
                with b_del:
                    do_delete = st.form_submit_button("🗑️ Delete Record", use_container_width=True)

                if do_update:
                    updated = current_row.copy()
                    updated.update(
                        {
                            "Teacher_Name": e_name.strip(),
                            "School": e_school.strip(),
                            "Census_No": e_census.strip(),
                            "Gender": e_gender,
                            "Qualification": e_qual.strip(),
                            "Phone": e_phone.strip(),
                            "Appointment_Subject": e_app_s.strip(),
                            "Teaching_Subject": e_teach_s.strip(),
                            "Other_Subjects": e_other_s.strip(),
                        }
                    )
                    vals = [str(updated.get(c, "")) for c in COLUMNS]
                    teachers_ws.update(f"A{row_idx}:S{row_idx}", [vals])
                    st.cache_resource.clear()
                    st.success("✅ Record එක Update වුණා! Page එක Refresh කරන්න.")

                if do_delete:
                    teachers_ws.delete_rows(row_idx)
                    st.cache_resource.clear()
                    st.warning("🗑️ Record එක මකා දැමුණා! Page එක Refresh කරන්න.")

# ==========================================
# 3. EDIT / ADD SCHOOLS & DROPDOWN LISTS
# ==========================================
elif menu == "🏫 ලැයිස්තු Edit / Add (Schools & Dropdowns)":
    st.subheader("පාසල් ලැයිස්තුව සහ Dropdown Lists Edit / Add")

    st.markdown("#### 1. Schools (`Division`, `School`, `Census_No`)")
    edited_schools = st.data_editor(schools_df, num_rows="dynamic", use_container_width=True, key="schools_editor")
    if st.button("💾 Save Schools to Google Sheet"):
        schools_ws.clear()
        cols = ["Division", "School", "Census_No"]
        out_df = edited_schools[cols].fillna("")
        schools_ws.update([cols] + out_df.values.tolist())
        st.cache_resource.clear()
        st.success("✅ පාසල් ලැයිස්තුව Save වුණා!")

    st.markdown("#### 2. Dropdown Lists (විෂයයන් සහ සුදුසුකම්)")
    edited_lists = st.data_editor(lists_df, num_rows="dynamic", use_container_width=True, key="lists_editor")
    if st.button("💾 Save Dropdown Lists"):
        lists_ws.clear()
        cols = ["Appointment_Subjects", "Teaching_Subjects", "Other_Subjects", "Qualifications"]
        out_l = edited_lists[cols].fillna("")
        lists_ws.update([cols] + out_l.values.tolist())
        st.cache_resource.clear()
        st.success("✅ Dropdown Lists Save වුණා!")

# ==========================================
# 4. SHARE LINK
# ==========================================
elif menu == "🔗 Share Link (WhatsApp)":
    st.subheader("පෝරමය Share කිරීමේ Link එක")
    st.code("https://ඔබගේ-app-නම.streamlit.app/?mode=form", language="text")
    st.write("මෙම link එකෙන් පිවිසෙන අයට Sidebar / Edit / Reports නොපෙනී Form එක පමණක් පෙනේ.")