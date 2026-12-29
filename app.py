import hashlib
import hmac
import html
import io
import json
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
        .future-duration-box {
            background: #fef2f2;
            border: 1.5px solid #ef4444;
            border-left: 5px solid #dc2626;
            padding: 8px 12px;
            border-radius: 5px;
            font-weight: 700;
            color: #991b1b;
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
        .search-totals-row {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 12px;
            margin-top: 8px;
            margin-bottom: 10px;
        }
        .search-total-card-sheet {
            background: #eff6ff;
            border: 1.5px solid #2563eb;
            border-left: 6px solid #1e3a8a;
            border-radius: 8px;
            padding: 10px 14px;
            color: #1e3a8a;
        }
        .search-total-card-search {
            background: #fefce8;
            border: 1.5px solid #eab308;
            border-left: 6px solid #ca8a04;
            border-radius: 8px;
            padding: 10px 14px;
            color: #854d0e;
        }
        .search-total-label {
            font-size: 13px;
            font-weight: 700;
            margin-bottom: 2px;
        }
        .search-total-num {
            font-size: 24px;
            font-weight: 800;
            line-height: 1.2;
        }
        .search-total-sub {
            font-size: 12px;
            opacity: 0.9;
            margin-top: 2px;
        }
        .subject-list-box {
            background: #f8fafc;
            border: 1px solid #cbd5e1;
            border-left: 5px solid #1e3a8a;
            border-radius: 8px;
            padding: 12px 16px;
            margin-top: 8px;
            margin-bottom: 12px;
            line-height: 1.85;
            font-size: 15px;
            color: #0f172a;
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
DELETED_WS_NAME = "Deleted_Teachers"
SUMMARY_WS_NAME = "Summary"
CADRE_WS_NAME = "Approved_Cadre"
AUTH_WS_NAME = "Auth_Config"

DEFAULT_AUTH_USER = "admin"
DEFAULT_AUTH_PASS = "admin123"
DEFAULT_RESET_PIN = "wellawaya2026"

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

DELETED_COLS = ["Deleted_At"] + TEACHER_COLS
CADRE_COLS = ["Census_No", "Division", "School", "Approved_Cadre"]

COL_LABELS_SI = {
    "Deleted_At": "මකා දැමූ වේලාව",
    "Timestamp": "ඇතුළත් කළ වේලාව",
    "Division": "කොට්ඨාසය",
    "School": "පාසලේ නම",
    "Census_No": "සංගණන අංකය",
    "Teacher_Name": "ගුරුභවතාගේ නම",
    "Gender": "ස්ත්‍රී/පුරුෂ",
    "NIC": "ජා.හැ. අංකය",
    "Birth_Date": "උපන් දිනය (Birth Date)",
    "DOB": "විශ්‍රාම යන දිනය (Pension Date)",
    "Phone": "දුරකථන අංකය",
    "Address": "ලිපිනය",
    "Qualification": "සුදුසුකම",
    "First_Appointment_Date": "මුල් පත්වීම් දිනය",
    "Total_Service_Duration": "කලාපයේ සේවා කාලය",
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

GENDER_OPTIONS = ["නැත", "මයා", "මිය"]
_GENDER_ALIAS_MAP = {
    "මයා": "මයා",
    "මිය": "මිය",
    "පුරුෂ": "මයා",
    "ස්ත්‍රී": "මිය",
    "නැත": "නැත",
    "": "නැත",
}


def normalize_gender_option(val: str) -> str:
    txt = unicodedata.normalize("NFC", str(val or "")).strip()
    return _GENDER_ALIAS_MAP.get(txt, "නැත")


_SCHOOL_ALIAS_MAP = {}
_EMPTY_NIC_TOKENS = {"", "නැත", "NONE", "NULL", "NAN", "N/A", "NA", "-"}


def hash_password_sha256(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def verify_password_hash(password: str, salt: str, expected_hash: str) -> bool:
    if not expected_hash:
        return False
    actual = hash_password_sha256(password, salt)
    return hmac.compare_digest(actual, str(expected_hash).strip())


def get_reset_pin() -> str:
    try:
        if "auth_reset_pin" in st.secrets and str(st.secrets["auth_reset_pin"]).strip():
            return str(st.secrets["auth_reset_pin"]).strip()
    except Exception:
        pass
    return DEFAULT_RESET_PIN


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
    elif "Birth_Date" not in hdrs and title == TEACHERS_WS_NAME:
        if "DOB" in hdrs:
            idx = hdrs.index("DOB")
            hdrs.insert(idx, "Birth_Date")
        else:
            hdrs.append("Birth_Date")
        ws.update("A1", [hdrs], value_input_option="USER_ENTERED")
    return ws


def load_auth_config() -> dict:
    secret_user = ""
    secret_hash = ""
    try:
        secret_user = str(st.secrets.get("auth_username", "")).strip()
        secret_hash = str(st.secrets.get("auth_password_hash", "")).strip()
    except Exception:
        pass
    try:
        sh = get_sheet()
        ws_a = ensure_ws(sh, AUTH_WS_NAME, ["Username", "Salt", "Password_Hash", "Updated_At"], rows=20)
        vals = ws_a.get_all_values()
        if len(vals) > 1 and any(str(x).strip() for x in vals[1]):
            row = (list(vals[1]) + ["", "", "", ""])[:4]
            u, s, h, upd = [str(x).strip() for x in row]
            if u and h:
                return {"username": u, "salt": s or "wellawaya_salt", "password_hash": h, "updated_at": upd, "source": "sheet"}
        salt = "wellawaya_salt"
        pwd_hash = hash_password_sha256(DEFAULT_AUTH_PASS, salt)
        now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ws_a.clear()
        ws_a.update("A1", [["Username", "Salt", "Password_Hash", "Updated_At"], [DEFAULT_AUTH_USER, salt, pwd_hash, now_s]], value_input_option="USER_ENTERED")
        return {"username": DEFAULT_AUTH_USER, "salt": salt, "password_hash": pwd_hash, "updated_at": now_s, "source": "sheet"}
    except Exception:
        if secret_user and secret_hash:
            return {"username": secret_user, "salt": "", "password_hash": secret_hash, "updated_at": "", "source": "secrets"}
        return {
            "username": DEFAULT_AUTH_USER,
            "salt": "wellawaya_salt",
            "password_hash": hash_password_sha256(DEFAULT_AUTH_PASS, "wellawaya_salt"),
            "updated_at": "",
            "source": "default",
        }


def save_auth_config(username: str, new_password: str) -> tuple[bool, str]:
    clean_user = str(username or "").strip()
    if not clean_user:
        return False, "Username හිස්ව තැබිය නොහැක."
    if len(new_password) < 4:
        return False, "Password එක අවම වශයෙන් අකුරු 4 ක්වත් තිබිය යුතුය."
    salt = hashlib.sha256(f"{clean_user}:{datetime.now().isoformat()}".encode("utf-8")).hexdigest()[:16]
    pwd_hash = hash_password_sha256(new_password, salt)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        sh = get_sheet()
        ws_a = ensure_ws(sh, AUTH_WS_NAME, ["Username", "Salt", "Password_Hash", "Updated_At"], rows=20)
        ws_a.clear()
        ws_a.update("A1", [["Username", "Salt", "Password_Hash", "Updated_At"], [clean_user, salt, pwd_hash, now_s]], value_input_option="USER_ENTERED")
        st.session_state["auth_config"] = {"username": clean_user, "salt": salt, "password_hash": pwd_hash, "updated_at": now_s, "source": "sheet"}
        return True, "Username & Password Google Sheet එකේ Save වුණා!"
    except Exception as e:
        return False, f"Save කිරීමේ දෝෂයක්: {e}"


def verify_login_credentials(username: str, password: str, cfg: dict) -> bool:
    u_in = str(username or "").strip()
    if u_in != str(cfg.get("username", "")).strip():
        return False
    if cfg.get("source") == "secrets":
        return hmac.compare_digest(hashlib.sha256(password.encode("utf-8")).hexdigest(), str(cfg.get("password_hash", "")).strip())
    return verify_password_hash(password, str(cfg.get("salt", "")), str(cfg.get("password_hash", "")))


def render_password_reset_box(cfg: dict, key_prefix: str = "login"):
    with st.expander("🔑 Forgot / Reset Password", expanded=False):
        with st.form(f"{key_prefix}_reset_form"):
            r_user = st.text_input("Username", value=str(cfg.get("username", DEFAULT_AUTH_USER)), key=f"{key_prefix}_r_user")
            r_mode = st.radio("Verify Method", ["Recovery PIN", "Current Password"], horizontal=True, key=f"{key_prefix}_r_mode")
            r_secret = st.text_input("Recovery PIN / Current Password", type="password", key=f"{key_prefix}_r_sec")
            r_new1 = st.text_input("New Password", type="password", key=f"{key_prefix}_r_new1")
            r_new2 = st.text_input("Confirm New Password", type="password", key=f"{key_prefix}_r_new2")
            r_sub = st.form_submit_button("💾 Reset Password", type="primary", use_container_width=True)
        if r_sub:
            verified = False
            if r_mode == "Recovery PIN":
                verified = hmac.compare_digest(r_secret.strip(), get_reset_pin())
            else:
                verified = verify_login_credentials(r_user, r_secret, cfg)
            if not verified:
                st.error("❌ Recovery PIN හෝ Current Password වැරදියි.")
            elif r_new1 != r_new2:
                st.error("❌ New Password දෙක සමාන නැහැ.")
            else:
                ok, msg = save_auth_config(r_user, r_new1)
                if ok:
                    st.success(f"✅ {msg}")
                else:
                    st.error(f"❌ {msg}")


def render_login_screen():
    st.session_state.setdefault("auth_config", load_auth_config())
    cfg = st.session_state["auth_config"]
    st.markdown(
        """
        <div class="main-header">
            <h2>🏫 වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය</h2>
            <p style="margin:0;">ගුරු තොරතුරු කළමනාකරණ පද්ධතිය — Login</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.subheader("🔐 පද්ධතියට ඇතුළත් වන්න")
        with st.form("login_form"):
            in_user = st.text_input("Username", value="", key="login_user_input")
            in_pass = st.text_input("Password", type="password", value="", key="login_pass_input")
            login_btn = st.form_submit_button("🔓 Login", type="primary", use_container_width=True)
        if login_btn:
            if verify_login_credentials(in_user, in_pass, cfg):
                st.session_state["authenticated"] = True
                st.session_state["auth_user"] = in_user.strip()
                st.rerun()
            else:
                st.error("❌ Username හෝ Password වැරදියි.")
        render_password_reset_box(cfg, key_prefix="login")


st.session_state.setdefault("authenticated", False)
if not st.session_state.get("authenticated"):
    render_login_screen()
    st.stop()


def normalize_subject_text(val: str) -> str:
    txt = unicodedata.normalize("NFC", str(val or ""))
    txt = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return re.sub(r"\s*,\s*", ",", txt).lower()


def canonical_subject_label(sub_name: str) -> str:
    raw = unicodedata.normalize("NFC", str(sub_name or ""))
    raw = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", raw)
    raw = re.sub(r"\s+", " ", raw).strip()
    if not raw or raw.lower() in ("nan", "none", "null", "-", "සඳහන් කර නැත", "නැත"):
        return "සඳහන් කර නැත"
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


def build_subject_count_list(df_in: pd.DataFrame) -> list[tuple[str, int]]:
    if df_in is None or df_in.empty or "Appointment_Subject" not in df_in.columns:
        return []
    counts: dict[str, int] = {}
    labels: dict[str, str] = {}
    for raw in df_in["Appointment_Subject"].fillna("").tolist():
        canon = canonical_subject_label(raw)
        key = normalize_subject_text(canon)
        counts[key] = counts.get(key, 0) + 1
        if key not in labels:
            labels[key] = canon
    items = [(labels[k], int(cnt)) for k, cnt in counts.items()]
    items.sort(key=lambda pair: (subject_rank(pair[0]), pair[0]))
    return items


def build_search_table_print_html(df_in: pd.DataFrame, cols: list[str], title: str) -> str:
    safe_df = df_in.reindex(columns=cols, fill_value="").fillna("").astype(str)
    headers_html = "".join(f"<th>{html.escape(COL_LABELS_SI.get(c, c))}</th>" for c in cols)
    rows_list = []
    for i, (_, r) in enumerate(safe_df.iterrows(), start=1):
        cells = "".join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols)
        rows_list.append(f"<tr><td>{i}</td>{cells}</tr>")
    body_rows = "\n".join(rows_list) if rows_list else f'<tr><td colspan="{len(cols) + 1}">දත්ත නැත</td></tr>'
    printed_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)}</title>
  <style>
    @page {{ size: A4 landscape; margin: 8mm; }}
    body {{ font-family: "Noto Sans Sinhala", "Nirmala UI", Arial, sans-serif; color: #111827; margin: 0; padding: 8px; font-size: 9px; }}
    .hdr {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid #1e3a8a; padding-bottom: 5px; margin-bottom: 8px; }}
    .hdr h2 {{ margin: 0; font-size: 13px; color: #1e3a8a; }}
    .hdr .meta {{ font-size: 9px; color: #4b5563; }}
    table {{ width: 100%; border-collapse: collapse; table-layout: auto; }}
    th, td {{ border: 1px solid #6b7280; padding: 3px 4px; text-align: left; vertical-align: top; word-break: break-word; }}
    th {{ background: #eff6ff; color: #1e3a8a; font-weight: 700; }}
    .ftr {{ margin-top: 8px; font-size: 10px; font-weight: 700; }}
  </style>
</head>
<body>
  <div class="hdr">
    <h2>{html.escape(title)}</h2>
    <div class="meta">මුළු ගුරුවරු: {len(safe_df)} | දිනය: {printed_at}</div>
  </div>
  <table>
    <thead><tr><th>#</th>{headers_html}</tr></thead>
    <tbody>{body_rows}</tbody>
  </table>
  <div class="ftr">TOTAL TEACHERS: {len(safe_df)}</div>
</body>
</html>"""


def build_search_subject_print_html(subj_items: list[tuple[str, int]], title: str) -> str:
    total_cnt = sum(cnt for _, cnt in subj_items)
    rows_html = "\n".join(
        f"<tr><td>{i}</td><td>{html.escape(sub)}</td><td style='text-align:right;font-weight:700;'>{cnt}</td></tr>"
        for i, (sub, cnt) in enumerate(subj_items, start=1)
    )
    if not rows_html:
        rows_html = '<tr><td colspan="3">දත්ත නැත</td></tr>'
    printed_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)}</title>
  <style>
    @page {{ size: A4 portrait; margin: 12mm; }}
    body {{ font-family: "Noto Sans Sinhala", "Nirmala UI", Arial, sans-serif; color: #111827; margin: 0; padding: 10px; font-size: 12px; }}
    .hdr {{ border-bottom: 2px solid #1e3a8a; padding-bottom: 6px; margin-bottom: 12px; }}
    .hdr h2 {{ margin: 0; font-size: 16px; color: #1e3a8a; }}
    .hdr .meta {{ font-size: 10px; color: #4b5563; margin-top: 3px; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border: 1px solid #4b5563; padding: 6px 8px; }}
    th {{ background: #eff6ff; color: #1e3a8a; text-align: left; }}
    tr.tot td {{ background: #fefce8; font-weight: 700; font-size: 13px; }}
  </style>
</head>
<body>
  <div class="hdr">
    <h2>{html.escape(title)}</h2>
    <div class="meta">වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය | දිනය: {printed_at}</div>
  </div>
  <table>
    <thead>
      <tr>
        <th style="width:8%;">#</th>
        <th>පත්වීම් විෂය</th>
        <th style="width:22%;text-align:right;">ගුරු සංඛ්‍යාව</th>
      </tr>
    </thead>
    <tbody>
      {rows_html}
      <tr class="tot">
        <td colspan="2">TOTAL</td>
        <td style="text-align:right;">{total_cnt}</td>
      </tr>
    </tbody>
  </table>
</body>
</html>"""


def render_popup_print_button(label: str, doc_html: str, key: str, bg: str = "#1e3a8a"):
    payload = json.dumps(doc_html)
    components.html(
        f"""
        <button id="{html.escape(key)}"
          style="width:100%;padding:9px 12px;background:{bg};color:#fff;border:none;border-radius:7px;font-weight:700;cursor:pointer;font-size:13px;">
          {html.escape(label)}
        </button>
        <script>
        (function() {{
            const btn = document.getElementById({json.dumps(key)});
            if (!btn) return;
            btn.onclick = function() {{
                const htmlDoc = {payload};
                const win = window.open("", "_blank", "width=1050,height=760");
                if (!win) {{
                    alert("Popup blocker blocked print window. Please allow popups for this site.");
                    return;
                }}
                win.document.open();
                win.document.write(htmlDoc);
                win.document.close();
                win.focus();
                setTimeout(function() {{ win.print(); }}, 350);
            }};
        }})();
        </script>
        """,
        height=46,
    )


def _clean_unicode_spaces(val: str) -> str:
    txt = unicodedata.normalize("NFC", str(val or ""))
    txt = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", txt)
    txt = txt.replace("\u00a0", " ")
    txt = re.sub(r"\s+", " ", txt).strip()
    txt = re.sub(r"\s*/\s*", " / ", txt)
    txt = re.sub(r"\s*-\s*", " - ", txt)
    return txt


def normalize_school_label(val: str) -> str:
    txt = _clean_unicode_spaces(val)
    if not txt or txt.lower() in ("nan", "none", "null", "-", "නැත"):
        return "නැත"
    key_norm = txt.lower()
    for alias, canon in _SCHOOL_ALIAS_MAP.items():
        if key_norm == _clean_unicode_spaces(alias).lower():
            return _clean_unicode_spaces(canon) or "නැත"
    return txt


def normalize_census_no(val: str) -> str:
    txt = _clean_unicode_spaces(val)
    if not txt or txt.lower() in ("nan", "none", "null", "-", "නැත"):
        return ""
    if re.fullmatch(r"\d+\.0+", txt):
        txt = txt.split(".", 1)[0]
    txt = re.sub(r"[\s\-]+", "", txt).upper()
    return txt


def school_name_fallback_key(val: str) -> str:
    s = normalize_school_label(val)
    if s == "නැත":
        return ""
    return "NAME:" + re.sub(r"[\s\W_]+", "", s, flags=re.UNICODE).lower()


def build_census_lookup(
    df_schools: pd.DataFrame | None,
    df_teachers: pd.DataFrame | None,
    df_cadre: pd.DataFrame | None = None,
) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for df_src in (df_schools, df_cadre, df_teachers):
        if df_src is not None and not df_src.empty:
            for _, r in df_src.iterrows():
                s_key = school_name_fallback_key(r.get("School", ""))
                c_norm = normalize_census_no(r.get("Census_No", ""))
                if s_key and c_norm and s_key not in lookup:
                    lookup[s_key] = c_norm
    return lookup


def resolve_census_no_for_school(
    school_val: str,
    census_val: str,
    df_schools: pd.DataFrame | None = None,
    df_teachers: pd.DataFrame | None = None,
) -> str:
    c_norm = normalize_census_no(census_val)
    if c_norm:
        return c_norm
    s_key = school_name_fallback_key(school_val)
    if not s_key:
        return "නැත"
    lookup = build_census_lookup(
        df_schools if df_schools is not None else st.session_state.get("df_schools"),
        df_teachers if df_teachers is not None else st.session_state.get("df_teachers"),
        st.session_state.get("df_cadre"),
    )
    return lookup.get(s_key, "නැත")


def count_schools_from_teachers_census(df_in: pd.DataFrame) -> int:
    if df_in is None or df_in.empty or "Census_No" not in df_in.columns:
        return 0
    census_set = {
        normalize_census_no(v)
        for v in df_in["Census_No"].tolist()
        if normalize_census_no(v)
    }
    return len(census_set)


def _to_int_safe(val) -> int:
    txt = str(val or "").strip()
    if not txt or txt.lower() in ("nan", "none", "null", "-", "නැත"):
        return 0
    try:
        return int(float(txt))
    except Exception:
        return 0


def format_balance_status(approved: int, teachers: int) -> str:
    diff = int(approved) - int(teachers)
    if diff > 0:
        return f"ඌන ({diff})"
    if diff < 0:
        return f"අතිරික්ත ({abs(diff)})"
    return "සමානයි (0)"


def build_cadre_lookup(df_cadre: pd.DataFrame | None) -> dict[str, int]:
    lookup: dict[str, int] = {}
    if df_cadre is None or df_cadre.empty:
        return lookup
    for _, r in df_cadre.iterrows():
        cen = normalize_census_no(r.get("Census_No", ""))
        if cen:
            lookup[cen] = _to_int_safe(r.get("Approved_Cadre", 0))
    return lookup


def build_schools_catalog_df(
    df_teachers: pd.DataFrame,
    df_schools: pd.DataFrame | None = None,
    df_cadre: pd.DataFrame | None = None,
) -> pd.DataFrame:
    cadre_map = build_cadre_lookup(df_cadre)
    records: dict[str, dict] = {}

    def _register(cen_raw: str, div_raw: str, sch_raw: str, cadre_val: int | None = None):
        cen = normalize_census_no(cen_raw)
        if not cen:
            return
        sch = normalize_school_label(sch_raw)
        div = str(div_raw or "").strip()
        if cen not in records:
            records[cen] = {
                "Census_No": cen,
                "Division": div if div and div != "නැත" else "නැත",
                "School": sch if sch != "නැත" else "නැත",
                "Approved_Cadre": int(cadre_val if cadre_val is not None else cadre_map.get(cen, 0)),
            }
        else:
            if records[cen]["Division"] == "නැත" and div and div != "නැත":
                records[cen]["Division"] = div
            if records[cen]["School"] == "නැත" and sch and sch != "නැත":
                records[cen]["School"] = sch
            if cadre_val is not None:
                records[cen]["Approved_Cadre"] = int(cadre_val)

    if df_cadre is not None and not df_cadre.empty:
        for _, r in df_cadre.iterrows():
            _register(r.get("Census_No", ""), r.get("Division", ""), r.get("School", ""), _to_int_safe(r.get("Approved_Cadre", 0)))
    if df_schools is not None and not df_schools.empty:
        for _, r in df_schools.iterrows():
            _register(r.get("Census_No", ""), r.get("Division", ""), r.get("School", ""), None)
    if df_teachers is not None and not df_teachers.empty:
        for _, r in df_teachers.iterrows():
            _register(r.get("Census_No", ""), r.get("Division", ""), r.get("School", ""), None)

    if not records:
        return pd.DataFrame(columns=CADRE_COLS)
    out = pd.DataFrame(list(records.values()), columns=CADRE_COLS)
    return out.sort_values(by=["Census_No", "School"], kind="stable").reset_index(drop=True)


def build_school_summary_from_teachers(
    df_in: pd.DataFrame,
    df_cadre: pd.DataFrame | None = None,
) -> pd.DataFrame:
    cols = ["Census_No", "Division", "School", "Approved_Cadre", "Teachers_Count", "Balance_Status"]
    cadre_map = build_cadre_lookup(
        df_cadre if df_cadre is not None else st.session_state.get("df_cadre")
    )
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
        school_label = schools[0] if schools else "නැත"
        approved = int(cadre_map.get(cen_no, 0))
        teachers_cnt = int(len(grp))
        rows.append(
            {
                "Census_No": cen_no,
                "Division": ", ".join(divs) if divs else "නැත",
                "School": school_label,
                "Approved_Cadre": approved,
                "Teachers_Count": teachers_cnt,
                "Balance_Status": format_balance_status(approved, teachers_cnt),
            }
        )
    return pd.DataFrame(rows, columns=cols)


def deduplicate_school_options(schools: list[str]) -> list[str]:
    seen_keys = set()
    cleaned = []
    for raw in schools:
        lbl = normalize_school_label(raw)
        key = school_name_fallback_key(lbl)
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        cleaned.append(lbl)
    return ["නැත"] + sorted(cleaned)


def normalize_nic(nic_val: str) -> str:
    cleaned = re.sub(r"[\s\-'\"]+", "", str(nic_val or "")).rstrip(",").upper()
    if cleaned in _EMPTY_NIC_TOKENS:
        return ""
    return cleaned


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


def format_date_input_text(val) -> str:
    d = parse_date_safe(val)
    if d:
        return d.strftime("%Y-%m-%d")
    txt = str(val).strip() if val else ""
    return txt if txt else "නැත"


def calc_pension_date_from_birth_date(birth_val) -> str:
    bday = parse_date_safe(birth_val)
    if not bday:
        return ""
    return (bday + relativedelta(years=60)).strftime("%Y-%m-%d")


def is_future_date(d) -> bool:
    dt = d if isinstance(d, date) else parse_date_safe(d)
    return bool(dt and dt > date.today())


def calc_duration(d, allow_future_label: bool = True):
    dt = d if isinstance(d, date) else parse_date_safe(d)
    if not dt:
        return ""
    today = date.today()
    if dt > today:
        return "අනාගත දිනයකි (වැඩ භාරගන්නා දිනය)" if allow_future_label else "වලංගු නොවන දිනයකි"
    diff = relativedelta(today, dt)
    return f"වසර {diff.years}, මාස {diff.months}, දින {diff.days}"


def enrich_teachers_df(
    df_t: pd.DataFrame, df_schools: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, bool]:
    if df_t is None or df_t.empty:
        return pd.DataFrame(columns=TEACHER_COLS), False
    work = df_t.copy().reindex(columns=TEACHER_COLS, fill_value="").fillna("").astype(str)
    lookup = build_census_lookup(df_schools, work, st.session_state.get("df_cadre"))
    changed = False
    for idx, r in work.iterrows():
        sch_raw = str(r.get("School", ""))
        sch_norm = normalize_school_label(sch_raw)
        if sch_norm != sch_raw:
            work.at[idx, "School"] = sch_norm
            changed = True
        cen_raw = str(r.get("Census_No", "")).strip()
        cen_norm = normalize_census_no(cen_raw)
        if not cen_norm:
            s_key = school_name_fallback_key(sch_norm)
            cen_norm = lookup.get(s_key, "")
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
            dur = calc_duration(fd_d, allow_future_label=False)
            if str(r.get("Total_Service_Duration", "")).strip() != dur:
                work.at[idx, "Total_Service_Duration"] = dur
                changed = True
        sd_d = parse_date_safe(r.get("Present_School_Date", ""))
        if sd_d:
            dur = calc_duration(sd_d, allow_future_label=True)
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


def get_duplicate_nic_records(df_t: pd.DataFrame) -> pd.DataFrame:
    if df_t is None or df_t.empty or "NIC" not in df_t.columns:
        return pd.DataFrame(columns=["Sheet_Row", "_nic_norm"] + TEACHER_COLS)
    work = df_t.copy().reindex(columns=TEACHER_COLS, fill_value="").fillna("").astype(str)
    work = work.reset_index(drop=True)
    work["Sheet_Row"] = work.index + 2
    work["_nic_norm"] = work["NIC"].apply(normalize_nic)
    valid = work[work["_nic_norm"] != ""].copy()
    if valid.empty:
        return pd.DataFrame(columns=["Sheet_Row", "_nic_norm"] + TEACHER_COLS)
    dup_mask = valid.duplicated(subset=["_nic_norm"], keep=False)
    dups = valid[dup_mask].sort_values(by=["_nic_norm", "Sheet_Row"], kind="stable")
    return dups[["Sheet_Row", "_nic_norm"] + TEACHER_COLS]


def get_teacher_count_stats(df_in: pd.DataFrame) -> dict[str, int]:
    if df_in is None or df_in.empty:
        return {"total_rows": 0, "unique_nic": 0, "missing_nic": 0, "dup_nic_rows": 0, "schools": 0}
    nic_norms = [normalize_nic(v) for v in df_in["NIC"].tolist()] if "NIC" in df_in.columns else []
    valid_nics = [n for n in nic_norms if n]
    unique_nic = len(set(valid_nics))
    missing_nic = sum(1 for n in nic_norms if not n)
    dup_nic_rows = max(0, len(valid_nics) - unique_nic)
    return {
        "total_rows": int(len(df_in)),
        "unique_nic": int(unique_nic),
        "missing_nic": int(missing_nic),
        "dup_nic_rows": int(dup_nic_rows),
        "schools": int(count_schools_from_teachers_census(df_in)),
    }


def _df_fingerprint(df_in: pd.DataFrame | None) -> str:
    if df_in is None or df_in.empty:
        return "empty"
    h = hashlib.md5()
    h.update(str(df_in.shape).encode("utf-8"))
    raw_bytes = pd.util.hash_pandas_object(df_in.fillna("").astype(str), index=False).values.tobytes()
    h.update(raw_bytes)
    return h.hexdigest()


def invalidate_teacher_cache():
    st.session_state.pop("_teacher_cache", None)
    st.session_state.pop("_search_res_cache", None)


def get_cached_teacher_artifacts():
    df_t = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS))
    df_s = st.session_state.get("df_schools", pd.DataFrame(columns=["Division", "School", "Census_No"]))
    today_s = date.today().isoformat()
    fp = f"{today_s}|{_df_fingerprint(df_t)}|{_df_fingerprint(df_s)}"
    cached = st.session_state.get("_teacher_cache")
    if cached and cached.get("fp") == fp:
        return cached["clean_df"], cached["removed_dup_cnt"], cached["stats"], cached["dups_df"]
    clean_df, removed_dup_cnt = deduplicate_teachers_df(df_t)
    stats = get_teacher_count_stats(clean_df)
    dups_df = get_duplicate_nic_records(df_t)
    artifacts = {
        "fp": fp,
        "clean_df": clean_df,
        "removed_dup_cnt": removed_dup_cnt,
        "stats": stats,
        "dups_df": dups_df,
    }
    st.session_state["_teacher_cache"] = artifacts
    return clean_df, removed_dup_cnt, stats, dups_df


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


def save_cadre_df_to_sheet(df_cadre: pd.DataFrame, sh=None) -> pd.DataFrame:
    clean_c = df_cadre.copy().reindex(columns=CADRE_COLS, fill_value="").fillna("").astype(str)
    clean_c["Census_No"] = clean_c["Census_No"].apply(normalize_census_no)
    clean_c = clean_c[clean_c["Census_No"] != ""]
    clean_c["Division"] = clean_c["Division"].apply(lambda x: x.strip() or "නැත")
    clean_c["School"] = clean_c["School"].apply(normalize_school_label)
    clean_c["Approved_Cadre"] = clean_c["Approved_Cadre"].apply(_to_int_safe)
    clean_c = clean_c.drop_duplicates(subset=["Census_No"], keep="last").sort_values(by=["Census_No", "School"]).reset_index(drop=True)
    target_sh = sh or get_sheet()
    ws_c = ensure_ws(target_sh, CADRE_WS_NAME, CADRE_COLS, rows=max(300, len(clean_c) + 30))
    rows_out = [
        [str(r["Census_No"]), str(r["Division"]), str(r["School"]), int(r["Approved_Cadre"])]
        for _, r in clean_c.iterrows()
    ]
    ws_c.clear()
    ws_c.update("A1", [CADRE_COLS] + rows_out, value_input_option="USER_ENTERED")
    st.session_state["df_cadre"] = clean_c
    return clean_c


def sync_summary_sheet(df_teachers: pd.DataFrame, sh=None, df_cadre: pd.DataFrame | None = None) -> pd.DataFrame:
    clean_df, _ = deduplicate_teachers_df(df_teachers)
    cadre_df = df_cadre if df_cadre is not None else st.session_state.get("df_cadre")
    summary_df = build_school_summary_from_teachers(clean_df, df_cadre=cadre_df)
    stats = get_teacher_count_stats(clean_df)
    total_approved = int(summary_df["Approved_Cadre"].sum()) if not summary_df.empty else 0
    total_teachers = int(summary_df["Teachers_Count"].sum()) if not summary_df.empty else 0
    target_sh = sh or get_sheet()
    ws_sum = ensure_ws(target_sh, SUMMARY_WS_NAME, ["Metric", "Value", "Updated_At"], rows=max(200, len(summary_df) + 20))
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    kpi_rows = [
        ["Teachers_Total", stats["total_rows"], now_str],
        ["Approved_Cadre_Total", total_approved, now_str],
        ["Balance_Total", format_balance_status(total_approved, total_teachers), now_str],
        ["Teachers_Unique_NIC", stats["unique_nic"], now_str],
        ["Teachers_Missing_NIC", stats["missing_nic"], now_str],
        ["", "", ""],
        ["Census_No", "Division", "School", "Approved_Cadre", "Teachers_Count", "Balance_Status"],
    ]
    detail_rows = [
        [str(r["Census_No"]), str(r["Division"]), str(r["School"]), int(r["Approved_Cadre"]), int(r["Teachers_Count"]), str(r["Balance_Status"])]
        for _, r in summary_df.iterrows()
    ]
    total_row = ["TOTAL", "", "", total_approved, total_teachers, format_balance_status(total_approved, total_teachers)]
    ws_sum.clear()
    ws_sum.update("A1", kpi_rows + detail_rows + [total_row], value_input_option="USER_ENTERED")
    return summary_df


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

    ws_c = ensure_ws(sh, CADRE_WS_NAME, CADRE_COLS, rows=300)
    c_vals = ws_c.get_all_values()
    if len(c_vals) > 1:
        c_hdrs = [str(h).strip() for h in c_vals[0]]
        non_empty_c = [(list(r) + [""] * len(c_hdrs))[: len(c_hdrs)] for r in c_vals[1:] if any(str(x).strip() for x in r)]
        df_c = (
            pd.DataFrame(non_empty_c, columns=c_hdrs)
            .reindex(columns=CADRE_COLS, fill_value="")
            .fillna("")
            .astype(str)
            if non_empty_c
            else pd.DataFrame(columns=CADRE_COLS)
        )
        if not df_c.empty:
            df_c["Census_No"] = df_c["Census_No"].apply(normalize_census_no)
            df_c["School"] = df_c["School"].apply(normalize_school_label)
            df_c["Approved_Cadre"] = df_c["Approved_Cadre"].apply(_to_int_safe)
    else:
        df_c = pd.DataFrame(columns=CADRE_COLS)

    ws_t = ensure_ws(sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1500)
    t_vals = ws_t.get_all_values()
    changed = False
    if len(t_vals) > 1:
        raw_hdrs = [str(h).strip() for h in t_vals[0]]
        non_empty_rows = [(list(r) + [""] * len(raw_hdrs))[: len(raw_hdrs)] for r in t_vals[1:] if any(str(x).strip() for x in r)]
        if non_empty_rows:
            df_t, changed = enrich_teachers_df(pd.DataFrame(non_empty_rows, columns=raw_hdrs), df_s)
            if auto_sync_dob and (changed or force_sync):
                sync_pension_column_to_sheet(ws_t, df_t)
                sync_summary_sheet(df_t, sh=sh, df_cadre=df_c)
        else:
            df_t = pd.DataFrame(columns=TEACHER_COLS)
    else:
        df_t = pd.DataFrame(columns=TEACHER_COLS)

    ws_del = ensure_ws(sh, DELETED_WS_NAME, DELETED_COLS, rows=500)
    del_vals = ws_del.get_all_values()
    if len(del_vals) > 1:
        del_hdrs = [str(h).strip() for h in del_vals[0]]
        non_empty_del = [(list(r) + [""] * len(del_hdrs))[: len(del_hdrs)] for r in del_vals[1:] if any(str(x).strip() for x in r)]
        df_del = (
            pd.DataFrame(non_empty_del, columns=del_hdrs)
            .reindex(columns=DELETED_COLS, fill_value="")
            .fillna("")
            .astype(str)
            if non_empty_del
            else pd.DataFrame(columns=DELETED_COLS)
        )
    else:
        df_del = pd.DataFrame(columns=DELETED_COLS)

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
    return df_t, df_s, df_c, df_del, lists_dict, changed


def write_teachers_df_to_sheet(df_to_save: pd.DataFrame, sh=None):
    enriched_df, _ = enrich_teachers_df(df_to_save, st.session_state.get("df_schools"))
    target_sh = sh or get_sheet()
    ws_t = ensure_ws(target_sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1500)
    sheet_hdrs = [str(h).strip() for h in ws_t.row_values(1)] or TEACHER_COLS
    rows_out = [[str(r.get(h, "")).strip() for h in sheet_hdrs] for _, r in enriched_df.iterrows()]
    ws_t.clear()
    ws_t.update("A1", [sheet_hdrs] + rows_out, value_input_option="USER_ENTERED")
    st.session_state["df_teachers"] = enriched_df
    invalidate_teacher_cache()
    sync_summary_sheet(enriched_df, sh=target_sh, df_cadre=st.session_state.get("df_cadre"))
    return enriched_df


def write_deleted_df_to_sheet(df_del_save: pd.DataFrame, sh=None) -> pd.DataFrame:
    clean_del = df_del_save.copy().reindex(columns=DELETED_COLS, fill_value="").fillna("").astype(str).reset_index(drop=True)
    target_sh = sh or get_sheet()
    ws_del = ensure_ws(target_sh, DELETED_WS_NAME, DELETED_COLS, rows=max(500, len(clean_del) + 50))
    rows_out = [[str(r.get(c, "")).strip() for c in DELETED_COLS] for _, r in clean_del.iterrows()]
    ws_del.clear()
    ws_del.update("A1", [DELETED_COLS] + rows_out, value_input_option="USER_ENTERED")
    st.session_state["df_deleted"] = clean_del
    return clean_del


def append_deleted_record(record_row: pd.Series, sh=None):
    cur_del = st.session_state.get("df_deleted", pd.DataFrame(columns=DELETED_COLS)).copy().reindex(columns=DELETED_COLS, fill_value="")
    new_entry = {"Deleted_At": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    for c in TEACHER_COLS:
        new_entry[c] = str(record_row.get(c, "")).strip()
    updated_del = pd.concat([cur_del, pd.DataFrame([new_entry], columns=DELETED_COLS)], ignore_index=True)
    write_deleted_df_to_sheet(updated_del, sh=sh)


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
    ordered = [row_map.get(h, "") for h in sheet_hdrs] if sheet_hdrs else [row_map.get(c, "") for c in TEACHER_COLS]
    ws_t.append_row(ordered, value_input_option="USER_ENTERED")
    cur_df = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS))
    new_row_df = pd.DataFrame([row_map], columns=TEACHER_COLS)
    updated_df = pd.concat([cur_df, new_row_df], ignore_index=True)
    st.session_state["df_teachers"] = updated_df
    invalidate_teacher_cache()
    sync_summary_sheet(updated_df, sh=sh, df_cadre=st.session_state.get("df_cadre"))


def _match_teacher_index_in_raw(df_raw: pd.DataFrame, record_row: pd.Series) -> int | None:
    if df_raw is None or df_raw.empty:
        return None
    rec_nic = normalize_nic(record_row.get("NIC", ""))
    rec_name = str(record_row.get("Teacher_Name", "")).strip()
    rec_school = normalize_school_label(record_row.get("School", ""))
    rec_bday = str(record_row.get("Birth_Date", "")).strip()
    if rec_nic:
        nic_matches = df_raw.index[df_raw["NIC"].apply(normalize_nic) == rec_nic].tolist()
        if nic_matches:
            for idx in nic_matches:
                if str(df_raw.at[idx, "Teacher_Name"]).strip() == rec_name:
                    return int(idx)
            return int(nic_matches[-1])
    mask = (
        (df_raw["Teacher_Name"].astype(str).str.strip() == rec_name)
        & (df_raw["School"].apply(normalize_school_label) == rec_school)
        & (df_raw["Birth_Date"].astype(str).str.strip() == rec_bday)
    )
    matches = df_raw.index[mask].tolist()
    return int(matches[-1]) if matches else None


def update_teacher_record(target_row: pd.Series, updated_dict: dict):
    df_raw = st.session_state["df_teachers"].copy().reindex(columns=TEACHER_COLS, fill_value="").reset_index(drop=True)
    idx = _match_teacher_index_in_raw(df_raw, target_row)
    if idx is None:
        return False
    for col in TEACHER_COLS:
        if col in updated_dict:
            df_raw.at[idx, col] = updated_dict[col]
    write_teachers_df_to_sheet(df_raw)
    return True


def delete_teacher_record(target_row: pd.Series):
    df_raw = st.session_state["df_teachers"].copy().reindex(columns=TEACHER_COLS, fill_value="").reset_index(drop=True)
    idx = _match_teacher_index_in_raw(df_raw, target_row)
    if idx is None:
        return False
    deleted_series = df_raw.iloc[idx].copy()
    sh = get_sheet()
    append_deleted_record(deleted_series, sh=sh)
    df_raw = df_raw.drop(index=[idx]).reset_index(drop=True)
    write_teachers_df_to_sheet(df_raw, sh=sh)
    return True


def restore_deleted_records(indices_to_restore: list[int]) -> int:
    df_del = st.session_state.get("df_deleted", pd.DataFrame(columns=DELETED_COLS)).copy().reindex(columns=DELETED_COLS, fill_value="").reset_index(drop=True)
    valid_idxs = [i for i in indices_to_restore if 0 <= i < len(df_del)]
    if not valid_idxs:
        return 0
    restored_rows = df_del.iloc[valid_idxs][TEACHER_COLS].copy()
    restored_rows["Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    df_raw = st.session_state["df_teachers"].copy().reindex(columns=TEACHER_COLS, fill_value="").reset_index(drop=True)
    combined_teachers = pd.concat([df_raw, restored_rows], ignore_index=True)
    sh = get_sheet()
    write_teachers_df_to_sheet(combined_teachers, sh=sh)
    remaining_del = df_del.drop(index=valid_idxs).reset_index(drop=True)
    write_deleted_df_to_sheet(remaining_del, sh=sh)
    return len(valid_idxs)


def permanently_delete_archived_records(indices_to_purge: list[int]) -> int:
    df_del = st.session_state.get("df_deleted", pd.DataFrame(columns=DELETED_COLS)).copy().reindex(columns=DELETED_COLS, fill_value="").reset_index(drop=True)
    valid_idxs = [i for i in indices_to_purge if 0 <= i < len(df_del)]
    if not valid_idxs:
        return 0
    remaining_del = df_del.drop(index=valid_idxs).reset_index(drop=True)
    write_deleted_df_to_sheet(remaining_del)
    return len(valid_idxs)


def build_excel_download(df_out: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    safe_out = df_out.reindex(columns=[c for c in TEACHER_COLS if c != "Timestamp"], fill_value="")
    summary_out = build_school_summary_from_teachers(safe_out, df_cadre=st.session_state.get("df_cadre"))
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        safe_out.rename(columns=COL_LABELS_SI).to_excel(writer, index=False, sheet_name="Teachers")
        summary_out.to_excel(writer, index=False, sheet_name="Summary")
    return buf.getvalue()


def build_blank_a4_form_html(divisions: list[str], qualifications: list[str], transfers: list[str]) -> str:
    def _checks(items: list[str]) -> str:
        clean = [x for x in items if x and x != "නැත"]
        clean.append("නැත")
        return "".join(f'<span class="chk"><span class="box"></span>{x}</span>' for x in dict.fromkeys(clean))
    div_html = _checks(divisions)
    gen_html = _checks(["මයා", "මිය"])
    qual_html = _checks(qualifications)
    tr_html = _checks(transfers)
    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    @page {{ size: A4 portrait; margin: 10mm; }}
    body {{ font-family: "Noto Sans Sinhala", "Nirmala UI", Arial, sans-serif; color: #111827; margin: 0; padding: 12px; font-size: 12px; }}
    .hdr {{ text-align: center; border-bottom: 2px solid #1e3a8a; padding-bottom: 8px; margin-bottom: 12px; }}
    .hdr h2 {{ margin: 0; font-size: 17px; color: #1e3a8a; }}
    .hdr p {{ margin: 2px 0 0; font-size: 12px; color: #374151; }}
    table {{ width: 100%; border-collapse: collapse; }}
    td {{ border: 1px solid #4b5563; padding: 7px 8px; vertical-align: top; }}
    .lbl {{ font-weight: 700; width: 28%; background: #f8fafc; }}
    .chk {{ display: inline-flex; align-items: center; margin-right: 12px; margin-bottom: 4px; }}
    .box {{ display: inline-block; width: 12px; height: 12px; border: 1.4px solid #111827; margin-right: 5px; }}
    .date-boxes span {{ display: inline-block; width: 18px; height: 18px; border: 1px solid #111827; margin-right: 2px; text-align: center; font-size: 10px; line-height: 18px; color: #6b7280; }}
    .sep {{ margin: 0 5px; font-weight: 700; }}
    .line {{ border-bottom: 1px dotted #6b7280; height: 18px; }}
    .sig-row {{ margin-top: 26px; display: flex; justify-content: space-between; }}
    .sig {{ width: 45%; border-top: 1px solid #111827; text-align: center; padding-top: 4px; font-size: 11px; }}
  </style>
</head>
<body>
  <div class="hdr">
    <h2>වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය</h2>
    <p>ගුරු තොරතුරු ඇතුළත් කිරීමේ පෝරමය (Manual Entry - A4)</p>
  </div>
  <table>
    <tr><td class="lbl">කොට්ඨාසය *</td><td>{div_html}</td></tr>
    <tr><td class="lbl">පාසලේ නම *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">සංගණන අංකය</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">ගුරුභවතාගේ සම්පූර්ණ නම *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">ස්ත්‍රී / පුරුෂ භාවය</td><td>{gen_html}</td></tr>
    <tr><td class="lbl">ජාතික හැඳුනුම්පත් අංකය (NIC) *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">උපන් දිනය *</td><td class="date-boxes"><span>Y</span><span>Y</span><span>Y</span><span>Y</span><span class="sep">-</span><span>M</span><span>M</span><span class="sep">-</span><span>D</span><span>D</span></td></tr>
    <tr><td class="lbl">දුරකථන අංකය</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">පෞද්ගලික ලිපිනය</td><td><div class="line"></div><div class="line"></div></td></tr>
    <tr><td class="lbl">සුදුසුකම</td><td>{qual_html}</td></tr>
    <tr><td class="lbl">මාරුවීම් ඉල්ලුම්</td><td>{tr_html}</td></tr>
    <tr><td class="lbl">මුල් පත්වීම් දිනය</td><td class="date-boxes"><span>Y</span><span>Y</span><span>Y</span><span>Y</span><span class="sep">-</span><span>M</span><span>M</span><span class="sep">-</span><span>D</span><span>D</span></td></tr>
    <tr><td class="lbl">පාසලට පැමිණි දිනය</td><td class="date-boxes"><span>Y</span><span>Y</span><span>Y</span><span>Y</span><span class="sep">-</span><span>M</span><span>M</span><span class="sep">-</span><span>D</span><span>D</span></td></tr>
    <tr><td class="lbl">පත්වීම් විෂය *</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">වෙනත් විෂය 1 / 2 / 3</td><td><div class="line"></div></td></tr>
    <tr><td class="lbl">වෙනත් විස්තර</td><td><div class="line"></div><div class="line"></div></td></tr>
  </table>
  <div class="sig-row">
    <div class="sig">ගුරුභවතාගේ අත්සන / දිනය</div>
    <div class="sig">විදුහල්පති නිර්දේශය / අත්සන / නිල මුද්‍රාව</div>
  </div>
</body>
</html>"""


def inject_form_keyboard_nav():
    components.html(
        """
        <script>
        (function() {
            const doc = window.parent.document;
            if (doc.__wellawayaKeyNavBound) return;
            doc.__wellawayaKeyNavBound = true;
            function getFocusables(form) {
                const els = Array.from(form.querySelectorAll(
                    'input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled])'
                ));
                return els.filter(el => el.offsetParent !== null);
            }
            doc.addEventListener('keydown', function(e) {
                const target = e.target;
                if (!target) return;
                const form = target.closest('form[data-testid="stForm"]');
                if (!form) return;
                const isTextInput = target.tagName === 'INPUT' && (target.type === 'text' || target.type === 'search');
                const isSelect = target.tagName === 'SELECT';
                if (!isTextInput && !isSelect) return;
                let dir = 0;
                if (e.key === 'Enter' && !e.shiftKey) dir = 1;
                else if (isTextInput && e.key === 'ArrowDown') dir = 1;
                else if (isTextInput && e.key === 'ArrowUp') dir = -1;
                if (!dir) return;
                const focusables = getFocusables(form);
                const idx = focusables.indexOf(target);
                if (idx === -1) return;
                const next = focusables[idx + dir];
                if (next) {
                    e.preventDefault();
                    e.stopPropagation();
                    next.focus();
                    if (next.tagName === 'INPUT') next.select();
                }
            }, true);
        })();
        </script>
        """,
        height=0,
    )


def render_duplicate_nic_section(key_prefix: str = "dup"):
    st.subheader("⚠️ Duplicate NIC Records (වෙනම පෙන්වීම හා ID සකස් කිරීම)")
    df_raw = st.session_state["df_teachers"]
    _, _, _, dups_df = get_cached_teacher_artifacts()
    if dups_df.empty:
        st.success("✅ Duplicate NIC records කිසිවක් නැත! සියලුම IDs නිවැරදියි.")
        return
    unique_dup_ids = dups_df["_nic_norm"].nunique()
    st.warning(
        f"🚨 Duplicate NICs **{unique_dup_ids}** ක් සඳහා Records **{len(dups_df)}** ක් හමුවුණා. "
        "පහත වගුවේ **ජා.හැ. අංකය (NIC)** කෙළින්ම edit කරලා (හෝ අනවශ්‍ය row එක delete කරලා) Save කරන්න."
    )
    edit_cols = ["Sheet_Row", "NIC", "Teacher_Name", "School", "Census_No", "Division", "Birth_Date", "Appointment_Subject", "Phone"]
    labels_with_row = {**COL_LABELS_SI, "Sheet_Row": "Sheet Row #"}
    inv_labels = {v: k for k, v in labels_with_row.items()}
    view_edit = dups_df[edit_cols].copy().rename(columns=labels_with_row)
    edited_dups = st.data_editor(
        view_edit, use_container_width=True, hide_index=True, num_rows="delete", disabled=["Sheet Row #"], key=f"{key_prefix}_nic_editor"
    )
    if st.button("💾 Save Fixed NICs to Google Sheet", type="primary", use_container_width=True, key=f"{key_prefix}_save_btn"):
        edited_internal = edited_dups.rename(columns=inv_labels)
        orig_rows = [int(x) for x in dups_df["Sheet_Row"].tolist()]
        kept_rows = {int(x) for x in edited_internal["Sheet_Row"].tolist() if str(x).strip()}
        deleted_rows = set(orig_rows) - kept_rows
        full_df = df_raw.copy().reset_index(drop=True)
        full_df["_sheet_row"] = full_df.index + 2
        for _, er in edited_internal.iterrows():
            s_row = int(er["Sheet_Row"])
            mask = full_df["_sheet_row"] == s_row
            if mask.any():
                idx = full_df[mask].index[0]
                for col in edit_cols:
                    if col == "Sheet_Row":
                        continue
                    val = str(er.get(col, "")).strip()
                    if col == "NIC":
                        val = normalize_nic(val) or "නැත"
                    elif col == "School":
                        val = normalize_school_label(val)
                    elif col == "Census_No":
                        val = normalize_census_no(val) or "නැත"
                    full_df.at[idx, col] = val
        if deleted_rows:
            sh = get_sheet()
            for _, del_r in full_df[full_df["_sheet_row"].isin(deleted_rows)].iterrows():
                append_deleted_record(del_r, sh=sh)
            full_df = full_df[~full_df["_sheet_row"].isin(deleted_rows)].copy()
        full_df = full_df.drop(columns=["_sheet_row"]).reset_index(drop=True)
        write_teachers_df_to_sheet(full_df)
        st.success("✅ Duplicate NIC වෙනස්කම් Google Sheet එකට හා Summary sheet එකට Save වුණා!")
        st.rerun()


def render_approved_cadre_page():
    st.subheader("🏛️ Approved Cadre — කලාපයේ පාසල්වල අනුමත ගුරු සංඛ්‍යාව")
    df_teachers = st.session_state["df_teachers"]
    df_schools = st.session_state["df_schools"]
    df_cadre = st.session_state.get("df_cadre", pd.DataFrame(columns=CADRE_COLS))
    catalog_df = build_schools_catalog_df(df_teachers, df_schools=df_schools, df_cadre=df_cadre)
    if catalog_df.empty:
        st.info("පාසල් ලැයිස්තුව හමුවුණේ නැත. පහතින් අලුත් row එකක් එකතු කරන්න.")
        catalog_df = pd.DataFrame(columns=CADRE_COLS)
    st.caption("පහත වගුවේ Census_No, කොට්ඨාසය, පාසලේ නම සහ Approved_Cadre edit කරන්න; අනවශ්‍ය row එකක් select කර Delete කරන්න.")
    cadre_labels = {
        "Census_No": "සංගණන අංකය (Census_No)",
        "Division": "කොට්ඨාසය",
        "School": "පාසලේ නම",
        "Approved_Cadre": "අනුමත ගුරු සංඛ්‍යාව (Approved Cadre)",
    }
    inv_cadre_labels = {v: k for k, v in cadre_labels.items()}
    edited_cadre = st.data_editor(
        catalog_df.rename(columns=cadre_labels),
        use_container_width=True,
        hide_index=True,
        num_rows="dynamic",
        column_config={"අනුමත ගුරු සංඛ්‍යාව (Approved Cadre)": st.column_config.NumberColumn(min_value=0, max_value=500, step=1)},
        key="approved_cadre_editor",
    )
    if st.button("💾 Save Approved Cadre & Sync Summary Sheet", type="primary", use_container_width=True):
        raw_c = edited_cadre.rename(columns=inv_cadre_labels)
        sh = get_sheet()
        saved_c = save_cadre_df_to_sheet(raw_c, sh=sh)
        sync_summary_sheet(df_teachers, sh=sh, df_cadre=saved_c)
        st.success(f"✅ Approved Cadre ({len(saved_c)} පාසල්) Save වී Summary Sheet යාවත්කාලීන කළා!")
        st.rerun()


def render_deleted_records_page():
    st.subheader("🗑️ Deleted Records (මකා දැමූ ගුරු තොරතුරු — Restore / Permanent Delete)")
    df_del = st.session_state.get("df_deleted", pd.DataFrame(columns=DELETED_COLS)).copy().reindex(columns=DELETED_COLS, fill_value="").reset_index(drop=True)
    if df_del.empty:
        st.info("Deleted Records කිසිවක් නැත.")
        return
    st.caption(f"Google Sheet හි **{DELETED_WS_NAME}** tab එකේ Save වී ඇති records: **{len(df_del)}**")
    options_list = [f"{i + 1}. {r['Teacher_Name']} | NIC: {r['NIC']} | {r['School']} (Deleted: {r['Deleted_At']})" for i, r in df_del.iterrows()]
    selected_items = st.multiselect("Restore හෝ Permanently Delete කිරීමට Records තෝරන්න:", options=options_list, key="deleted_records_multiselect")
    selected_indices = [options_list.index(lbl) for lbl in selected_items]
    col_r, col_p, col_all = st.columns([2, 2, 1.5])
    with col_r:
        if st.button("♻️ Restore Selected to Teachers", type="primary", use_container_width=True, disabled=not selected_indices):
            cnt = restore_deleted_records(selected_indices)
            st.success(f"✅ Records {cnt} ක් නැවත Teachers list එකට Restore කළා!")
            st.rerun()
    with col_p:
        if st.button("❌ Permanently Delete Selected", type="secondary", use_container_width=True, disabled=not selected_indices):
            cnt = permanently_delete_archived_records(selected_indices)
            st.success(f"🗑️ Records {cnt} ක් සම්පූර්ණයෙන්ම Delete කළා!")
            st.rerun()
    with col_all:
        if st.button("🔥 Clear All Deleted", use_container_width=True):
            permanently_delete_archived_records(list(range(len(df_del))))
            st.success("🗑️ සියලුම Deleted Records මකා දැමුවා!")
            st.rerun()
    st.dataframe(df_del.rename(columns=COL_LABELS_SI), use_container_width=True, hide_index=True, height=450)


if "loaded" not in st.session_state:
    try:
        t_df, s_df, c_df, del_df, l_dict, _ = load_sheet_data(auto_sync_dob=True, force_sync=False)
        st.session_state["df_teachers"] = t_df
        st.session_state["df_schools"] = s_df
        st.session_state["df_cadre"] = c_df
        st.session_state["df_deleted"] = del_df
        st.session_state["lists_dict"] = l_dict
        st.session_state["auth_config"] = load_auth_config()
        invalidate_teacher_cache()
        st.session_state["loaded"] = True
    except Exception as e:
        st.error(f"Google Sheet සම්බන්ධ වීමේ දෝෂයක්: {e}")
        st.stop()

NAV_OPTIONS = [
    "📝 ඇතුළත් කිරීම",
    "🔍 සෙවීම (Search & Pension Year Range)",
    "⚠️ Duplicate NIC (Check & Fix)",
    "🏛️ Approved Cadre",
    "📋 නාමලේඛනය",
    "🗑️ Deleted Records",
    "📊 Summary Sheet",
    "🖨️ A4 Form Print",
]
if st.session_state.get("nav") not in NAV_OPTIONS:
    st.session_state["nav"] = NAV_OPTIONS[0]

st.session_state.setdefault("entry_nonce", 0)
st.session_state.setdefault("search_nonce", 0)
st.session_state.setdefault("search_edit_open", False)
st.session_state.setdefault("search_edit_seq", 0)
st.session_state.setdefault("search_filters", {
    "nic": "", "name": "", "schools": [], "subjs": [], "genders": [], "divs": [],
    "use_year_range": False, "year_from": 2026, "year_to": 2035, "ret_from": None, "ret_to": None,
})

lists_dict_sidebar = st.session_state["lists_dict"]
a4_html_sidebar = build_blank_a4_form_html(
    lists_dict_sidebar.get("Divisions", []),
    lists_dict_sidebar.get("Qualifications", []),
    lists_dict_sidebar.get("Transfer_Types", []),
)

_, _, sidebar_stats, sidebar_dups_df = get_cached_teacher_artifacts()
sidebar_dups_cnt = len(sidebar_dups_df)
sidebar_del_cnt = len(st.session_state.get("df_deleted", pd.DataFrame()))

with st.sidebar:
    st.markdown("### 🏫 කාර්යාල පද්ධතිය")
    st.caption(f"👤 User: **{st.session_state.get('auth_user', DEFAULT_AUTH_USER)}**")
    if st.button("🚪 Logout", use_container_width=True):
        st.session_state["authenticated"] = False
        st.rerun()
    render_password_reset_box(st.session_state.get("auth_config", load_auth_config()), key_prefix="sidebar")
    nav = st.radio("ප්‍රධාන මෙනුව", NAV_OPTIONS, key="nav")
    st.divider()
    st.caption(f"Sheet: **{SHEET_NAME}** → **{TEACHERS_WS_NAME}** / **{SUMMARY_WS_NAME}**")
    st.caption(f"👨‍🏫 Teachers Total: **{sidebar_stats['total_rows']}**")
    if sidebar_del_cnt > 0:
        st.caption(f"🗑️ Deleted Records: **{sidebar_del_cnt}**")
    if sidebar_dups_cnt > 0:
        st.warning(f"⚠️ Duplicate NIC Records: **{sidebar_dups_cnt}**")
    if st.button("🔄 Sync Pension & Summary Sheet", use_container_width=True):
        t_df, s_df, c_df, del_df, l_dict, _ = load_sheet_data(auto_sync_dob=True, force_sync=True)
        st.session_state["df_teachers"] = t_df
        st.session_state["df_schools"] = s_df
        st.session_state["df_cadre"] = c_df
        st.session_state["df_deleted"] = del_df
        st.session_state["lists_dict"] = l_dict
        invalidate_teacher_cache()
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


def hard_reset_entry_form():
    prefixes = (
        "div_", "sch_", "cen_", "name_", "gen_", "nic_", "bday_",
        "phone_", "addr_", "qual_", "tr_", "fdate_", "sdate_",
        "sub_", "subo_", "os1_", "os2_", "os3_", "odet_",
        "teacher_entry_form_",
    )
    for k in list(st.session_state.keys()):
        if k.startswith(prefixes):
            del st.session_state[k]
    st.session_state.pop("_entry_last_school", None)
    st.session_state["entry_nonce"] = st.session_state.get("entry_nonce", 0) + 1


def render_entry_form():
    st.subheader("📝 ගුරු තොරතුරු ඇතුළත් කිරීමේ පෝරමය")
    inject_form_keyboard_nav()
    nonce = st.session_state.get("entry_nonce", 0)
    lists_dict = st.session_state["lists_dict"]
    df_schools = st.session_state["df_schools"]
    df_teachers = st.session_state["df_teachers"]
    df_cadre = st.session_state.get("df_cadre")

    sch_from_sheet = df_schools["School"].tolist() if not df_schools.empty else []
    sch_from_teachers = df_teachers["School"].tolist() if not df_teachers.empty else []
    sch_from_cadre = df_cadre["School"].tolist() if df_cadre is not None and not df_cadre.empty else []
    school_opts = deduplicate_school_options(sch_from_sheet + sch_from_teachers + sch_from_cadre)
    census_lookup = build_census_lookup(df_schools, df_teachers, df_cadre)

    div_opts = ["නැත"] + [d for d in dict.fromkeys(lists_dict.get("Divisions", [])) if d and d != "නැත"]
    qual_opts = ["නැත"] + [q for q in dict.fromkeys(lists_dict.get("Qualifications", [])) if q and q != "නැත"]
    transfer_opts = ["නැත"] + [t for t in dict.fromkeys(lists_dict.get("Transfer_Types", [])) if t and t != "නැත"]
    subject_opts = ensure_none_first_subjects(lists_dict.get("Subjects", []))

    c_div, c_sch, c_cen = st.columns([1, 1.8, 1])
    with c_div:
        division = st.selectbox("කොට්ඨාසය *", options=div_opts, index=0, key=f"div_{nonce}")
    with c_sch:
        school = st.selectbox("පාසලේ නම *", options=school_opts, index=0, key=f"sch_{nonce}")

    auto_cen_val = census_lookup.get(school_name_fallback_key(school), "")
    cen_key = f"cen_{nonce}"
    last_sch_key = "_entry_last_school"
    if st.session_state.get(last_sch_key) != school:
        st.session_state[last_sch_key] = school
        st.session_state[cen_key] = auto_cen_val

    with c_cen:
        manual_cen = st.text_input("සංගණන අංකය (Census_No)", key=cen_key)

    with st.form(f"teacher_entry_form_{nonce}", clear_on_submit=False):
        c1, c2, c3 = st.columns(3)
        with c1:
            teacher_name = st.text_input("ගුරුභවතාගේ සම්පූර්ණ නම *", value="", key=f"name_{nonce}")
            gender = st.selectbox("ස්ත්‍රී / පුරුෂ භාවය", options=GENDER_OPTIONS, index=0, key=f"gen_{nonce}")
            nic = st.text_input("ජාතික හැඳුනුම්පත් අංකය (NIC) *", value="", key=f"nic_{nonce}")
            birth_date_txt = st.text_input("උපන් දිනය (YYYY-MM-DD) *", value="", key=f"bday_{nonce}")
            auto_pension = calc_pension_date_from_birth_date(birth_date_txt)
            st.markdown(f'<div class="pension-box">🗓️ විශ්‍රාම යන දිනය (60): {auto_pension or "නැත"}</div>', unsafe_allow_html=True)
        with c2:
            phone = st.text_input("දුරකථන අංකය", value="", key=f"phone_{nonce}")
            address = st.text_input("පෞද්ගලික ලිපිනය", value="", key=f"addr_{nonce}")
            qualification = st.selectbox("සුදුසුකම", options=qual_opts, index=0, key=f"qual_{nonce}")
            transfer_req = st.selectbox("මාරුවීම් ඉල්ලුම්", options=transfer_opts, index=0, key=f"tr_{nonce}")
        with c3:
            first_date_txt = st.text_input("මුල් පත්වීම් දිනය (YYYY-MM-DD)", value="", key=f"fdate_{nonce}")
            st.markdown(f'<div class="duration-box">⏳ කලාපයේ / මුළු සේවා කාලය: {calc_duration(first_date_txt, allow_future_label=False) or "නැත"}</div>', unsafe_allow_html=True)
            sch_date_txt = st.text_input("පාසලට පැමිණි දිනය (YYYY-MM-DD — අනාගත දිනයක් වුවද දැමිය හැක)", value="", key=f"sdate_{nonce}")
            sch_dur_txt = calc_duration(sch_date_txt, allow_future_label=True) or "නැත"
            sch_box_cls = "future-duration-box" if is_future_date(sch_date_txt) else "duration-box"
            st.markdown(f'<div class="{sch_box_cls}">⏳ පාසලේ සේවා කාලය: {sch_dur_txt}</div>', unsafe_allow_html=True)

        c4, c5 = st.columns(2)
        with c4:
            app_subject = st.selectbox("පත්වීම් විෂය *", options=subject_opts, index=0, key=f"sub_{nonce}")
            app_sub_other = st.text_input("වෙනත් ගුරුවරුන් හේතුව", value="", key=f"subo_{nonce}")
        with c5:
            os1 = st.selectbox("වෙනත් විෂය 1", options=subject_opts, index=0, key=f"os1_{nonce}")
            os2 = st.selectbox("වෙනත් විෂය 2", options=subject_opts, index=0, key=f"os2_{nonce}")
            os3 = st.selectbox("වෙනත් විෂය 3", options=subject_opts, index=0, key=f"os3_{nonce}")
            other_details = st.text_input("වෙනත් විස්තර", value="", key=f"odet_{nonce}")

        col_save, col_clear = st.columns([3, 1])
        with col_save:
            submitted = st.form_submit_button("💾 Save Teacher Record", type="primary", use_container_width=True)
        with col_clear:
            manual_clear = st.form_submit_button("🧹 Form Empty", use_container_width=True)

    if manual_clear:
        hard_reset_entry_form()
        st.rerun()

    if submitted:
        b_parsed = parse_date_safe(birth_date_txt)
        clean_school = normalize_school_label(school)
        clean_census = resolve_census_no_for_school(clean_school, manual_cen, df_schools, df_teachers)
        if not teacher_name.strip() or clean_school == "නැත" or division == "නැත" or app_subject == "නැත" or not b_parsed:
            st.warning("⚠️ කරුණාකර කොට්ඨාසය, පාසල, ගුරුභවතාගේ නම, පත්වීම් විෂය සහ වලංගු උපන් දිනය (YYYY-MM-DD) ඇතුළත් කරන්න.")
        else:
            b_str = b_parsed.strftime("%Y-%m-%d")
            pension_str = calc_pension_date_from_birth_date(b_parsed)
            row_dict = {
                "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "Division": division,
                "School": clean_school,
                "Census_No": clean_census,
                "Teacher_Name": teacher_name.strip(),
                "Gender": normalize_gender_option(gender),
                "NIC": normalize_nic(nic) or "නැත",
                "Birth_Date": b_str,
                "DOB": pension_str or "නැත",
                "Phone": phone.strip() or "නැත",
                "Address": address.strip() or "නැත",
                "Qualification": qualification,
                "First_Appointment_Date": format_date_input_text(first_date_txt),
                "Total_Service_Duration": calc_duration(first_date_txt, allow_future_label=False) or "නැත",
                "Present_School_Date": format_date_input_text(sch_date_txt),
                "School_Service_Duration": calc_duration(sch_date_txt, allow_future_label=True) or "නැත",
                "Appointment_Subject": app_subject,
                "Appointment_Subject_Other": app_sub_other.strip() or "නැත",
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
    st.subheader("📋 සියලුම ගුරු තොරතුරු (Census_No Auto Sync + Summary Update)")
    df_teachers = st.session_state["df_teachers"]
    if df_teachers.empty:
        st.info("දත්ත නැත.")
        return
    clean_df, _, _, _ = get_cached_teacher_artifacts()
    edit_df = clean_df[display_cols].copy()
    edited = st.data_editor(edit_df.rename(columns=COL_LABELS_SI), use_container_width=True, num_rows="dynamic", hide_index=True, key="teachers_editor")
    if st.button("💾 Save Changes to Google Sheet", type="primary", use_container_width=True):
        inv_map = {v: k for k, v in COL_LABELS_SI.items()}
        raw_edited = edited.rename(columns=inv_map)
        raw_edited["Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        write_teachers_df_to_sheet(raw_edited)
        st.success("✅ Teachers & Summary sheet යාවත්කාලීන කළා!")
    st.download_button(
        "📥 Download Full Excel (.xlsx - Teachers + Summary)",
        data=build_excel_download(clean_df),
        file_name="Wellawaya_Teachers_All.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )


def render_summary_page():
    st.subheader("📊 Summary Sheet — Approved Cadre vs Teachers Count")
    df_cadre = st.session_state.get("df_cadre", pd.DataFrame(columns=CADRE_COLS))
    clean_df, _, _, _ = get_cached_teacher_artifacts()
    summary_df = build_school_summary_from_teachers(clean_df, df_cadre=df_cadre)
    total_approved = int(summary_df["Approved_Cadre"].sum()) if not summary_df.empty else 0
    total_teachers = int(summary_df["Teachers_Count"].sum()) if not summary_df.empty else 0
    missing_census_cnt = int(clean_df["Census_No"].apply(lambda x: normalize_census_no(x) == "").sum())
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("🏛️ Approved Cadre Total", total_approved)
    m2.metric("👨‍🏫 Teachers Total", total_teachers)
    m3.metric("⚖️ Balance (Approved - Teachers)", format_balance_status(total_approved, total_teachers))
    m4.metric("⚠️ Census_No නැති Records", missing_census_cnt)
    if st.button("📤 Update Google Sheet 'Summary' Tab Now", type="primary", use_container_width=True):
        sync_summary_sheet(clean_df, df_cadre=df_cadre)
        st.success(f"✅ Summary sheet update වුණා! (Approved: {total_approved}, Teachers: {total_teachers})")
    summary_labels = {
        "Census_No": "සංගණන අංකය",
        "Division": "කොට්ඨාසය",
        "School": "පාසලේ නම",
        "Approved_Cadre": "අනුමත ගුරු සංඛ්‍යාව",
        "Teachers_Count": "සිටින ගුරු සංඛ්‍යාව",
        "Balance_Status": "අතිරික්ත / ඌන තත්ත්වය",
    }
    st.dataframe(summary_df.rename(columns=summary_labels), use_container_width=True, hide_index=True)
    total_balance_txt = format_balance_status(total_approved, total_teachers)
    st.markdown(
        f'<div class="total-banner">📌 TOTAL — අනුමත ගුරු එකතුව: {total_approved} | සිටින මුළු ගුරු සංඛ්‍යාව: {total_teachers} | තත්ත්වය: {total_balance_txt}</div>',
        unsafe_allow_html=True,
    )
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
            '<button onclick="window.parent.print()" style="width:100%;padding:10px 14px;background:#1e3a8a;color:#fff;border:none;border-radius:8px;font-weight:700;cursor:pointer;">🖨️ Print A4 Form (Ctrl+P)</button>',
            height=52,
        )
    with col_d:
        st.download_button("⬇️ Download A4 Blank Form (.html)", data=a4_html_sidebar.encode("utf-8"), file_name="Wellawaya_Teacher_Blank_Form_A4.html", mime="text/html", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)
    components.html(a4_html_sidebar, height=840, scrolling=True)


def reset_search_bar_and_filters(clear_search_bar_only: bool = False):
    st.session_state["search_nonce"] = st.session_state.get("search_nonce", 0) + 1
    st.session_state["search_edit_open"] = False
    st.session_state.pop("_search_res_cache", None)
    if clear_search_bar_only:
        cur = dict(st.session_state.get("search_filters", {}))
        cur["nic"] = ""
        cur["name"] = ""
        st.session_state["search_filters"] = cur
    else:
        st.session_state["search_filters"] = {
            "nic": "", "name": "", "schools": [], "subjs": [], "genders": [], "divs": [],
            "use_year_range": False, "year_from": 2026, "year_to": 2035, "ret_from": None, "ret_to": None,
        }


if nav == "📝 ඇතුළත් කිරීම":
    render_entry_form()

elif nav == "🔍 සෙවීම (Search & Pension Year Range)":
    st.subheader("🔍 Pension Year Range / Date Search (From Birth Date)")
    df_teachers = st.session_state["df_teachers"]
    lists_dict = st.session_state["lists_dict"]
    if df_teachers.empty:
        st.info("Google Sheet එකේ දත්ත නැත.")
    else:
        clean_df, removed_dup_cnt, base_stats, _ = get_cached_teacher_artifacts()
        sf = st.session_state["search_filters"]
        sn = st.session_state.get("search_nonce", 0)
        school_opts = [s for s in deduplicate_school_options(clean_df["School"].tolist()) if s != "නැත"]
        raw_subs = [str(x).strip() for x in clean_df["Appointment_Subject"].unique() if str(x).strip()]
        subj_unique = ensure_none_first_subjects(list(dict.fromkeys(raw_subs + [canonical_subject_label(x) for x in raw_subs])))
        gender_unique = sorted([x for x in clean_df["Gender"].unique() if str(x).strip()])

        with st.form(f"search_form_{sn}"):
            s1, s2, s3 = st.columns(3)
            with s1:
                f_nic = st.text_input("🆔 NIC", value=sf["nic"], key=f"search_nic_{sn}").strip()
            with s2:
                f_name = st.text_input("👤 නම", value=sf["name"], key=f"search_name_{sn}").strip()
            with s3:
                f_schools = st.multiselect("🏫 පාසල්", school_opts, default=[x for x in sf["schools"] if x in school_opts], key=f"search_sch_{sn}")
            s4, s5, s6 = st.columns([2.5, 1.25, 1.25])
            with s4:
                f_subjs = st.multiselect("📚 විෂය", subj_unique, default=[x for x in sf["subjs"] if x in subj_unique], key=f"search_sub_{sn}")
            with s5:
                f_genders = st.multiselect("⚧ Gender", gender_unique, default=[x for x in sf["genders"] if x in gender_unique], key=f"search_gen_{sn}")
            with s6:
                f_divs = st.multiselect("📍 කොට්ඨාස", lists_dict["Divisions"], default=[x for x in sf["divs"] if x in lists_dict["Divisions"]], key=f"search_div_{sn}")
            y1, y2, y3, y4, y5 = st.columns([1.3, 1.5, 1.5, 1.8, 1.8])
            with y1:
                f_use_yr = st.checkbox("Year Range Enable", value=bool(sf["use_year_range"]), key=f"search_uyr_{sn}")
            with y2:
                f_yr_from = st.number_input("Pension Year සිට", min_value=1990, max_value=2100, value=int(sf["year_from"]), step=1, key=f"search_yrf_{sn}")
            with y3:
                f_yr_to = st.number_input("Pension Year දක්වා", min_value=1990, max_value=2100, value=int(sf["year_to"]), step=1, key=f"search_yrt_{sn}")
            with y4:
                f_ret_from = st.date_input("Pension Date සිට", value=sf["ret_from"], min_value=date(1990, 1, 1), max_value=date(2100, 12, 31), key=f"search_rf_{sn}")
            with y5:
                f_ret_to = st.date_input("Pension Date දක්වා", value=sf["ret_to"], min_value=date(1990, 1, 1), max_value=date(2100, 12, 31), key=f"search_rt_{sn}")
            b1, b2, b3 = st.columns([2, 1, 1])
            with b1:
                apply_btn = st.form_submit_button("🔍 Search Apply", type="primary", use_container_width=True)
            with b2:
                clear_bar_btn = st.form_submit_button("🧹 Clear Search Bar", use_container_width=True)
            with b3:
                reset_btn = st.form_submit_button("♻️ Reset Filters", use_container_width=True)

        if apply_btn:
            st.session_state["search_filters"] = {
                "nic": f_nic, "name": f_name, "schools": f_schools, "subjs": f_subjs,
                "genders": f_genders, "divs": f_divs, "use_year_range": bool(f_use_yr),
                "year_from": int(f_yr_from), "year_to": int(f_yr_to),
                "ret_from": f_ret_from, "ret_to": f_ret_to,
            }
            st.session_state.pop("_search_res_cache", None)
            sf = st.session_state["search_filters"]
        elif clear_bar_btn:
            reset_search_bar_and_filters(clear_search_bar_only=True)
            st.rerun()
        elif reset_btn:
            reset_search_bar_and_filters(clear_search_bar_only=False)
            st.rerun()

        search_fp = hashlib.md5(
            json.dumps(
                {
                    "data": _df_fingerprint(clean_df), "nic": sf["nic"], "name": sf["name"],
                    "schools": sf["schools"], "subjs": sf["subjs"], "genders": sf["genders"],
                    "divs": sf["divs"], "use_year_range": bool(sf["use_year_range"]),
                    "year_from": int(sf["year_from"]), "year_to": int(sf["year_to"]),
                    "ret_from": str(sf.get("ret_from") or ""), "ret_to": str(sf.get("ret_to") or ""),
                },
                ensure_ascii=False, sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()

        cached_search = st.session_state.get("_search_res_cache")
        if cached_search and cached_search.get("fp") == search_fp:
            res_df = cached_search["res_df"]
            subj_items = cached_search["subj_items"]
            table_print_html = cached_search["table_print_html"]
            subj_print_html = cached_search["subj_print_html"]
            res_stats = cached_search["res_stats"]
        else:
            res_df = clean_df.copy()
            if sf["divs"]:
                res_df = res_df[res_df["Division"].astype(str).str.strip().isin(set(sf["divs"]))]
            if sf["schools"]:
                selected_keys = {school_name_fallback_key(x) for x in sf["schools"] if school_name_fallback_key(x)}
                res_df = res_df[res_df["School"].apply(lambda x: school_name_fallback_key(x) in selected_keys)]
            if sf["subjs"]:
                q_norms = {normalize_subject_text(x) for x in sf["subjs"]}
                q_canons = {canonical_subject_label(x) for x in sf["subjs"]}
                res_df = res_df[res_df["Appointment_Subject"].apply(lambda v: normalize_subject_text(v) in q_norms or canonical_subject_label(v) in q_canons)]
            if sf["genders"]:
                res_df = res_df[res_df["Gender"].astype(str).str.strip().isin(set(sf["genders"]))]
            if sf["nic"]:
                res_df = res_df[res_df["NIC"].apply(normalize_nic).str.contains(normalize_nic(sf["nic"]), na=False, regex=False)]
            if sf["name"]:
                res_df = res_df[res_df["Teacher_Name"].str.contains(sf["name"], case=False, na=False, regex=False)]
            if sf["use_year_range"]:
                yr_min = min(int(sf["year_from"]), int(sf["year_to"]))
                yr_max = max(int(sf["year_from"]), int(sf["year_to"]))
                def _in_yr_range(row) -> bool:
                    d_p = parse_date_safe(row.get("DOB", "")) or parse_date_safe(calc_pension_date_from_birth_date(row.get("Birth_Date", "")))
                    return d_p is not None and yr_min <= d_p.year <= yr_max
                res_df = res_df[res_df.apply(_in_yr_range, axis=1)]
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

            scope_label = ", ".join(sf["schools"]) if sf["schools"] else "මුළු කලාපය"
            subj_items = build_subject_count_list(res_df)
            table_print_html = build_search_table_print_html(res_df, display_cols, f"ගුරු තොරතුරු වාර්තාව - {scope_label} (A4 Landscape)")
            subj_print_html = build_search_subject_print_html(subj_items, f"පත්වීම් විෂය අනුව ගුරු සංඛ්‍යාව - {scope_label} (A4 Portrait)")
            res_stats = get_teacher_count_stats(res_df)
            st.session_state["_search_res_cache"] = {
                "fp": search_fp, "res_df": res_df, "subj_items": subj_items,
                "table_print_html": table_print_html, "subj_print_html": subj_print_html, "res_stats": res_stats,
            }

        scope_label = ", ".join(sf["schools"]) if sf["schools"] else "මුළු කලාපය"
        p1, p2, p3 = st.columns(3)
        with p1:
            render_popup_print_button("🖨️ Print Full Table (A4 Landscape)", table_print_html, key="print_search_table_land", bg="#1e3a8a")
        with p2:
            render_popup_print_button("🖨️ Print Subject Summary (A4 Portrait)", subj_print_html, key="print_search_subj_port", bg="#0f766e")
        with p3:
            st.download_button("⬇️ Download Table HTML (Landscape)", data=table_print_html.encode("utf-8"), file_name="Wellawaya_Search_Table_A4_Landscape.html", mime="text/html", use_container_width=True)

        st.markdown(
            f"""
            <div class="search-totals-row">
                <div class="search-total-card-sheet">
                    <div class="search-total-label">🏫 සම්පූර්ණ ගුරු Total (Sheet Total)</div>
                    <div class="search-total-num">{base_stats["total_rows"]}</div>
                    <div class="search-total-sub">Unique NIC: {base_stats["unique_nic"]} | Schools: {base_stats["schools"]}</div>
                </div>
                <div class="search-total-card-search">
                    <div class="search-total-label">🔍 Search ගුරු Total (Filtered Records)</div>
                    <div class="search-total-num">{res_stats["total_rows"]}</div>
                    <div class="search-total-sub">Missing NIC: {res_stats["missing_nic"]} | Scope: {html.escape(scope_label)}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.dataframe(res_df[display_cols].rename(columns=COL_LABELS_SI), use_container_width=True, hide_index=True, height=420)

        if not res_df.empty:
            res_reset = res_df.reset_index(drop=True)
            rec_options = [f"{i + 1}. {r['Teacher_Name']} | NIC: {r['NIC']} | {r['School']}" for i, r in res_reset.iterrows()]
            e_sel, e_btn, d_btn = st.columns([4, 1, 1])
            with e_sel:
                picked_label = st.selectbox("✏️ Record තෝරන්න (Edit / Delete)", options=rec_options, key=f"search_rec_picker_{sn}")
            picked_idx = rec_options.index(picked_label) if picked_label in rec_options else 0
            picked_row = res_reset.iloc[picked_idx]

            with e_btn:
                if st.button("✏️ Edit", use_container_width=True, key="search_open_edit_btn"):
                    st.session_state["search_edit_open"] = True
                    st.session_state["search_edit_target_nic"] = str(picked_row.get("NIC", ""))
                    st.session_state["search_edit_target_name"] = str(picked_row.get("Teacher_Name", ""))
                    st.session_state["search_edit_target_school"] = str(picked_row.get("School", ""))
                    st.session_state["search_edit_seq"] = st.session_state.get("search_edit_seq", 0) + 1
                    st.rerun()
            with d_btn:
                if st.button("🗑️ Delete", type="secondary", use_container_width=True, key="search_del_btn"):
                    if delete_teacher_record(picked_row):
                        st.session_state["search_edit_open"] = False
                        st.session_state.pop("_search_res_cache", None)
                        st.success("✅ Record Delete කර Deleted Records tab එකේ Save කළා!")
                        st.rerun()

            if st.session_state.get("search_edit_open"):
                target_nic = st.session_state.get("search_edit_target_nic", "")
                target_name = st.session_state.get("search_edit_target_name", "")
                target_school = st.session_state.get("search_edit_target_school", "")
                match_rows = res_reset[
                    (res_reset["NIC"].astype(str) == target_nic)
                    & (res_reset["Teacher_Name"].astype(str) == target_name)
                    & (res_reset["School"].astype(str) == target_school)
                ]
                if match_rows.empty:
                    match_rows = res_reset[(res_reset["NIC"].astype(str) == target_nic) & (res_reset["Teacher_Name"].astype(str) == target_name)]
                edit_rec = match_rows.iloc[0] if not match_rows.empty else picked_row
                ek = f"{st.session_state.get('search_edit_seq', 0)}_{normalize_nic(edit_rec.get('NIC', ''))}_{str(edit_rec.get('Teacher_Name', '')).strip()}"

                df_schools_s = st.session_state["df_schools"]
                raw_school_candidates = df_schools_s["School"].tolist() + clean_df["School"].tolist() + [str(edit_rec.get("School", "")).strip()]
                sch_opts_e = [s for s in deduplicate_school_options(raw_school_candidates) if s != "නැත"]
                cur_sch_raw = str(edit_rec.get("School", "")).strip()
                cur_sch = normalize_school_label(cur_sch_raw)
                cur_sch_key = school_name_fallback_key(cur_sch)
                matched_sch_idx = 0
                if cur_sch in sch_opts_e:
                    matched_sch_idx = sch_opts_e.index(cur_sch)
                elif cur_sch_key:
                    for i_s, s_opt in enumerate(sch_opts_e):
                        if school_name_fallback_key(s_opt) == cur_sch_key:
                            matched_sch_idx = i_s
                            cur_sch = s_opt
                            break
                if cur_sch and cur_sch != "නැත" and cur_sch not in sch_opts_e:
                    sch_opts_e = [cur_sch] + sch_opts_e
                    matched_sch_idx = 0

                div_opts_e = ["නැත"] + [d for d in dict.fromkeys(lists_dict.get("Divisions", [])) if d and d != "නැත"]
                qual_opts_e = ["නැත"] + [q for q in dict.fromkeys(lists_dict.get("Qualifications", [])) if q and q != "නැත"]
                tr_opts_e = ["නැත"] + [t for t in dict.fromkeys(lists_dict.get("Transfer_Types", [])) if t and t != "නැත"]
                sub_opts_e = ensure_none_first_subjects(lists_dict.get("Subjects", []))

                cur_div = str(edit_rec.get("Division", "නැත")).strip()
                cur_gen = normalize_gender_option(edit_rec.get("Gender", "නැත"))
                cur_qual = str(edit_rec.get("Qualification", "නැත")).strip()
                cur_tr = str(edit_rec.get("Transfer_Request", "නැත")).strip()
                cur_sub = str(edit_rec.get("Appointment_Subject", "නැත")).strip()
                cur_os1 = str(edit_rec.get("Other_Subject_1", "නැත")).strip()
                cur_os2 = str(edit_rec.get("Other_Subject_2", "නැත")).strip()
                cur_os3 = str(edit_rec.get("Other_Subject_3", "නැත")).strip()

                cur_bday_d = parse_date_safe(edit_rec.get("Birth_Date", ""))
                cur_fdate_d = parse_date_safe(edit_rec.get("First_Appointment_Date", ""))
                cur_sdate_d = parse_date_safe(edit_rec.get("Present_School_Date", ""))

                with st.form(f"search_edit_record_form_{ek}"):
                    st.markdown(f"#### ✏️ Edit Form — {edit_rec['Teacher_Name']} (NIC: {edit_rec['NIC']})")
                    ec1, ec2, ec3 = st.columns(3)
                    with ec1:
                        ed_div = st.selectbox("කොට්ඨාසය", options=div_opts_e, index=div_opts_e.index(cur_div) if cur_div in div_opts_e else 0, key=f"ed_div_{ek}")
                        ed_sch = st.selectbox("පාසලේ නම", options=sch_opts_e, index=matched_sch_idx, key=f"ed_sch_{ek}")
                        ed_cen = st.text_input("සංගණන අංකය", value=str(edit_rec.get("Census_No", "")), key=f"ed_cen_{ek}")
                        ed_name = st.text_input("ගුරුභවතාගේ නම", value=str(edit_rec.get("Teacher_Name", "")), key=f"ed_name_{ek}")
                        ed_gen = st.selectbox("ස්ත්‍රී/පුරුෂ", options=GENDER_OPTIONS, index=GENDER_OPTIONS.index(cur_gen) if cur_gen in GENDER_OPTIONS else 0, key=f"ed_gen_{ek}")
                        ed_nic = st.text_input("ජා.හැ. අංකය", value=str(edit_rec.get("NIC", "")), key=f"ed_nic_{ek}")
                    with ec2:
                        ed_bday_d = st.date_input("උපන් දිනය (Calendar)", value=cur_bday_d, min_value=date(1950, 1, 1), max_value=date.today(), key=f"ed_bday_{ek}")
                        preview_pension = calc_pension_date_from_birth_date(ed_bday_d) or str(edit_rec.get("DOB", ""))
                        st.markdown(f'<div class="pension-box">🗓️ විශ්‍රාම යන දිනය (60): {preview_pension or "නැත"}</div>', unsafe_allow_html=True)
                        ed_phone = st.text_input("දුරකථන අංකය", value=str(edit_rec.get("Phone", "")), key=f"ed_phone_{ek}")
                        ed_addr = st.text_input("ලිපිනය", value=str(edit_rec.get("Address", "")), key=f"ed_addr_{ek}")
                        ed_qual = st.selectbox("සුදුසුකම", options=qual_opts_e, index=qual_opts_e.index(cur_qual) if cur_qual in qual_opts_e else 0, key=f"ed_qual_{ek}")
                        ed_tr = st.selectbox("මාරුවීම් ඉල්ලුම්", options=tr_opts_e, index=tr_opts_e.index(cur_tr) if cur_tr in tr_opts_e else 0, key=f"ed_tr_{ek}")
                    with ec3:
                        ed_fdate_d = st.date_input("මුල් පත්වීම් දිනය (Calendar)", value=cur_fdate_d, min_value=date(1970, 1, 1), max_value=date(2100, 12, 31), key=f"ed_fdate_{ek}")
                        ed_sdate_d = st.date_input("පාසලට පැමිණි දිනය (Calendar — අනාගත දිනයක් වුවද දැමිය හැක)", value=cur_sdate_d, min_value=date(1970, 1, 1), max_value=date(2100, 12, 31), key=f"ed_sdate_{ek}")
                        ed_dur_txt = calc_duration(ed_sdate_d, allow_future_label=True) or "නැත"
                        ed_box_cls = "future-duration-box" if is_future_date(ed_sdate_d) else "duration-box"
                        st.markdown(f'<div class="{ed_box_cls}">⏳ පාසලේ සේවා කාලය: {ed_dur_txt}</div>', unsafe_allow_html=True)
                        ed_sub = st.selectbox("පත්වීම් විෂය", options=sub_opts_e, index=sub_opts_e.index(cur_sub) if cur_sub in sub_opts_e else 0, key=f"ed_sub_{ek}")
                        ed_subo = st.text_input("වෙනත් ගුරුවරුන් හේතුව", value=str(edit_rec.get("Appointment_Subject_Other", "")), key=f"ed_subo_{ek}")
                        ed_os1 = st.selectbox("වෙනත් විෂය 1", options=sub_opts_e, index=sub_opts_e.index(cur_os1) if cur_os1 in sub_opts_e else 0, key=f"ed_os1_{ek}")
                        ed_os2 = st.selectbox("වෙනත් විෂය 2", options=sub_opts_e, index=sub_opts_e.index(cur_os2) if cur_os2 in sub_opts_e else 0, key=f"ed_os2_{ek}")
                        ed_os3 = st.selectbox("වෙනත් විෂය 3", options=sub_opts_e, index=sub_opts_e.index(cur_os3) if cur_os3 in sub_opts_e else 0, key=f"ed_os3_{ek}")
                        ed_odet = st.text_input("වෙනත් විස්තර", value=str(edit_rec.get("Other_Details", "")), key=f"ed_odet_{ek}")

                    es1, es2 = st.columns([3, 1])
                    with es1:
                        save_edit = st.form_submit_button("💾 Save Edit", type="primary", use_container_width=True)
                    with es2:
                        cancel_edit = st.form_submit_button("✖ Close", use_container_width=True)

                if cancel_edit:
                    st.session_state["search_edit_open"] = False
                    st.rerun()
                if save_edit:
                    b_str = ed_bday_d.strftime("%Y-%m-%d") if ed_bday_d else str(edit_rec.get("Birth_Date", "")).strip()
                    f_str = ed_fdate_d.strftime("%Y-%m-%d") if ed_fdate_d else "නැත"
                    s_str = ed_sdate_d.strftime("%Y-%m-%d") if ed_sdate_d else "නැත"
                    chosen_sch = normalize_school_label(ed_sch) if ed_sch else cur_sch_raw
                    updated_dict = {
                        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Division": ed_div,
                        "School": chosen_sch,
                        "Census_No": resolve_census_no_for_school(chosen_sch, ed_cen, df_schools_s, clean_df),
                        "Teacher_Name": ed_name.strip(),
                        "Gender": normalize_gender_option(ed_gen),
                        "NIC": normalize_nic(ed_nic) or "නැත",
                        "Birth_Date": b_str,
                        "DOB": calc_pension_date_from_birth_date(ed_bday_d) or str(edit_rec.get("DOB", "")),
                        "Phone": ed_phone.strip() or "නැත",
                        "Address": ed_addr.strip() or "නැත",
                        "Qualification": ed_qual,
                        "First_Appointment_Date": f_str,
                        "Total_Service_Duration": calc_duration(ed_fdate_d, allow_future_label=False) or "නැත",
                        "Present_School_Date": s_str,
                        "School_Service_Duration": calc_duration(ed_sdate_d, allow_future_label=True) or "නැත",
                        "Appointment_Subject": ed_sub,
                        "Appointment_Subject_Other": ed_subo.strip() or "නැත",
                        "Other_Subject_1": ed_os1,
                        "Other_Subject_2": ed_os2,
                        "Other_Subject_3": ed_os3,
                        "Transfer_Request": ed_tr,
                        "Other_Details": ed_odet.strip() or "නැත",
                    }
                    if update_teacher_record(edit_rec, updated_dict):
                        st.session_state["search_edit_open"] = False
                        st.session_state.pop("_search_res_cache", None)
                        st.success("✅ Record Edit Save වුණා!")
                        st.rerun()

        list_title = f"📚 පත්වීම් විෂය අනුව ගුරු සංඛ්‍යාව ({scope_label})"
        st.markdown(f"#### {list_title}")
        if not subj_items:
            st.info("පෙන්වීමට දත්ත නැත.")
        else:
            lines_html = "<br>".join(f"• {html.escape(sub)} - <b>{cnt}</b>" for sub, cnt in subj_items)
            total_subj_teachers = sum(cnt for _, cnt in subj_items)
            st.markdown(f'<div class="subject-list-box">{lines_html}<hr style="margin:8px 0;"><b>TOTAL - {total_subj_teachers}</b></div>', unsafe_allow_html=True)

        st.markdown(
            f'<div class="total-banner">📊 Search ගුරුවරු: {res_stats["total_rows"]} / Sheet Total: {base_stats["total_rows"]} | 🆔 Missing NIC: {res_stats["missing_nic"]}</div>',
            unsafe_allow_html=True,
        )
        if removed_dup_cnt > 0:
            st.warning(f"⚠️ Duplicate valid NIC rows ({removed_dup_cnt}) merge කර පෙන්වා ඇත. පහතින් ID හදන්න:")
            with st.expander("🛠️ Duplicate NIC Records පෙන්වන්න / ID සකසන්න", expanded=True):
                render_duplicate_nic_section(key_prefix="search_dup")
        st.download_button(
            "📥 Download Excel (.xlsx - Teachers + Summary)",
            data=build_excel_download(res_df),
            file_name="Wellawaya_Teachers_Search.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

elif nav == "⚠️ Duplicate NIC (Check & Fix)":
    render_duplicate_nic_section(key_prefix="tab_dup")

elif nav == "🏛️ Approved Cadre":
    render_approved_cadre_page()

elif nav == "📋 නාමලේඛනය":
    render_list_editor()

elif nav == "🗑️ Deleted Records":
    render_deleted_records_page()

elif nav == "📊 Summary Sheet":
    render_summary_page()

elif nav == "🖨️ A4 Form Print":
    render_print_a4_page()
