import html
import io
import re
import unicodedata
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
        .pension-box {
            background: #fdf4ff;
            border-left: 4px solid #9333ea;
            padding: 8px 12px;
            border-radius: 5px;
            font-weight: 600;
            color: #6b21a8;
            margin-top: 4px;
            margin-bottom: 8px;
        }
        .census-box {
            background: #ecfdf5;
            border-left: 4px solid #059669;
            padding: 8px 12px;
            border-radius: 5px;
            font-weight: 600;
            color: #065f46;
            margin-top: 4px;
            margin-bottom: 8px;
        }
        .edit-banner {
            background: #fff7ed;
            border: 1px solid #fb923c;
            border-left: 6px solid #ea580c;
            padding: 10px 14px;
            border-radius: 8px;
            font-weight: 700;
            color: #9a3412;
            margin-bottom: 12px;
        }
        .total-banner {
            background: #fefce8;
            border-left: 5px solid #ca8a04;
            padding: 10px 14px;
            border-radius: 6px;
            font-size: 16px;
            font-weight: 700;
            color: #854d0e;
            margin-top: 10px;
            margin-bottom: 12px;
        }
        section[data-testid="stSidebar"] {
            background-color: #f8fafc;
            border-right: 1px solid #e2e8f0;
        }
        @media print {
            section[data-testid="stSidebar"],
            header[data-testid="stHeader"],
            .stDeployButton,
            .main-header,
            .no-print-ui {
                display: none !important;
            }
            .main .block-container {
                padding: 0 !important;
                margin: 0 !important;
                max-width: 100% !important;
            }
        }
    </style>
    """,
    unsafe_allow_html=True,
)

SHEET_NAME = "Wellawaya_Teacher_Info"
TEACHERS_WS_NAME = "Teachers"
SUMMARY_WS_NAME = "Summary"

# Other_Details (වෙනත් විස්තර) Sheet එකේ අවසානයටම / පහළටම ගෙනැවිත් ඇත
TEACHER_COLS = [
    "Timestamp",
    "Division",
    "School",
    "Census_No",
    "Teacher_Name",
    "Gender",
    "NIC",
    "Birth_Date",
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
    "Birth_Date": "උපන් දිනය",
    "DOB": "විශ්‍රාම දිනය",
    "Phone": "දුරකථන",
    "Address": "ලිපිනය",
    "Qualification": "සුදුසුකම",
    "First_Appointment_Date": "මුල් පත්වීම් දිනය",
    "Total_Service_Duration": "කලාපයේ සේවා කාලය",
    "Present_School_Date": "පාසලට පැමිණි දිනය",
    "School_Service_Duration": "පාසලේ සේවා කාලය",
    "Appointment_Subject": "පත්වීම් විෂය",
    "Appointment_Subject_Other": "වෙනත් ගුරු විස්තරය",
    "Other_Subject_1": "වෙනත් විෂය 1",
    "Other_Subject_2": "වෙනත් විෂය 2",
    "Other_Subject_3": "වෙනත් විෂය 3",
    "Transfer_Request": "මාරුවීම්",
    "Other_Details": "වෙනත් විස්තර",
}

SUBJECT_ORDER_LIST = [
    "ප්‍රාථමික ගුරු",
    "ප්‍රාථමික ඉංග්‍රීසි ගුරු",
    "ප්‍රාථමික සෞන්දර්යය ගුරු",
    "විද්‍යාව ගුරු",
    "ගණිතය ගුරු",
    "සිංහල භාෂාව හා සාහිත්‍යය ගුරු",
    "දෙමළ භාෂාව හා සාහිත්‍යය ගුරු",
    "ඉංග්‍රීසි භාෂාව ගුරු",
    "ඉතිහාසය ගුරු",
    "බුද්ධ ධර්මය ගුරු",
    "ශෛවනෙරි ගුරු",
    "ඉස්ලාම් ගුරු",
    "කතෝලික ධර්මය ගුරු",
    "ක්‍රිස්තියානි ධර්මය ගුරු",
    "භූගෝල විද්‍යාව ගුරු",
    "පුරවැසි අධ්‍යාපනය ගුරු",
    "ව්‍යාපාර හා ගිණුම්කරණය ගුරු",
    "ව්‍යවසායකත්ව අධ්‍යානය ගුරු",
    "පාලි ගුරු",
    "සංස්කෘත ගුරු",
    "ප්‍රංශ ගුරු",
    "හින්දි ගුරු",
    "ජපන් ගුරු",
    "අරාබි ගුරු",
    "ජර්මන් ගුරු",
    "චීන ගුරු",
    "රුසියන් ගුරු",
    "කොරියන් ගුරු",
    "දෙවන බස සිංහල ගුරු",
    "දෙවන බස දෙමළ ගුරු",
    "සංගීතය(පෙරදිග) ගුරු",
    "සංගීතය (අපරදිග) ගුරු",
    "සංගීතය (කර්ණාටක) ගුරු",
    "චිත්‍ර ගුරු",
    "නැටුම් (දේශීය) ගුරු",
    "නැටුම්(භාරතීය) ගුරු",
    "නාට්‍ය හා රංග කලාව (සි/දෙ/ඉ)ගුරු",
    "සාහිත්‍ය රසාස්වාදය (සි/දෙ/ඉ) ගුරු",
    "සාහිත්‍ය රසාස්වාදය (අරාබි) ගුරු",
    "තොරතුරු හා සන්නිවේදන තාක්ෂණය ගුරු",
    "කෘෂි හා ආහාර තාක්ෂණය ගුරු",
    "ජලජ ජීව සම්පත් තාක්ෂණය ගුරු",
    "ශිල්ප කලා ගුරු",
    "ගෘහ ආර්ථික විද්‍යාව ගුරු",
    "ප්‍රායෝගික හා තාක්ෂණික කුසලතා ගුරු",
    "නිර්මාණකරණය හා ඉදිකිරීම් තාක්ෂණවේදය",
    "නිර්මාණකරණය හා යාන්ත්‍රික",
    "නිර්මාණකරණය ,විදුලිය හා ඉලෙක්ට්‍රොනික",
    "සෞඛ්‍ය හා ශාරීරික අධ්‍යාපනය ගුරු",
    "සන්නිවේදනය හා මාධ්‍ය අධ්‍යයනය ගුරු",
    "විද්‍යුත් ලේඛනකරණය හා ලඝුලේඛනය ගුරු",
    "රසායන විද්‍යාව ගුරු",
    "භෞතික විද්‍යාව ගුරු",
    "ජීව විද්‍යාව ගුරු",
    "කෘෂි විද්‍යාව ගුරු",
    "සංයුක්ත ගණිතය ගුරු",
    "උසස් ගණිතය ගුරු",
    "උ/පෙළ ගණිතය ගුරු",
    "ඉංජිනේරු තාක්ෂණවේදය ගුරු",
    "ජෛව පද්ධති තාක්ෂණවේදය ගුරු",
    "තාක්ෂණවේදය සඳහා විද්‍යාව ගුරු",
    "උ/පෙළ තොරතුරු සන්නිවේදන තාක්ෂණය",
    "ගිණුම්කරණය ගුරු",
    "ව්‍යාපාර අධ්‍යනය ගුරු",
    "ව්‍යාපාර සංඛ්‍යානය ගුරු",
    "තර්ක ශාස්ත්‍රය හා විද්‍යාත්මක ක්‍රමය ගුරු",
    "ආර්ථික විද්‍යාව ගුරු",
    "උ/පෙළ භූගෝල විද්‍යාව ගුරු",
    "දේශපාලන විද්‍යාව ගුරු",
    "උ/පෙළ ගෘහ ආර්ථික විද්‍යාව ගුරු",
    "ඉතිහාසය (ඉන්දීය/යුරෝපා/නූතන ලෝක) ගුරු",
    "සිවිල් තාක්ෂණ වේදය ගුරු",
    "යාන්ත්‍රික තාක්ෂණ වේදය ගුරු",
    "විදුලිය,ඉලෙක්ට්‍රොනික සහ තොරතුරු",
    "ආහාර හා තාක්ෂණ වේදය ගුරු",
    "කෘෂි තාක්ෂණ වේදය ගුරු",
    "ජෛව සම්පත් තාක්ෂණ වේදය ගුරු",
    "උ/පෙළ සන්නිවේදනය හා මාධ්‍ය අධ්‍යනය ගුරු",
    "බෞද්ධ ශිෂ්ටාචාරය ගුරු",
    "ක්‍රිස්තියානි ශිෂ්ටාචාරය ගුරු",
    "හින්දු ශිෂ්ටාචාරය ගුරු",
    "ඉස්ලාම් ශිෂ්ටාචාරය ගුරු",
    "ග්‍රීක් හා රෝම ශිෂ්ටාචාරය ගුරු",
    "උ/පෙළ බුද්ධ ධර්මය ශිෂ්ටාචාරය ගුරු",
    "උ/පෙළ හින්දු ධර්මය",
    "උ/පෙළ ක්‍රිස්තියානි ධර්මය ශිෂ්ටාචාරය",
    "උ/පෙළ ඉස්ලාම් ශිෂ්ටාචාරය ගුරු",
    "උ/පෙළ චිත්‍ර ගුරු",
    "උ/පෙළ නර්තනය (දේශීය) ගුරු",
    "උ/පෙළ නර්තනය (භරත) ගුරු",
    "උ/පෙළ පෙරදිග සංගීතය ගුරු",
    "උ/පෙළ කර්ණාටක සංගීතය ගුරු",
    "උ/පෙළ බටහිර සංගීතය ගුරු",
    "උ/පෙළ නාට්‍ය හා රංග කලාව ගුරු",
    "උ/පෙළ සිංහල ගුරු",
    "උ/පෙළ දෙමළ ගුරු",
    "උ/පෙළ ඉංග්‍රීසි ගුරු",
    "උ/පෙළ පාලි ගුරු",
    "උ/පෙළ සංස්කෘත ගුරු",
    "උ/පෙළ අරාබි ගුරු",
    "උ/පෙළ ප්‍රංශ ගුරු",
    "උ/පෙළ චීන ගුරු",
    "උ/පෙළ ජපන් ගුරු",
    "උ/පෙළ ජර්මන් ගුරු",
    "උ/පෙළ රුසියන් ගුරු",
    "උ/පෙළ මැලේ ගුරු",
    "උ/පෙළ හින්දි ගුරු",
    "උ/පෙළ කොරියන් ගුරු",
    "ළමා මනෝවිද්‍යාව ආරක්ෂණය ගුරු",
    "සෞඛ්‍ය හා සමාජ ආරක්ෂණය ගුරු",
    "ශාරීරික අධ්‍යාපනය හා ක්‍රීඩා ගුරු",
    "ප්‍රාසාංගික කලාව",
    "කාර්ය සිද්ධි කළමණාකරණය ගුරු",
    "උ/පෙළ ශිල්ප කලා ගුරු",
    "අභ්‍යන්තර නිර්මාණකරණය ගුරු",
    "විලාසිතා නිර්මාණකරණය ගුරු",
    "ග්‍රැෆික් නිර්මාණකරණය ගුරු",
    "අලෙවිකරණය ගුරු",
    "ප්‍රදර්ශන නිර්මාණකරණය ගුරු",
    "ව්‍යවහාරික උද්‍යාන විද්‍යා තාක්ෂණ අධ්‍යනය",
    "පශු සම්පත්නිෂ්පාදන තාක්ෂණ අධ්‍යානය ගුරු",
    "ආහාර නිෂ්පාදන තාක්ෂණ අධ්‍යානය ගුරු",
    "ජලජ සම්පත් තාක්ෂණ අධ්‍යානය ගුරු",
    "වැවිලි බෝග නිෂ්පාදන තාක්ෂණ අධ්‍යානය ගුරු",
    "ඉදිකිරීම් තාක්ෂණ අධ්‍යානය ගුරු",
    "මෝටර් යාන්ත්‍රික තාක්ෂණ අධ්‍යනය ගුරු",
    "විදුලිය හා ඉලෙක්ට්‍රොනික තාක්ෂණ",
    "පේෂකර්මා හා ඇගලුම් තාක්ෂණ අධ්‍යයනය",
    "ලෝහ සැකසුම් තාක්ෂණ අධ්‍යායනය ගුරු",
    "ඇලුමිනියම් පිරිසැකසුම් තාක්ෂණ අධ්‍යායනය",
    "පරිගණක දෘඩාංග සහ ජාලකරණය ගුරු",
    "නිෂ්පාදනය ගුරු",
    "සංචරණය හා ආගන්තුක සත්කාර ගුරු",
    "සැපයුම් කළමනාකරණය ගුරු",
    "සාමාන්‍ය තොරතුරු තාක්ෂණය (GIT) ගුරු",
    "සාමාන්‍ය ඉංග්‍රීසි ගුරු",
    "ද්විතීයික (6 - 11) අධීක්ෂක ගුරුවරු",
    "උ/පෙළ අධීක්ෂක ගුරුවරුන්",
    "පරිගණක විද්‍යාගාරය සඳහා ගුරුවරුන් (IT)",
    "විද්‍යා ක්ෂේත්‍ර මධ්‍යස්ථානයක් සඳහා ගුරුවරුන්",
    "ශිෂ්‍ය උපදේශන කාර්යයේ නියුතු ගුරුවරුන්",
    "පුස්තකාල කටයුතු භාර ගුරුවරුන්",
    "විශේෂ අධ්‍යාපන ගුරුවරුන්",
    "වැඩබලන විදුහල්පති",
    "වෙනත් ගුරුවරුන්",
    "වෙනත්",
    "සහකාර විදුහල්පති",
    "*නියෝජ්‍ය විදුහල්පති",
    "*විදුහල්පති",
]

PRINCIPAL_ORDER_INDEX = SUBJECT_ORDER_LIST.index("*විදුහල්පති")
UNLISTED_AFTER_PRINCIPAL_RANK = PRINCIPAL_ORDER_INDEX + 1
EMPTY_SUBJECT_RANK = PRINCIPAL_ORDER_INDEX + 2

_EXACT_OR_ALIAS_MAP = {
    "ප්‍රාථමික": "ප්‍රාථමික ගුරු",
    "විද්‍යාව": "විද්‍යාව ගුරු",
    "ගණිතය": "ගණිතය ගුරු",
    "සිංහල": "සිංහල භාෂාව හා සාහිත්‍යය ගුරු",
    "ඉංග්‍රීසි": "ඉංග්‍රීසි භාෂාව ගුරු",
    "ඉතිහාසය": "ඉතිහාසය ගුරු",
    "බුද්ධ ධර්මය": "බුද්ධ ධර්මය ගුරු",
    "වැ.බ විදුහල්පති": "වැඩබලන විදුහල්පති",
    "නි.විදුහල්පති": "*නියෝජ්‍ය විදුහල්පති",
    "විදුහල්පති": "*විදුහල්පති",
}

DEFAULT_LISTS = {
    "Divisions": ["නැත", "වැල්ලවාය", "බුත්තල"],
    "Subjects": ["නැත"] + list(SUBJECT_ORDER_LIST),
    "Qualifications": [
        "නැත",
        "ජාතික අධ්‍යාපන විද්‍යාපීඨ ඩිප්ලෝමා (NCOE)",
        "විද්‍යාපීඨ / ගුරු අභ්‍යාස විද්‍යාල සහතිකය",
        "උපාධිය (B.A. / B.Sc. / B.Com.)",
        "පශ්චාත් උපාධි අධ්‍යාපන ඩිප්ලෝමා (PGDE)",
        "ශ්‍රී ලංකා ගුරු සේවා ඩිප්ලෝමා / අධ්‍යාපනපති (M.Ed.)",
        "වෙනත්",
    ],
    "Transfer_Types": [
        "නැත",
        "ඉල්ලුම් කර නැත",
        "අන්තර් කලාප",
        "අන්තර් පළාත්",
        "ජාතික පාසල්",
    ],
}

GENDER_OPTIONS = ["නැත", "ස්ත්‍රී", "පුරුෂ"]
OTHER_SUBJECT_TRIGGERS = {"වෙනත්", "වෙනත් ගුරුවරුන්", "වෙනත් ගුරු"}


def is_other_subject_selected(subj: str) -> bool:
    s = re.sub(r"\s+", " ", str(subj or "").strip())
    return s in OTHER_SUBJECT_TRIGGERS or ("වෙනත්" in s and ("ගුරු" in s or s == "වෙනත්"))


def normalize_subject_text(val: str) -> str:
    txt = re.sub(r"\s+", " ", str(val or "").strip())
    return re.sub(r"\s*,\s*", ",", txt).lower()


def canonical_subject_label(sub_name: str) -> str:
    raw = re.sub(r"\s+", " ", str(sub_name or "").strip())
    if not raw or raw in ("සඳහන් කර නැත", "නැත"):
        return "නැත"
    return _EXACT_OR_ALIAS_MAP.get(raw, raw)


def subject_rank(sub_name: str) -> tuple[int, str]:
    raw = re.sub(r"\s+", " ", str(sub_name or "").strip())
    if not raw or raw in ("සඳහන් කර නැත", "නැත"):
        return (EMPTY_SUBJECT_RANK, raw)
    canon = canonical_subject_label(raw)
    if canon in SUBJECT_ORDER_LIST:
        return (SUBJECT_ORDER_LIST.index(canon), raw)
    if raw in SUBJECT_ORDER_LIST:
        return (SUBJECT_ORDER_LIST.index(raw), raw)
    return (UNLISTED_AFTER_PRINCIPAL_RANK, raw)


def sort_subjects_by_custom_order(subjects: list[str]) -> list[str]:
    return sorted(subjects, key=subject_rank)


def ensure_none_first_subjects(subjects: list[str]) -> list[str]:
    cleaned = []
    for s in subjects:
        t = str(s).strip()
        if t and t != "නැත" and t not in cleaned:
            cleaned.append(t)
    return ["නැත"] + sort_subjects_by_custom_order(cleaned)


def _clean_unicode_spaces(val: str) -> str:
    txt = unicodedata.normalize("NFC", str(val or ""))
    txt = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", txt)
    txt = txt.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", txt).strip()


def normalize_school_label(val: str) -> str:
    txt = _clean_unicode_spaces(val)
    if not txt or txt.lower() in ("nan", "none", "null", "-", "නැත"):
        return "නැත"
    return txt


def normalize_census_no(val: str) -> str:
    txt = _clean_unicode_spaces(val)
    if not txt or txt.lower() in ("nan", "none", "null", "-", "නැත"):
        return ""
    if re.fullmatch(r"\d+\.0+", txt):
        txt = txt.split(".", 1)[0]
    return re.sub(r"[\s\-]+", "", txt).upper()


def school_name_fallback_key(val: str) -> str:
    s = normalize_school_label(val)
    if s == "නැත":
        return ""
    return "NAME:" + re.sub(r"[\s\W_]+", "", s, flags=re.UNICODE).lower()


def build_census_lookup(df_schools: pd.DataFrame | None, df_teachers: pd.DataFrame | None) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for df in (df_schools, df_teachers):
        if df is not None and not df.empty:
            for _, r in df.iterrows():
                k = school_name_fallback_key(r.get("School", ""))
                c = normalize_census_no(r.get("Census_No", ""))
                if k and c and k not in lookup:
                    lookup[k] = c
    return lookup


def resolve_census_no_for_school(
    school_val: str,
    census_val: str = "",
    df_schools: pd.DataFrame | None = None,
    df_teachers: pd.DataFrame | None = None,
) -> str:
    k = school_name_fallback_key(school_val)
    if k:
        lookup = build_census_lookup(
            df_schools if df_schools is not None else st.session_state.get("df_schools"),
            df_teachers if df_teachers is not None else st.session_state.get("df_teachers"),
        )
        if k in lookup:
            return lookup[k]
    c = normalize_census_no(census_val)
    return c if c else "නැත"


def count_schools_from_teachers_census(df_in: pd.DataFrame) -> int:
    if df_in is None or df_in.empty or "Census_No" not in df_in.columns:
        return 0
    return len({normalize_census_no(v) for v in df_in["Census_No"].tolist() if normalize_census_no(v)})


def build_school_summary_from_teachers(df_in: pd.DataFrame) -> pd.DataFrame:
    cols = ["Census_No", "Division", "School", "Teachers_Count"]
    if df_in is None or df_in.empty:
        return pd.DataFrame(columns=cols)
    work = df_in.copy().reindex(columns=TEACHER_COLS, fill_value="").fillna("").astype(str)
    work["_cen_norm"] = work["Census_No"].apply(normalize_census_no)
    work = work[work["_cen_norm"] != ""]
    if work.empty:
        return pd.DataFrame(columns=cols)
    rows = []
    for cen_no, grp in work.groupby("_cen_norm", sort=True):
        divs = sorted({d.strip() for d in grp["Division"].tolist() if d.strip() and d.strip() != "නැත"})
        schools = [normalize_school_label(s) for s in grp["School"].tolist() if normalize_school_label(s) != "නැත"]
        rows.append({
            "Census_No": cen_no,
            "Division": ", ".join(divs) if divs else "නැත",
            "School": schools[0] if schools else "නැත",
            "Teachers_Count": int(len(grp)),
        })
    return pd.DataFrame(rows, columns=cols)


def deduplicate_school_options(schools: list[str]) -> list[str]:
    seen = set()
    cleaned = []
    for raw in schools:
        lbl = normalize_school_label(raw)
        key = school_name_fallback_key(lbl)
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned.append(lbl)
    return ["නැත"] + sorted(cleaned)


def normalize_nic(nic_val: str) -> str:
    return re.sub(r"[\s\-'\"]+", "", str(nic_val or "")).rstrip(",").upper()


def parse_date_safe(val) -> date | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    txt = str(val).strip()
    if not txt or txt.lower() in ("nan", "none", "null", "-", "nat", "නැත"):
        return None
    txt = txt.split(" ")[0].strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(txt, fmt).date()
        except ValueError:
            pass
    try:
        ts = pd.to_datetime(txt, errors="coerce")
        return None if pd.isna(ts) else ts.date()
    except Exception:
        return None


def calc_pension_date_from_birth_date(birth_val) -> str:
    bday = parse_date_safe(birth_val)
    if not bday:
        return ""
    return (bday + relativedelta(years=60)).strftime("%Y-%m-%d")


def calc_duration(d):
    dt = d if isinstance(d, date) else parse_date_safe(d)
    if not dt:
        return ""
    today = date.today()
    if dt > today:
        return "වලංගු නොවන දිනයකි"
    diff = relativedelta(today, dt)
    return f"වසර {diff.years}, මාස {diff.months}, දින {diff.days}"


def enrich_teachers_df(df_t: pd.DataFrame, df_schools: pd.DataFrame | None = None) -> tuple[pd.DataFrame, bool]:
    if df_t is None or df_t.empty:
        return pd.DataFrame(columns=TEACHER_COLS), False
    work = df_t.copy().reindex(columns=TEACHER_COLS, fill_value="").fillna("").astype(str)
    lookup = build_census_lookup(df_schools, work)
    changed = False
    for idx, r in work.iterrows():
        sch_raw = str(r.get("School", ""))
        sch_norm = normalize_school_label(sch_raw)
        if sch_norm != sch_raw:
            work.at[idx, "School"] = sch_norm
            changed = True

        cen_raw = str(r.get("Census_No", "")).strip()
        cen_norm = lookup.get(school_name_fallback_key(sch_norm), "") or normalize_census_no(cen_raw)
        cen_final = cen_norm or "නැත"
        if cen_final != cen_raw:
            work.at[idx, "Census_No"] = cen_final
            changed = True

        b_raw = str(r.get("Birth_Date", "")).strip()
        b_parsed = parse_date_safe(b_raw)
        b_norm = b_parsed.strftime("%Y-%m-%d") if b_parsed else b_raw
        if b_norm != b_raw:
            work.at[idx, "Birth_Date"] = b_norm
            changed = True

        pension_s = calc_pension_date_from_birth_date(b_parsed) if b_parsed else ""
        if pension_s and str(r.get("DOB", "")).strip() != pension_s:
            work.at[idx, "DOB"] = pension_s
            changed = True

        fd_d = parse_date_safe(r.get("First_Appointment_Date", ""))
        if fd_d:
            dur = calc_duration(fd_d)
            if str(r.get("Total_Service_Duration", "")).strip() != dur:
                work.at[idx, "Total_Service_Duration"] = dur
                changed = True

        sd_d = parse_date_safe(r.get("Present_School_Date", ""))
        if sd_d:
            dur = calc_duration(sd_d)
            if str(r.get("School_Service_Duration", "")).strip() != dur:
                work.at[idx, "School_Service_Duration"] = dur
                changed = True
    return work, changed


def deduplicate_teachers_df(df_t: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    if df_t is None or df_t.empty:
        return pd.DataFrame(columns=TEACHER_COLS), 0
    work, _ = enrich_teachers_df(df_t)
    work["_nic_norm"] = work["NIC"].apply(normalize_nic)
    non_empty = work[work["_nic_norm"] != ""]
    empty = work[work["_nic_norm"] == ""]
    before_cnt = len(non_empty)
    dedup_non_empty = non_empty.drop_duplicates(subset=["_nic_norm"], keep="last")
    removed_cnt = before_cnt - len(dedup_non_empty)
    combined = pd.concat([dedup_non_empty, empty], ignore_index=True).drop(columns=["_nic_norm"])
    return combined, removed_cnt


def _normalize_service_account_info(raw_info: dict) -> dict:
    info = dict(raw_info)
    pk = info.get("private_key", "")
    if isinstance(pk, str):
        pk = pk.replace("\r\n", "\n").replace("\\r\\n", "\n").replace("\\n", "\n").strip()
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


def ensure_ws(sh, title: str, headers: list[str], rows: int = 1500):
    try:
        ws = sh.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=title, rows=rows, cols=max(26, len(headers) + 2))
        ws.update("A1", [headers], value_input_option="USER_ENTERED")
        return ws
    hdrs = [str(h).strip() for h in ws.row_values(1)]
    if not hdrs:
        ws.update("A1", [headers], value_input_option="USER_ENTERED")
    return ws


def _col_letter(col_idx_1based: int) -> str:
    letters = ""
    n = col_idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def sync_pension_column_to_sheet(ws_t, df_clean: pd.DataFrame):
    headers_raw = ws_t.row_values(1)
    headers_norm = [str(h).strip().upper() for h in headers_raw]
    if "DOB" not in headers_norm or df_clean.empty:
        return
    dob_col_idx = headers_norm.index("DOB") + 1
    col_let = _col_letter(dob_col_idx)
    vals = [[str(x).strip()] for x in df_clean["DOB"].tolist()]
    ws_t.update(f"{col_let}2:{col_let}{len(vals) + 1}", vals, value_input_option="USER_ENTERED")


def sync_summary_sheet(df_teachers: pd.DataFrame, sh=None) -> pd.DataFrame:
    clean_df, _ = deduplicate_teachers_df(df_teachers)
    summary_df = build_school_summary_from_teachers(clean_df)
    total_teachers = int(len(clean_df))
    school_total = count_schools_from_teachers_census(clean_df)

    target_sh = sh or get_sheet()
    ws_sum = ensure_ws(target_sh, SUMMARY_WS_NAME, ["Metric", "Value", "Updated_At"], rows=max(200, len(summary_df) + 20))
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    kpi_rows = [
        ["School_Total_From_Teachers_Census_No", school_total, now_str],
        ["Teachers_Total", total_teachers, now_str],
        ["", "", ""],
        ["Census_No", "Division", "School", "Teachers_Count"],
    ]
    detail_rows = [
        [str(r["Census_No"]), str(r["Division"]), str(r["School"]), int(r["Teachers_Count"])]
        for _, r in summary_df.iterrows()
    ]
    total_row = ["TOTAL TEACHERS", "", "", int(summary_df["Teachers_Count"].sum()) if not summary_df.empty else 0]
    ws_sum.clear()
    ws_sum.update("A1", kpi_rows + detail_rows + [total_row], value_input_option="USER_ENTERED")
    return summary_df


def write_teachers_sheet_ordered(df_teachers: pd.DataFrame, sh=None):
    target_sh = sh or get_sheet()
    ws_t = ensure_ws(target_sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1500)
    enriched, _ = enrich_teachers_df(df_teachers, st.session_state.get("df_schools"))
    rows_out = [[str(r.get(c, "")).strip() for c in TEACHER_COLS] for _, r in enriched.iterrows()]
    ws_t.clear()
    ws_t.update("A1", [TEACHER_COLS] + rows_out, value_input_option="USER_ENTERED")
    st.session_state["df_teachers"] = enriched
    sync_summary_sheet(enriched, sh=target_sh)
    return enriched


def load_sheet_data(auto_sync_dob: bool = True, force_sync: bool = False):
    sh = get_sheet()
    ws_s = ensure_ws(sh, "Schools", ["Division", "School", "Census_No"], rows=300)
    s_vals = ws_s.get_all_values()
    if len(s_vals) > 1:
        s_hdrs = [str(h).strip() for h in s_vals[0]]
        non_empty_s = [(list(r) + [""] * len(s_hdrs))[: len(s_hdrs)] for r in s_vals[1:] if any(str(x).strip() for x in r)]
        df_s = (
            pd.DataFrame(non_empty_s, columns=s_hdrs)
            .reindex(columns=["Division", "School", "Census_No"], fill_value="")
            .fillna("")
            .astype(str)
            if non_empty_s
            else pd.DataFrame(columns=["Division", "School", "Census_No"])
        )
        if not df_s.empty:
            df_s["School"] = df_s["School"].apply(normalize_school_label)
            df_s["Census_No"] = df_s["Census_No"].apply(lambda x: normalize_census_no(x) or "නැත")
    else:
        df_s = pd.DataFrame(columns=["Division", "School", "Census_No"])

    ws_t = ensure_ws(sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1500)
    t_vals = ws_t.get_all_values()
    changed = False
    if len(t_vals) > 1:
        raw_hdrs = [str(h).strip() for h in t_vals[0]]
        non_empty_rows = [
            (list(r) + [""] * len(raw_hdrs))[: len(raw_hdrs)]
            for r in t_vals[1:]
            if any(str(x).strip() for x in r)
        ]
        if non_empty_rows:
            df_raw = pd.DataFrame(non_empty_rows, columns=raw_hdrs)
            df_t, changed = enrich_teachers_df(df_raw, df_s)
            headers_mismatch = raw_hdrs != TEACHER_COLS
            if auto_sync_dob and (changed or force_sync or headers_mismatch):
                if headers_mismatch:
                    write_teachers_sheet_ordered(df_t, sh=sh)
                else:
                    sync_pension_column_to_sheet(ws_t, df_t)
                    sync_summary_sheet(df_t, sh=sh)
        else:
            df_t = pd.DataFrame(columns=TEACHER_COLS)
    else:
        df_t = pd.DataFrame(columns=TEACHER_COLS)

    ws_l = ensure_ws(sh, "Lists", ["Divisions", "Subjects", "Qualifications", "Transfer_Types"], rows=250)
    l_vals = ws_l.get_all_values()
    lists_dict = {k: list(v) for k, v in DEFAULT_LISTS.items()}
    if len(l_vals) > 1 and "Divisions" in [str(x).strip() for x in l_vals[0]]:
        l_hdrs = [str(h).strip() for h in l_vals[0]]
        df_l = pd.DataFrame([(list(r) + [""] * len(l_hdrs))[: len(l_hdrs)] for r in l_vals[1:]], columns=l_hdrs)
        for k in DEFAULT_LISTS:
            if k in df_l.columns:
                vals = [str(x).strip() for x in df_l[k].tolist() if str(x).strip()]
                if vals:
                    lists_dict[k] = ["නැත"] + [v for v in dict.fromkeys(vals) if v != "නැත"]
    lists_dict["Subjects"] = ensure_none_first_subjects(SUBJECT_ORDER_LIST + lists_dict["Subjects"])
    return df_t, df_s, lists_dict, changed


def append_teacher_row(row_dict: dict):
    sh = get_sheet()
    ws_t = ensure_ws(sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1500)
    row_copy = dict(row_dict)
    row_copy["School"] = normalize_school_label(row_copy.get("School", ""))
    row_copy["Census_No"] = resolve_census_no_for_school(
        row_copy.get("School", ""),
        row_copy.get("Census_No", ""),
        st.session_state.get("df_schools"),
        st.session_state.get("df_teachers"),
    )
    enriched, _ = enrich_teachers_df(pd.DataFrame([row_copy]), st.session_state.get("df_schools"))
    row_map = {c: str(enriched.iloc[0].get(c, "")).strip() for c in TEACHER_COLS}
    sheet_hdrs = [str(h).strip() for h in ws_t.row_values(1)]
    if sheet_hdrs != TEACHER_COLS:
        cur_df = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS))
        updated_df = pd.concat([cur_df, pd.DataFrame([row_map], columns=TEACHER_COLS)], ignore_index=True)
        write_teachers_sheet_ordered(updated_df, sh=sh)
        return
    ordered = [row_map.get(c, "") for c in TEACHER_COLS]
    ws_t.append_row(ordered, value_input_option="USER_ENTERED")
    cur_df = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS))
    updated_df = pd.concat([cur_df, pd.DataFrame([row_map], columns=TEACHER_COLS)], ignore_index=True)
    st.session_state["df_teachers"] = updated_df
    sync_summary_sheet(updated_df, sh=sh)


def build_excel_download(df_out: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    safe_out = df_out.reindex(columns=[c for c in TEACHER_COLS if c != "Timestamp"], fill_value="")
    summary_out = build_school_summary_from_teachers(safe_out)
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        safe_out.rename(columns=COL_LABELS_SI).to_excel(writer, index=False, sheet_name="Teachers")
        summary_out.to_excel(writer, index=False, sheet_name="Summary")
    return buf.getvalue()


def build_search_results_a4_html(df_res: pd.DataFrame, filter_summary: str = "") -> str:
    cols = [
        "Census_No", "Division", "School", "Teacher_Name", "Gender",
        "NIC", "Birth_Date", "DOB", "Appointment_Subject", "Phone",
    ]
    safe = df_res.reindex(columns=cols, fill_value="").fillna("").astype(str)
    school_cnt = count_schools_from_teachers_census(df_res)
    teacher_cnt = len(safe)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    ths = "".join(f"<th>{html.escape(COL_LABELS_SI.get(c, c))}</th>" for c in cols)
    trs = []
    for i, (_, r) in enumerate(safe.iterrows(), start=1):
        tds = "".join(f"<td>{html.escape(str(r[c]))}</td>" for c in cols)
        trs.append(f"<tr><td>{i}</td>{tds}</tr>")
    rows_html = "\n".join(trs) if trs else f'<tr><td colspan="{len(cols) + 1}" style="text-align:center;">දත්ත නැත</td></tr>'

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    @page {{ size: A4 landscape; margin: 8mm; }}
    body {{
      font-family: "Noto Sans Sinhala", "Nirmala UI", Arial, sans-serif;
      color: #111827;
      margin: 0;
      padding: 10px;
      font-size: 10px;
    }}
    .hdr {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      border-bottom: 2px solid #1e3a8a;
      padding-bottom: 6px;
      margin-bottom: 8px;
    }}
    .hdr h2 {{ margin: 0; font-size: 15px; color: #1e3a8a; }}
    .meta {{ font-size: 10px; color: #374151; }}
    .summary-bar {{
      background: #fefce8;
      border: 1px solid #eab308;
      padding: 6px 10px;
      margin-bottom: 8px;
      font-weight: 700;
      font-size: 11px;
    }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{
      border: 1px solid #6b7280;
      padding: 4px 5px;
      text-align: left;
      word-break: break-word;
    }}
    th {{ background: #eff6ff; color: #1e3a8a; font-weight: 700; }}
    tr {{ page-break-inside: avoid; }}
  </style>
</head>
<body>
  <div class="hdr">
    <h2>වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය — Search Report (A4)</h2>
    <div class="meta">Generated: {html.escape(now_str)}</div>
  </div>
  <div class="summary-bar">
    Search Count — ගුරුවරු: {teacher_cnt} | පාසල් (Unique Census_No): {school_cnt}
    {f" | Filters: {html.escape(filter_summary)}" if filter_summary else ""}
  </div>
  <table>
    <thead><tr><th>#</th>{ths}</tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
</body>
</html>"""


def build_blank_a4_form_html(divisions: list[str], qualifications: list[str], transfers: list[str]) -> str:
    def _checks(items: list[str]) -> str:
        clean = [x for x in items if x and x != "නැත"]
        clean.append("නැත")
        return "".join(f'<span class="chk"><span class="box"></span>{html.escape(x)}</span>' for x in dict.fromkeys(clean))

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    @page {{ size: A4 portrait; margin: 10mm; }}
    body {{ font-family: "Noto Sans Sinhala", "Nirmala UI", Arial, sans-serif; color: #111827; margin: 0; padding: 12px; font-size: 12px; }}
    .hdr {{ text-align: center; border-bottom: 2px solid #1e3a8a; padding-bottom: 8px; margin-bottom: 12px; }}
    .hdr h2 {{ margin: 0; font-size: 17px; color: #1e3a8a; }}
    table {{ width: 100%; border-collapse: collapse; }}
    td {{ border: 1px solid #4b5563; padding: 7px 8px; vertical-align: top; }}
    .lbl {{ font-weight: 700; width: 28%; background: #f8fafc; }}
    .chk {{ display: inline-flex; align-items: center; margin-right: 12px; margin-bottom: 4px; }}
    .box {{ display: inline-block; width: 12px; height: 12px; border: 1.4px solid #111827; margin-right: 5px; }}
    .line {{ border-bottom: 1px dotted #6b7280; height: 18px; }}
  </style>
</head>
<body>
  <div class="hdr"><h2>වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය — ගුරු තොරතුරු පෝරමය (A4)</h2></div>
  <table>
    <tr><td class="lbl">කොට්ඨාසය *</td><td>{_checks(divisions)}</td></tr>
    <tr><td class="lbl">පාසලේ නම *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">සංගණන අංකය</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">ගුරුභවතාගේ නම *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">ස්ත්‍රී / පුරුෂ</td><td>{_checks(["ස්ත්‍රී", "පුරුෂ"])}</td></tr>
    <tr><td class="lbl">NIC *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">උපන් දිනය *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">දුරකථන</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">ලිපිනය</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">සුදුසුකම</td><td>{_checks(qualifications)}</td></tr>
    <tr><td class="lbl">මාරුවීම්</td><td>{_checks(transfers)}</td></tr>
    <tr><td class="lbl">මුල් පත්වීම් දිනය</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">පාසලට පැමිණි දිනය</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">පත්වීම් විෂය *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">වෙනත් ගුරු විස්තරය</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">වෙනත් විස්තර</td><td><div class="line"></div></td></tr>
  </table>
</body>
</html>"""


if "loaded" not in st.session_state:
    try:
        t_df, s_df, l_dict, _ = load_sheet_data(auto_sync_dob=True, force_sync=False)
        st.session_state["df_teachers"] = t_df
        st.session_state["df_schools"] = s_df
        st.session_state["lists_dict"] = l_dict
        st.session_state["loaded"] = True
    except Exception as e:
        st.error(f"Google Sheet සම්බන්ධ වීමේ දෝෂයක්: {e}")
        st.stop()

NAV_OPTIONS = [
    "📝 ඇතුළත් කිරීම",
    "🔍 සෙවීම (Search & Pension Year Range)",
    "📋 නාමලේඛනය",
    "📊 Summary Sheet",
    "🖨️ A4 Form Print",
]
if st.session_state.get("nav") not in NAV_OPTIONS:
    st.session_state["nav"] = NAV_OPTIONS[0]

st.session_state.setdefault("entry_nonce", 0)
st.session_state.setdefault("editing_row_idx", None)
st.session_state.setdefault("edit_seed", None)
st.session_state.setdefault("pending_nav", None)
st.session_state.setdefault("search_filters", {
    "nic": "",
    "name": "",
    "schools": [],
    "subjs": [],
    "genders": [],
    "divs": [],
    "use_year_range": False,
    "year_from": 2026,
    "year_to": 2035,
    "ret_from": None,
    "ret_to": None,
})

# Search tab එකෙන් Edit button එක එබුවාම Navigation එක ඇතුළත් කිරීමේ Form එකට ගෙනයාම
if st.session_state.get("pending_nav") in NAV_OPTIONS:
    st.session_state["nav"] = st.session_state["pending_nav"]
    st.session_state["pending_nav"] = None

lists_dict_sidebar = st.session_state["lists_dict"]
a4_html_sidebar = build_blank_a4_form_html(
    lists_dict_sidebar.get("Divisions", []),
    lists_dict_sidebar.get("Qualifications", []),
    lists_dict_sidebar.get("Transfer_Types", []),
)

with st.sidebar:
    st.markdown("### 🏫 කාර්යාල පද්ධතිය")
    nav = st.radio("ප්‍රධාන මෙනුව", NAV_OPTIONS, key="nav")
    st.divider()
    st.caption(f"Sheet: **{SHEET_NAME}** → **{TEACHERS_WS_NAME}** / **{SUMMARY_WS_NAME}**")
    if st.button("🔄 Sync Pension & Summary Sheet", use_container_width=True):
        t_df, s_df, l_dict, _ = load_sheet_data(auto_sync_dob=True, force_sync=True)
        st.session_state["df_teachers"] = t_df
        st.session_state["df_schools"] = s_df
        st.session_state["lists_dict"] = l_dict
        st.toast("Pension Dates & Summary sheet synced!")
    st.download_button(
        "⬇️ Download A4 Blank Form (.html)",
        data=a4_html_sidebar.encode("utf-8"),
        file_name="Wellawaya_Teacher_Blank_Form_A4.html",
        mime="text/html",
        use_container_width=True,
    )

st.markdown(
    """
    <div class="main-header">
        <h2>🏫 වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය</h2>
        <p style="margin:0;">ගුරු තොරතුරු කළමනාකරණ පද්ධතිය</p>
    </div>
    """,
    unsafe_allow_html=True,
)

display_cols = [c for c in TEACHER_COLS if c != "Timestamp"]


def clear_form_keys_and_bump_nonce():
    prefixes = (
        "div_", "sch_", "cen_", "name_", "gen_", "nic_", "bday_",
        "phone_", "addr_", "qual_", "tr_", "fdate_", "sdate_",
        "sub_", "subo_", "os1_", "os2_", "os3_", "odet_",
        "teacher_entry_form_", "conf_del_form_",
    )
    for k in list(st.session_state.keys()):
        if k.startswith(prefixes):
            del st.session_state[k]
    st.session_state["entry_nonce"] = st.session_state.get("entry_nonce", 0) + 1


def hard_reset_entry_form():
    st.session_state["editing_row_idx"] = None
    st.session_state["edit_seed"] = None
    clear_form_keys_and_bump_nonce()


def load_record_into_entry_form(orig_row_idx: int, rec: dict):
    st.session_state["editing_row_idx"] = int(orig_row_idx)
    st.session_state["edit_seed"] = {
        "Division": str(rec.get("Division", "නැත")).strip() or "නැත",
        "School": normalize_school_label(rec.get("School", "නැත")),
        "Census_No": str(rec.get("Census_No", "නැත")).strip() or "නැත",
        "Teacher_Name": str(rec.get("Teacher_Name", "")).strip(),
        "Gender": str(rec.get("Gender", "නැත")).strip() or "නැත",
        "NIC": str(rec.get("NIC", "")).strip(),
        "Birth_Date": parse_date_safe(rec.get("Birth_Date", "")),
        "Phone": "" if str(rec.get("Phone", "")).strip() == "නැත" else str(rec.get("Phone", "")).strip(),
        "Address": "" if str(rec.get("Address", "")).strip() == "නැත" else str(rec.get("Address", "")).strip(),
        "Qualification": str(rec.get("Qualification", "නැත")).strip() or "නැත",
        "Transfer_Request": str(rec.get("Transfer_Request", "නැත")).strip() or "නැත",
        "First_Appointment_Date": parse_date_safe(rec.get("First_Appointment_Date", "")),
        "Present_School_Date": parse_date_safe(rec.get("Present_School_Date", "")),
        "Appointment_Subject": str(rec.get("Appointment_Subject", "නැත")).strip() or "නැත",
        "Appointment_Subject_Other": "" if str(rec.get("Appointment_Subject_Other", "")).strip() == "නැත" else str(rec.get("Appointment_Subject_Other", "")).strip(),
        "Other_Subject_1": str(rec.get("Other_Subject_1", "නැත")).strip() or "නැත",
        "Other_Subject_2": str(rec.get("Other_Subject_2", "නැත")).strip() or "නැත",
        "Other_Subject_3": str(rec.get("Other_Subject_3", "නැත")).strip() or "නැත",
        "Other_Details": "" if str(rec.get("Other_Details", "")).strip() == "නැත" else str(rec.get("Other_Details", "")).strip(),
    }
    clear_form_keys_and_bump_nonce()
    st.session_state["pending_nav"] = "📝 ඇතුළත් කිරීම"


def _safe_index(options: list[str], val: str) -> int:
    try:
        return options.index(val)
    except ValueError:
        return 0


def render_entry_form():
    editing_idx = st.session_state.get("editing_row_idx")
    seed = st.session_state.get("edit_seed") if editing_idx is not None else None
    is_edit_mode = editing_idx is not None and isinstance(seed, dict)

    if is_edit_mode:
        st.markdown(
            f'<div class="edit-banner">✏️ EDIT MODE — Record #{int(editing_idx) + 1}: {html.escape(seed.get("Teacher_Name", ""))} (NIC: {html.escape(seed.get("NIC", ""))})</div>',
            unsafe_allow_html=True,
        )
    else:
        st.subheader("📝 ගුරු තොරතුරු ඇතුළත් කිරීමේ පෝරමය (Empty Form)")

    nonce = st.session_state.get("entry_nonce", 0)
    lists_dict = st.session_state["lists_dict"]
    df_schools = st.session_state["df_schools"]
    df_teachers = st.session_state["df_teachers"]

    sch_from_sheet = df_schools["School"].tolist() if not df_schools.empty else []
    sch_from_teachers = df_teachers["School"].tolist() if not df_teachers.empty else []
    school_opts = deduplicate_school_options(sch_from_sheet + sch_from_teachers)

    div_opts = ["නැත"] + [d for d in dict.fromkeys(lists_dict.get("Divisions", [])) if d and d != "නැත"]
    qual_opts = ["නැත"] + [q for q in dict.fromkeys(lists_dict.get("Qualifications", [])) if q and q != "නැත"]
    transfer_opts = ["නැත"] + [t for t in dict.fromkeys(lists_dict.get("Transfer_Types", [])) if t and t != "නැත"]
    subject_opts = ensure_none_first_subjects(lists_dict.get("Subjects", []))

    if is_edit_mode:
        if seed["Division"] not in div_opts:
            div_opts = [seed["Division"]] + div_opts
        if seed["School"] not in school_opts:
            school_opts = [seed["School"]] + school_opts
        if seed["Gender"] not in GENDER_OPTIONS:
            gen_opts = [seed["Gender"]] + GENDER_OPTIONS
        else:
            gen_opts = GENDER_OPTIONS
        if seed["Qualification"] not in qual_opts:
            qual_opts = [seed["Qualification"]] + qual_opts
        if seed["Transfer_Request"] not in transfer_opts:
            transfer_opts = [seed["Transfer_Request"]] + transfer_opts
        for s_key in ("Appointment_Subject", "Other_Subject_1", "Other_Subject_2", "Other_Subject_3"):
            if seed[s_key] not in subject_opts:
                subject_opts = [seed[s_key]] + subject_opts
    else:
        gen_opts = GENDER_OPTIONS

    c_div, c_sch = st.columns([1, 2])
    with c_div:
        division = st.selectbox(
            "කොට්ඨාසය *",
            options=div_opts,
            index=_safe_index(div_opts, seed["Division"]) if is_edit_mode else 0,
            key=f"div_{nonce}",
        )
    with c_sch:
        school = st.selectbox(
            "පාසලේ නම *",
            options=school_opts,
            index=_safe_index(school_opts, seed["School"]) if is_edit_mode else 0,
            key=f"sch_{nonce}",
        )

    auto_census = resolve_census_no_for_school(school, seed["Census_No"] if is_edit_mode else "", df_schools, df_teachers)
    st.markdown(
        f'<div class="census-box">🔢 සංගණන අංකය (Auto Census_No): {auto_census}</div>',
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        teacher_name = st.text_input(
            "ගුරුභවතාගේ සම්පූර්ණ නම *",
            value=seed["Teacher_Name"] if is_edit_mode else "",
            key=f"name_{nonce}",
        )
        gender = st.selectbox(
            "ස්ත්‍රී / පුරුෂ භාවය",
            options=gen_opts,
            index=_safe_index(gen_opts, seed["Gender"]) if is_edit_mode else 0,
            key=f"gen_{nonce}",
        )
        nic = st.text_input(
            "ජාතික හැඳුනුම්පත් අංකය (NIC) *",
            value=seed["NIC"] if is_edit_mode else "",
            key=f"nic_{nonce}",
        )
        birth_date_val = st.date_input(
            "උපන් දිනය (Calendar) *",
            value=seed["Birth_Date"] if is_edit_mode else None,
            min_value=date(1950, 1, 1),
            max_value=date.today(),
            key=f"bday_{nonce}",
        )
        auto_pension = calc_pension_date_from_birth_date(birth_date_val)
        st.markdown(
            f'<div class="pension-box">🗓️ විශ්‍රාම යන දිනය (60): {auto_pension or "නැත"}</div>',
            unsafe_allow_html=True,
        )

    with c2:
        phone = st.text_input(
            "දුරකථන අංකය",
            value=seed["Phone"] if is_edit_mode else "",
            key=f"phone_{nonce}",
        )
        address = st.text_input(
            "පෞද්ගලික ලිපිනය",
            value=seed["Address"] if is_edit_mode else "",
            key=f"addr_{nonce}",
        )
        qualification = st.selectbox(
            "සුදුසුකම",
            options=qual_opts,
            index=_safe_index(qual_opts, seed["Qualification"]) if is_edit_mode else 0,
            key=f"qual_{nonce}",
        )
        transfer_req = st.selectbox(
            "මාරුවීම් ඉල්ලුම්",
            options=transfer_opts,
            index=_safe_index(transfer_opts, seed["Transfer_Request"]) if is_edit_mode else 0,
            key=f"tr_{nonce}",
        )

    with c3:
        first_date_val = st.date_input(
            "මුල් පත්වීම් දිනය (Calendar)",
            value=seed["First_Appointment_Date"] if is_edit_mode else None,
            min_value=date(1970, 1, 1),
            max_value=date.today(),
            key=f"fdate_{nonce}",
        )
        st.markdown(
            f'<div class="duration-box">⏳ කලාපයේ / මුළු සේවා කාලය: {calc_duration(first_date_val) or "නැත"}</div>',
            unsafe_allow_html=True,
        )
        sch_date_val = st.date_input(
            "පාසලට පැමිණි දිනය (Calendar)",
            value=seed["Present_School_Date"] if is_edit_mode else None,
            min_value=date(1970, 1, 1),
            max_value=date.today(),
            key=f"sdate_{nonce}",
        )
        st.markdown(
            f'<div class="duration-box">⏳ පාසලේ සේවා කාලය: {calc_duration(sch_date_val) or "නැත"}</div>',
            unsafe_allow_html=True,
        )

    c4, c5 = st.columns(2)
    with c4:
        app_subject = st.selectbox(
            "පත්වීම් විෂය *",
            options=subject_opts,
            index=_safe_index(subject_opts, seed["Appointment_Subject"]) if is_edit_mode else 0,
            key=f"sub_{nonce}",
        )
        if is_other_subject_selected(app_subject):
            app_sub_other = st.text_input(
                "වෙනත් ගුරු විස්තරය (පත්වීම් විෂය 'වෙනත්' තේරූ හේතුව) *",
                value=seed["Appointment_Subject_Other"] if is_edit_mode else "",
                key=f"subo_{nonce}",
            )
        else:
            app_sub_other = "නැත"
    with c5:
        os1 = st.selectbox(
            "වෙනත් විෂය 1",
            options=subject_opts,
            index=_safe_index(subject_opts, seed["Other_Subject_1"]) if is_edit_mode else 0,
            key=f"os1_{nonce}",
        )
        os2 = st.selectbox(
            "වෙනත් විෂය 2",
            options=subject_opts,
            index=_safe_index(subject_opts, seed["Other_Subject_2"]) if is_edit_mode else 0,
            key=f"os2_{nonce}",
        )
        os3 = st.selectbox(
            "වෙනත් විෂය 3",
            options=subject_opts,
            index=_safe_index(subject_opts, seed["Other_Subject_3"]) if is_edit_mode else 0,
            key=f"os3_{nonce}",
        )

    other_details = st.text_area(
        "වෙනත් විස්තර (Sheet එකේ පහළටම Save වේ)",
        value=seed["Other_Details"] if is_edit_mode else "",
        key=f"odet_{nonce}",
    )

    if is_edit_mode:
        b_upd, b_del, b_cancel = st.columns([2, 1.3, 1.2])
        with b_upd:
            update_clicked = st.button("💾 Update Record", type="primary", use_container_width=True)
        with b_del:
            conf_del = st.checkbox("Delete තහවුරු", key=f"conf_del_form_{nonce}")
            delete_clicked = st.button("🗑️ Delete Record", use_container_width=True)
        with b_cancel:
            cancel_clicked = st.button("↩️ Cancel / New Form", use_container_width=True)

        if cancel_clicked:
            hard_reset_entry_form()
            st.rerun()

        if delete_clicked:
            if not conf_del:
                st.warning("⚠️ Delete කිරීමට පෙර 'Delete තහවුරු' tick කරන්න.")
            else:
                cur_df = st.session_state["df_teachers"].copy().reset_index(drop=True)
                if 0 <= int(editing_idx) < len(cur_df):
                    upd_df = cur_df.drop(index=int(editing_idx)).reset_index(drop=True)
                    write_teachers_sheet_ordered(upd_df)
                hard_reset_entry_form()
                st.toast("🗑️ Record එක Delete වුණා & Summary update වුණා!")
                st.rerun()

        if update_clicked:
            b_parsed = parse_date_safe(birth_date_val)
            clean_school = normalize_school_label(school)
            clean_census = resolve_census_no_for_school(clean_school, auto_census, df_schools, df_teachers)
            if not teacher_name.strip() or clean_school == "නැත" or division == "නැත" or app_subject == "නැත" or not b_parsed:
                st.warning("⚠️ කරුණාකර කොට්ඨාසය, පාසල, ගුරුභවතාගේ නම, පත්වීම් විෂය සහ උපන් දිනය ඇතුළත් කරන්න.")
            elif is_other_subject_selected(app_subject) and not str(app_sub_other).strip():
                st.warning("⚠️ පත්වීම් විෂය 'වෙනත්' තේරූ නිසා 'වෙනත් ගුරු විස්තරය' ඇතුළත් කරන්න.")
            else:
                cur_df = st.session_state["df_teachers"].copy().reset_index(drop=True)
                idx_i = int(editing_idx)
                if 0 <= idx_i < len(cur_df):
                    cur_df.at[idx_i, "Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    cur_df.at[idx_i, "Division"] = division
                    cur_df.at[idx_i, "School"] = clean_school
                    cur_df.at[idx_i, "Census_No"] = clean_census
                    cur_df.at[idx_i, "Teacher_Name"] = teacher_name.strip()
                    cur_df.at[idx_i, "Gender"] = gender
                    cur_df.at[idx_i, "NIC"] = normalize_nic(nic) or "නැත"
                    cur_df.at[idx_i, "Birth_Date"] = b_parsed.strftime("%Y-%m-%d")
                    cur_df.at[idx_i, "DOB"] = calc_pension_date_from_birth_date(b_parsed) or "නැත"
                    cur_df.at[idx_i, "Phone"] = phone.strip() or "නැත"
                    cur_df.at[idx_i, "Address"] = address.strip() or "නැත"
                    cur_df.at[idx_i, "Qualification"] = qualification
                    cur_df.at[idx_i, "First_Appointment_Date"] = first_date_val.strftime("%Y-%m-%d") if first_date_val else "නැත"
                    cur_df.at[idx_i, "Total_Service_Duration"] = calc_duration(first_date_val) or "නැත"
                    cur_df.at[idx_i, "Present_School_Date"] = sch_date_val.strftime("%Y-%m-%d") if sch_date_val else "නැත"
                    cur_df.at[idx_i, "School_Service_Duration"] = calc_duration(sch_date_val) or "නැත"
                    cur_df.at[idx_i, "Appointment_Subject"] = app_subject
                    cur_df.at[idx_i, "Appointment_Subject_Other"] = str(app_sub_other).strip() or "නැත"
                    cur_df.at[idx_i, "Other_Subject_1"] = os1
                    cur_df.at[idx_i, "Other_Subject_2"] = os2
                    cur_df.at[idx_i, "Other_Subject_3"] = os3
                    cur_df.at[idx_i, "Transfer_Request"] = transfer_req
                    cur_df.at[idx_i, "Other_Details"] = other_details.strip() or "නැත"
                    write_teachers_sheet_ordered(cur_df)
                hard_reset_entry_form()
                st.toast("✅ Record එක Update වුණා & Summary update වුණා!")
                st.rerun()
    else:
        col_save, col_clear = st.columns([3, 1])
        with col_save:
            submitted = st.button("💾 Save Teacher Record", type="primary", use_container_width=True)
        with col_clear:
            manual_clear = st.button("🧹 Form Empty", use_container_width=True)

        if manual_clear:
            hard_reset_entry_form()
            st.rerun()

        if submitted:
            b_parsed = parse_date_safe(birth_date_val)
            clean_school = normalize_school_label(school)
            clean_census = resolve_census_no_for_school(clean_school, auto_census, df_schools, df_teachers)
            if not teacher_name.strip() or clean_school == "නැත" or division == "නැත" or app_subject == "නැත" or not b_parsed:
                st.warning("⚠️ කරුණාකර කොට්ඨාසය, පාසල, ගුරුභවතාගේ නම, පත්වීම් විෂය සහ උපන් දිනය ඇතුළත් කරන්න.")
            elif is_other_subject_selected(app_subject) and not str(app_sub_other).strip():
                st.warning("⚠️ පත්වීම් විෂය 'වෙනත්' තේරූ නිසා 'වෙනත් ගුරු විස්තරය' ඇතුළත් කරන්න.")
            else:
                b_str = b_parsed.strftime("%Y-%m-%d")
                pension_str = calc_pension_date_from_birth_date(b_parsed)
                f_str = first_date_val.strftime("%Y-%m-%d") if first_date_val else "නැත"
                s_str = sch_date_val.strftime("%Y-%m-%d") if sch_date_val else "නැත"
                row_dict = {
                    "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Division": division,
                    "School": clean_school,
                    "Census_No": clean_census,
                    "Teacher_Name": teacher_name.strip(),
                    "Gender": gender,
                    "NIC": normalize_nic(nic) or "නැත",
                    "Birth_Date": b_str,
                    "DOB": pension_str or "නැත",
                    "Phone": phone.strip() or "නැත",
                    "Address": address.strip() or "නැත",
                    "Qualification": qualification,
                    "First_Appointment_Date": f_str,
                    "Total_Service_Duration": calc_duration(first_date_val) or "නැත",
                    "Present_School_Date": s_str,
                    "School_Service_Duration": calc_duration(sch_date_val) or "නැත",
                    "Appointment_Subject": app_subject,
                    "Appointment_Subject_Other": str(app_sub_other).strip() or "නැත",
                    "Other_Subject_1": os1,
                    "Other_Subject_2": os2,
                    "Other_Subject_3": os3,
                    "Transfer_Request": transfer_req,
                    "Other_Details": other_details.strip() or "නැත",
                }
                append_teacher_row(row_dict)
                hard_reset_entry_form()
                st.toast(f"✅ Save වුණා! (Census_No: {clean_census} | Pension: {pension_str})")
                st.rerun()


@st.fragment
def render_list_editor():
    st.subheader("📋 සියලුම ගුරු තොරතුරු (Side Dropdown Edit + Summary Update)")
    df_teachers = st.session_state["df_teachers"]
    df_schools = st.session_state["df_schools"]
    lists_dict = st.session_state["lists_dict"]

    if df_teachers.empty:
        st.info("දත්ත නැත.")
        return

    school_opts = deduplicate_school_options(
        (df_schools["School"].tolist() if not df_schools.empty else []) + df_teachers["School"].tolist()
    )
    div_opts = ["නැත"] + [d for d in dict.fromkeys(lists_dict.get("Divisions", [])) if d and d != "නැත"]
    qual_opts = ["නැත"] + [q for q in dict.fromkeys(lists_dict.get("Qualifications", [])) if q and q != "නැත"]
    transfer_opts = ["නැත"] + [t for t in dict.fromkeys(lists_dict.get("Transfer_Types", [])) if t and t != "නැත"]
    subject_opts = ensure_none_first_subjects(lists_dict.get("Subjects", []))

    col_table, col_side = st.columns([2.3, 1])

    with col_table:
        edit_df = df_teachers[display_cols].copy()
        edited = st.data_editor(
            edit_df.rename(columns=COL_LABELS_SI),
            use_container_width=True,
            num_rows="dynamic",
            hide_index=True,
            key="teachers_editor",
            column_config={
                COL_LABELS_SI["Division"]: st.column_config.SelectboxColumn(options=div_opts),
                COL_LABELS_SI["School"]: st.column_config.SelectboxColumn(options=school_opts),
                COL_LABELS_SI["Gender"]: st.column_config.SelectboxColumn(options=GENDER_OPTIONS),
                COL_LABELS_SI["Qualification"]: st.column_config.SelectboxColumn(options=qual_opts),
                COL_LABELS_SI["Transfer_Request"]: st.column_config.SelectboxColumn(options=transfer_opts),
                COL_LABELS_SI["Appointment_Subject"]: st.column_config.SelectboxColumn(options=subject_opts),
                COL_LABELS_SI["Other_Subject_1"]: st.column_config.SelectboxColumn(options=subject_opts),
                COL_LABELS_SI["Other_Subject_2"]: st.column_config.SelectboxColumn(options=subject_opts),
                COL_LABELS_SI["Other_Subject_3"]: st.column_config.SelectboxColumn(options=subject_opts),
            },
        )

    with col_side:
        st.markdown("### ✏️ Side Record Editor (Dropdown)")
        labels = [
            f"{i + 1}. {r.get('Teacher_Name', '')} ({normalize_school_label(r.get('School', ''))})"
            for i, r in df_teachers.iterrows()
        ]
        sel_idx = st.selectbox(
            "ගුරුභවතා තෝරන්න",
            options=list(range(len(labels))),
            format_func=lambda idx: labels[idx],
            key="side_edit_idx",
        )
        cur_row = df_teachers.iloc[sel_idx]

        cur_div = str(cur_row.get("Division", "නැත")).strip()
        div_opts_sel = [cur_div] + div_opts if cur_div not in div_opts else div_opts

        cur_sch = normalize_school_label(cur_row.get("School", "නැත"))
        school_opts_sel = [cur_sch] + school_opts if cur_sch not in school_opts else school_opts

        cur_gen = str(cur_row.get("Gender", "නැත")).strip()
        gen_opts_sel = [cur_gen] + GENDER_OPTIONS if cur_gen not in GENDER_OPTIONS else GENDER_OPTIONS

        cur_qual = str(cur_row.get("Qualification", "නැත")).strip()
        qual_opts_sel = [cur_qual] + qual_opts if cur_qual not in qual_opts else qual_opts

        cur_tr = str(cur_row.get("Transfer_Request", "නැත")).strip()
        tr_opts_sel = [cur_tr] + transfer_opts if cur_tr not in transfer_opts else transfer_opts

        cur_sub = str(cur_row.get("Appointment_Subject", "නැත")).strip()
        sub_opts_sel = [cur_sub] + subject_opts if cur_sub not in subject_opts else subject_opts

        s_div = st.selectbox("කොට්ඨාසය", options=div_opts_sel, index=div_opts_sel.index(cur_div), key=f"s_div_{sel_idx}")
        s_sch = st.selectbox("පාසලේ නම", options=school_opts_sel, index=school_opts_sel.index(cur_sch), key=f"s_sch_{sel_idx}")
        s_cen = resolve_census_no_for_school(s_sch, cur_row.get("Census_No", ""), df_schools, df_teachers)
        st.caption(f"Auto Census_No: **{s_cen}**")
        s_name = st.text_input("ගුරුභවතාගේ නම", value=str(cur_row.get("Teacher_Name", "")), key=f"s_name_{sel_idx}")
        s_gen = st.selectbox("ස්ත්‍රී/පුරුෂ", options=gen_opts_sel, index=gen_opts_sel.index(cur_gen), key=f"s_gen_{sel_idx}")
        s_nic = st.text_input("ජා.හැ. අංකය", value=str(cur_row.get("NIC", "")), key=f"s_nic_{sel_idx}")
        s_bday = st.date_input(
            "උපන් දිනය",
            value=parse_date_safe(cur_row.get("Birth_Date", "")),
            min_value=date(1950, 1, 1),
            max_value=date.today(),
            key=f"s_bday_{sel_idx}",
        )
        st.caption(f"Auto Pension (60): **{calc_pension_date_from_birth_date(s_bday) or 'නැත'}**")
        s_phone = st.text_input("දුරකථන", value=str(cur_row.get("Phone", "")), key=f"s_phone_{sel_idx}")
        s_addr = st.text_input("ලිපිනය", value=str(cur_row.get("Address", "")), key=f"s_addr_{sel_idx}")
        s_qual = st.selectbox("සුදුසුකම", options=qual_opts_sel, index=qual_opts_sel.index(cur_qual), key=f"s_qual_{sel_idx}")
        s_tr = st.selectbox("මාරුවීම්", options=tr_opts_sel, index=tr_opts_sel.index(cur_tr), key=f"s_tr_{sel_idx}")
        s_fdate = st.date_input(
            "මුල් පත්වීම් දිනය",
            value=parse_date_safe(cur_row.get("First_Appointment_Date", "")),
            min_value=date(1970, 1, 1),
            max_value=date.today(),
            key=f"s_fdate_{sel_idx}",
        )
        st.caption(f"කලාපයේ සේවා කාලය: **{calc_duration(s_fdate) or 'නැත'}**")
        s_sdate = st.date_input(
            "පාසලට පැමිණි දිනය",
            value=parse_date_safe(cur_row.get("Present_School_Date", "")),
            min_value=date(1970, 1, 1),
            max_value=date.today(),
            key=f"s_sdate_{sel_idx}",
        )
        st.caption(f"පාසලේ සේවා කාලය: **{calc_duration(s_sdate) or 'නැත'}**")
        s_sub = st.selectbox("පත්වීම් විෂය", options=sub_opts_sel, index=sub_opts_sel.index(cur_sub), key=f"s_sub_{sel_idx}")
        if is_other_subject_selected(s_sub):
            s_sub_other = st.text_input(
                "වෙනත් ගුරු විස්තරය",
                value=str(cur_row.get("Appointment_Subject_Other", "")),
                key=f"s_subo_{sel_idx}",
            )
        else:
            s_sub_other = "නැත"
        s_odet = st.text_area("වෙනත් විස්තර", value=str(cur_row.get("Other_Details", "")), key=f"s_odet_{sel_idx}")

        if st.button("✅ Apply Side Edit to Sheet", type="primary", use_container_width=True):
            updated_df = df_teachers.copy()
            updated_df.at[sel_idx, "Division"] = s_div
            updated_df.at[sel_idx, "School"] = normalize_school_label(s_sch)
            updated_df.at[sel_idx, "Census_No"] = s_cen
            updated_df.at[sel_idx, "Teacher_Name"] = s_name.strip()
            updated_df.at[sel_idx, "Gender"] = s_gen
            updated_df.at[sel_idx, "NIC"] = normalize_nic(s_nic) or "නැත"
            updated_df.at[sel_idx, "Birth_Date"] = s_bday.strftime("%Y-%m-%d") if s_bday else ""
            updated_df.at[sel_idx, "First_Appointment_Date"] = s_fdate.strftime("%Y-%m-%d") if s_fdate else "නැත"
            updated_df.at[sel_idx, "Present_School_Date"] = s_sdate.strftime("%Y-%m-%d") if s_sdate else "නැත"
            updated_df.at[sel_idx, "Qualification"] = s_qual
            updated_df.at[sel_idx, "Transfer_Request"] = s_tr
            updated_df.at[sel_idx, "Phone"] = s_phone.strip() or "නැත"
            updated_df.at[sel_idx, "Address"] = s_addr.strip() or "නැත"
            updated_df.at[sel_idx, "Appointment_Subject"] = s_sub
            updated_df.at[sel_idx, "Appointment_Subject_Other"] = str(s_sub_other).strip() or "නැත"
            updated_df.at[sel_idx, "Other_Details"] = s_odet.strip() or "නැත"
            updated_df.at[sel_idx, "Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            write_teachers_sheet_ordered(updated_df)
            st.success("✅ Side edit save වුණා & Summary update වුණා!")
            st.rerun()

    if st.button("💾 Save Table Changes to Google Sheet", type="primary", use_container_width=True):
        inv_map = {v: k for k, v in COL_LABELS_SI.items()}
        raw_edited = edited.rename(columns=inv_map)
        raw_edited["Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        write_teachers_sheet_ordered(raw_edited)
        st.success("✅ Teachers & Summary sheet යාවත්කාලීන කළා!")

    st.download_button(
        "📥 Download Full Excel (.xlsx - Teachers + Summary)",
        data=build_excel_download(df_teachers),
        file_name="Wellawaya_Teachers_All.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )


def render_summary_page():
    st.subheader("📊 Summary Sheet — Teachers Records වලින් School Total (Census_No අනුව)")
    df_teachers = st.session_state["df_teachers"]
    clean_df, _ = deduplicate_teachers_df(df_teachers)
    summary_df = build_school_summary_from_teachers(clean_df)
    total_teachers = int(len(clean_df))
    school_total = count_schools_from_teachers_census(clean_df)
    missing_census_cnt = int(clean_df["Census_No"].apply(lambda x: normalize_census_no(x) == "").sum())

    m1, m2, m3 = st.columns(3)
    m1.metric("🏫 School Total (Unique Census_No)", school_total)
    m2.metric("👨‍🏫 Teachers Total", total_teachers)
    m3.metric("⚠️ Census_No නැති Records", missing_census_cnt)

    if st.button("📤 Update Google Sheet 'Summary' Tab Now", type="primary", use_container_width=True):
        sync_summary_sheet(clean_df)
        st.success(f"✅ Summary sheet update වුණා! (School Total: {school_total}, Teachers: {total_teachers})")

    st.dataframe(summary_df, use_container_width=True, hide_index=True)
    st.download_button(
        "📥 Download Excel (.xlsx - Teachers + Summary)",
        data=build_excel_download(clean_df),
        file_name="Wellawaya_Teachers_Summary.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )


def render_print_a4_page():
    st.markdown('<div class="no-print-ui">', unsafe_allow_html=True)
    st.subheader("🖨️ A4 Blank Manual Entry Form (Print)")
    col_p, col_d = st.columns(2)
    with col_p:
        components.html(
            """
            <button onclick="window.parent.print()" style="width:100%;padding:10px 14px;background:#1e3a8a;color:#fff;border:none;border-radius:8px;font-weight:700;cursor:pointer;">
              🖨️ Print A4 Form (Ctrl+P)
            </button>
            """,
            height=52,
        )
    with col_d:
        st.download_button(
            "⬇️ Download A4 Blank Form (.html)",
            data=a4_html_sidebar.encode("utf-8"),
            file_name="Wellawaya_Teacher_Blank_Form_A4.html",
            mime="text/html",
            use_container_width=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)
    components.html(a4_html_sidebar, height=880, scrolling=True)


if nav == "📝 ඇතුළත් කිරීම":
    render_entry_form()

elif nav == "🔍 සෙවීම (Search & Pension Year Range)":
    st.subheader("🔍 Search & Pension Year Range (From Birth Date)")
    df_teachers = st.session_state["df_teachers"]
    lists_dict = st.session_state["lists_dict"]

    if df_teachers.empty:
        st.info("Google Sheet එකේ දත්ත නැත.")
    else:
        base_df = df_teachers.copy().reset_index(drop=True)
        base_df["_orig_idx"] = base_df.index

        sf = st.session_state["search_filters"]
        school_opts = [s for s in deduplicate_school_options(base_df["School"].tolist()) if s != "නැත"]
        raw_subs = [str(x).strip() for x in base_df["Appointment_Subject"].unique() if str(x).strip()]
        subj_unique = ensure_none_first_subjects(
            list(dict.fromkeys(raw_subs + [canonical_subject_label(x) for x in raw_subs]))
        )
        gender_unique = sorted([x for x in base_df["Gender"].unique() if str(x).strip()])

        with st.form("search_form"):
            s1, s2, s3 = st.columns(3)
            with s1:
                f_nic = st.text_input("🆔 NIC", value=sf["nic"]).strip()
            with s2:
                f_name = st.text_input("👤 නම", value=sf["name"]).strip()
            with s3:
                f_schools = st.multiselect("🏫 පාසල්", school_opts, default=[x for x in sf["schools"] if x in school_opts])

            s4, s5, s6 = st.columns([2.5, 1.25, 1.25])
            with s4:
                f_subjs = st.multiselect("📚 විෂය", subj_unique, default=[x for x in sf["subjs"] if x in subj_unique])
            with s5:
                f_genders = st.multiselect("⚧ Gender", gender_unique, default=[x for x in sf["genders"] if x in gender_unique])
            with s6:
                f_divs = st.multiselect("📍 කොට්ඨාස", lists_dict["Divisions"], default=[x for x in sf["divs"] if x in lists_dict["Divisions"]])

            y1, y2, y3, y4, y5 = st.columns([1.3, 1.5, 1.5, 1.8, 1.8])
            with y1:
                f_use_yr = st.checkbox("Year Range Enable", value=bool(sf["use_year_range"]))
            with y2:
                f_yr_from = st.number_input("Pension Year සිට", min_value=1990, max_value=2100, value=int(sf["year_from"]), step=1)
            with y3:
                f_yr_to = st.number_input("Pension Year දක්වා", min_value=1990, max_value=2100, value=int(sf["year_to"]), step=1)
            with y4:
                f_ret_from = st.date_input("Pension Date සිට (Calendar)", value=sf["ret_from"], min_value=date(1990, 1, 1), max_value=date(2100, 12, 31))
            with y5:
                f_ret_to = st.date_input("Pension Date දක්වා (Calendar)", value=sf["ret_to"], min_value=date(1990, 1, 1), max_value=date(2100, 12, 31))

            b1, b2 = st.columns([2, 1])
            with b1:
                apply_btn = st.form_submit_button("🔍 Search Apply", type="primary", use_container_width=True)
            with b2:
                reset_btn = st.form_submit_button("🧹 Reset Filters", use_container_width=True)

        if apply_btn:
            st.session_state["search_filters"] = {
                "nic": f_nic, "name": f_name, "schools": f_schools, "subjs": f_subjs,
                "genders": f_genders, "divs": f_divs, "use_year_range": bool(f_use_yr),
                "year_from": int(f_yr_from), "year_to": int(f_yr_to),
                "ret_from": f_ret_from, "ret_to": f_ret_to,
            }
            sf = st.session_state["search_filters"]
        elif reset_btn:
            st.session_state["search_filters"] = {
                "nic": "", "name": "", "schools": [], "subjs": [], "genders": [], "divs": [],
                "use_year_range": False, "year_from": 2026, "year_to": 2035,
                "ret_from": None, "ret_to": None,
            }
            sf = st.session_state["search_filters"]

        res_df = base_df.copy()
        filter_parts = []
        if sf["divs"]:
            res_df = res_df[res_df["Division"].astype(str).str.strip().isin(set(sf["divs"]))]
            filter_parts.append(f"Div={','.join(sf['divs'])}")
        if sf["schools"]:
            selected_keys = {school_name_fallback_key(x) for x in sf["schools"] if school_name_fallback_key(x)}
            res_df = res_df[res_df["School"].apply(lambda x: school_name_fallback_key(x) in selected_keys)]
            filter_parts.append(f"Schools={len(sf['schools'])}")
        if sf["subjs"]:
            q_norms = {normalize_subject_text(x) for x in sf["subjs"]}
            q_canons = {canonical_subject_label(x) for x in sf["subjs"]}
            res_df = res_df[res_df["Appointment_Subject"].apply(lambda v: normalize_subject_text(v) in q_norms or canonical_subject_label(v) in q_canons)]
            filter_parts.append(f"Subj={','.join(sf['subjs'])}")
        if sf["genders"]:
            res_df = res_df[res_df["Gender"].astype(str).str.strip().isin(set(sf["genders"]))]
            filter_parts.append(f"Gender={','.join(sf['genders'])}")
        if sf["nic"]:
            res_df = res_df[res_df["NIC"].apply(normalize_nic).str.contains(normalize_nic(sf["nic"]), na=False, regex=False)]
            filter_parts.append(f"NIC={sf['nic']}")
        if sf["name"]:
            res_df = res_df[res_df["Teacher_Name"].str.contains(sf["name"], case=False, na=False, regex=False)]
            filter_parts.append(f"Name={sf['name']}")

        if sf["use_year_range"]:
            yr_min = min(int(sf["year_from"]), int(sf["year_to"]))
            yr_max = max(int(sf["year_from"]), int(sf["year_to"]))
            def _in_yr_range(row) -> bool:
                d_p = parse_date_safe(row.get("DOB", "")) or parse_date_safe(calc_pension_date_from_birth_date(row.get("Birth_Date", "")))
                return d_p is not None and yr_min <= d_p.year <= yr_max
            res_df = res_df[res_df.apply(_in_yr_range, axis=1)]
            filter_parts.append(f"PensionYr={yr_min}-{yr_max}")

        ret_from_d = parse_date_safe(sf.get("ret_from"))
        ret_to_d = parse_date_safe(sf.get("ret_to"))
        if ret_from_d or ret_to_d:
            def _in_date_range(row) -> bool:
                d_p = parse_date_safe(row.get("DOB", "")) or parse_date_safe(calc_pension_date_from_birth_date(row.get("Birth_Date", "")))
                if d_p is None:
                    return False
                if ret_from_d and d_p < ret_from_d:
                    return False
                if ret_to_d and d_p > ret_to_d:
                    return False
                return True
            res_df = res_df[res_df.apply(_in_date_range, axis=1)]
            filter_parts.append(f"PensionDate={ret_from_d or ''}..{ret_to_d or ''}")

        search_teacher_cnt = len(res_df)
        search_school_cnt = count_schools_from_teachers_census(res_df)

        k1, k2 = st.columns(2)
        k1.metric("🔍 Search Count — ගුරුවරු", search_teacher_cnt)
        k2.metric("🏫 Search Count — පාසල් (Unique Census_No)", search_school_cnt)

        st.markdown(
            f'<div class="total-banner">📊 Search Result Count: {search_teacher_cnt} ගුරුවරු | {search_school_cnt} පාසල් (Unique Census_No)</div>',
            unsafe_allow_html=True,
        )

        st.dataframe(res_df[display_cols].rename(columns=COL_LABELS_SI), use_container_width=True, hide_index=True, height=380)

        # Search Result එකෙන් Record එක තෝරා කෙළින්ම ඇතුළත් කිරීමේ Form (Edit Mode) එකට යැවීම
        if not res_df.empty:
            res_records = res_df.to_dict("records")
            rec_labels = [
                f"#{int(r['_orig_idx']) + 1} — {r.get('Teacher_Name', '')} | NIC: {r.get('NIC', '')} | {normalize_school_label(r.get('School', ''))}"
                for r in res_records
            ]
            c_pick, c_go = st.columns([3, 1])
            with c_pick:
                chosen_pos = st.selectbox(
                    "Edit කිරීමට Record එක තෝරන්න",
                    options=list(range(len(rec_labels))),
                    format_func=lambda i: rec_labels[i],
                    key="search_pick_for_entry",
                )
            with c_go:
                st.write("")
                st.write("")
                if st.button("✏️ Open in Entry Form", type="primary", use_container_width=True):
                    chosen_rec = res_records[chosen_pos]
                    load_record_into_entry_form(int(chosen_rec["_orig_idx"]), chosen_rec)
                    st.rerun()

        a4_search_html = build_search_results_a4_html(res_df, " | ".join(filter_parts))
        p1, p2 = st.columns(2)
        with p1:
            components.html(
                """
                <button onclick="window.parent.print()" style="width:100%;padding:10px 14px;background:#1e3a8a;color:#fff;border:none;border-radius:8px;font-weight:700;cursor:pointer;">
                  🖨️ Print Search Results (A4)
                </button>
                """,
                height=52,
            )
        with p2:
            st.download_button(
                "📥 Download Excel (.xlsx - Teachers + Summary)",
                data=build_excel_download(res_df),
                file_name="Wellawaya_Teachers_Search.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        with st.expander("📄 A4 Print Preview (Search Results)", expanded=False):
            components.html(a4_search_html, height=560, scrolling=True)

elif nav == "📋 නාමලේඛනය":
    render_list_editor()

elif nav == "📊 Summary Sheet":
    render_summary_page()

elif nav == "🖨️ A4 Form Print":
    render_print_a4_page()
