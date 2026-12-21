import html
import io
import re
from datetime import date, datetime, timedelta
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
        .retirement-box {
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
            background: #f0fdf4;
            border-left: 4px solid #16a34a;
            padding: 8px 12px;
            border-radius: 5px;
            font-weight: 600;
            color: #15803d;
            margin-top: 26px;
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
    "Retirement_Date",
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
    "Retirement_Date": "විශ්‍රාම යන දිනය",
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

# =========================================================
# Exact Subject Order (DO NOT CHANGE)
# =========================================================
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
    "ප්‍රාථමික ඉංග්‍රීසි": "ප්‍රාථමික ඉංග්‍රීසි ගුරු",
    "විද්‍යාව": "විද්‍යාව ගුරු",
    "ගණිතය": "ගණිතය ගුරු",
    "සිංහල": "සිංහල භාෂාව හා සාහිත්‍යය ගුරු",
    "දෙමළ": "දෙමළ භාෂාව හා සාහිත්‍යය ගුරු",
    "ඉංග්‍රීසි": "ඉංග්‍රීසි භාෂාව ගුරු",
    "ඉතිහාසය": "ඉතිහාසය ගුරු",
    "බුද්ධ ධර්මය": "බුද්ධ ධර්මය ගුරු",
    "ඉස්ලාම්": "ඉස්ලාම් ගුරු",
    "ව්‍යාපාර හා ගිණුම්කරණය": "ව්‍යාපාර හා ගිණුම්කරණය ගුරු",
    "ව්‍යාපාර හා ගිණුම්": "ව්‍යාපාර හා ගිණුම්කරණය ගුරු",
    "කොරියන්": "කොරියන් ගුරු",
    "දෙවන බස සිංහල": "දෙවන බස සිංහල ගුරු",
    "පෙරදිග සංගීතය": "සංගීතය(පෙරදිග) ගුරු",
    "චිත්‍ර": "චිත්‍ර ගුරු",
    "නර්තනය": "නැටුම් (දේශීය) ගුරු",
    "නාට්‍ය හා රංග කලාව": "නාට්‍ය හා රංග කලාව (සි/දෙ/ඉ)ගුරු",
    "නට්‍ය හා රංග කලාව": "නාට්‍ය හා රංග කලාව (සි/දෙ/ඉ)ගුරු",
    "තොරතුරු හා සන්නිවේදන තාක්ෂණය": "තොරතුරු හා සන්නිවේදන තාක්ෂණය ගුරු",
    "කෘෂි හා ආහාර තාක්ෂණය": "කෘෂි හා ආහාර තාක්ෂණය ගුරු",
    "ගෘහ ආර්ථික විද්‍යාව": "ගෘහ ආර්ථික විද්‍යාව ගුරු",
    "සෞඛ්‍ය හා ශාරීරික අධ්‍යනය": "සෞඛ්‍ය හා ශාරීරික අධ්‍යාපනය ගුරු",
    "රසායන විද්‍යාව": "රසායන විද්‍යාව ගුරු",
    "භෞතික විද්‍යාව": "භෞතික විද්‍යාව ගුරු",
    "ජීව විද්‍යාව": "ජීව විද්‍යාව ගුරු",
    "කෘෂි විද්‍යාව": "කෘෂි විද්‍යාව ගුරු",
    "සංයුක්ත ගණිතය": "සංයුක්ත ගණිතය ගුරු",
    "තාක්ෂණවේදය සඳහා විද්‍යාව": "තාක්ෂණවේදය සඳහා විද්‍යාව ගුරු",
    "ගිණුම්කරණය": "ගිණුම්කරණය ගුරු",
    "ව්‍යාපාර අධ්‍යයනය": "ව්‍යාපාර අධ්‍යනය ගුරු",
    "ව්‍යාපාර අධ්‍යනය": "ව්‍යාපාර අධ්‍යනය ගුරු",
    "ආර්ථික විද්‍යාව": "ආර්ථික විද්‍යාව ගුරු",
    "දේශපාලන විද්‍යාව": "දේශපාලන විද්‍යාව ගුරු",
    "බෞද්ධ ශ්ෂ්ඨිචාරය": "බෞද්ධ ශිෂ්ටාචාරය ගුරු",
    "අභ්‍යන්තර නිර්මාණකරණය": "අභ්‍යන්තර නිර්මාණකරණය ගුරු",
    "වැ.බ විදුහල්පති": "වැඩබලන විදුහල්පති",
    "නි.විදුහල්පති": "*නියෝජ්‍ය විදුහල්පති",
    "නියෝජ්‍ය විදුහල්පති": "*නියෝජ්‍ය විදුහල්පති",
    "විදුහල්පති": "*විදුහල්පති",
}

DEFAULT_LISTS = {
    "Divisions": ["වැල්ලවාය", "බුත්තල"],
    "Subjects": list(SUBJECT_ORDER_LIST),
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


def normalize_subject_text(val: str) -> str:
    txt = re.sub(r"\s+", " ", str(val or "").strip())
    txt = re.sub(r"\s*,\s*", ",", txt)
    return txt.lower()


def canonical_subject_label(sub_name: str) -> str:
    raw = re.sub(r"\s+", " ", str(sub_name or "").strip())
    if not raw or raw == "සඳහන් කර නැත":
        return "සඳහන් කර නැත"
    if raw in _EXACT_OR_ALIAS_MAP:
        return _EXACT_OR_ALIAS_MAP[raw]
    norm = normalize_subject_text(raw)
    for k, v in _EXACT_OR_ALIAS_MAP.items():
        if normalize_subject_text(k) == norm:
            return v
    stripped = re.sub(r"\s*(ගුරුවරුන්|ගුරුවරු|ගුරු)$", "", raw).strip()
    if stripped in _EXACT_OR_ALIAS_MAP:
        return _EXACT_OR_ALIAS_MAP[stripped]
    return raw


def subject_rank(sub_name: str) -> tuple[int, str]:
    raw = re.sub(r"\s+", " ", str(sub_name or "").strip())
    if not raw or raw == "සඳහන් කර නැත":
        return (EMPTY_SUBJECT_RANK, raw)

    canon = canonical_subject_label(raw)
    if canon in SUBJECT_ORDER_LIST:
        return (SUBJECT_ORDER_LIST.index(canon), raw)

    if raw in SUBJECT_ORDER_LIST:
        return (SUBJECT_ORDER_LIST.index(raw), raw)

    return (UNLISTED_AFTER_PRINCIPAL_RANK, raw)


def sort_subjects_by_custom_order(subjects: list[str]) -> list[str]:
    return sorted(subjects, key=subject_rank)


def normalize_school_label(val: str) -> str:
    txt = str(val or "").strip()
    if not txt or txt.lower() in ("nan", "none", "null", "-"):
        return "පාසල සඳහන් කර නැත"
    return txt


def normalize_nic(nic_val: str) -> str:
    return re.sub(r"[\s\-]+", "", str(nic_val or "")).upper()


def parse_date_safe(val: str):
    txt = str(val or "").strip()
    if not txt:
        return None
    try:
        return pd.to_datetime(txt).date()
    except Exception:
        return None


def parse_dob_from_nic(nic_val: str) -> date | None:
    """Extract DOB from Sri Lankan 9-digit (YYDDD...V/X) or 12-digit (YYYYDDD...) NIC."""
    s = normalize_nic(nic_val)
    if not s:
        return None

    m12 = re.match(r"^(\d{4})(\d{3})\d{5}$", s)
    m9 = re.match(r"^(\d{2})(\d{3})\d{3}[VX]$", s)

    if m12:
        year = int(m12.group(1))
        days = int(m12.group(2))
        is_leap = (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)
    elif m9:
        yy = int(m9.group(1))
        year = 1900 + yy
        days = int(m9.group(2))
        is_leap = (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)
    else:
        return None

    if days > 500:
        days -= 500

    max_days = 366 if is_leap else 365
    if days < 1 or days > max_days:
        return None

    if not is_leap and days > 59:
        days -= 1

    try:
        return date(year, 1, 1) + timedelta(days=days - 1)
    except Exception:
        return None


def calc_retirement_date(dob_val=None, nic_val: str = "") -> str:
    d = dob_val if isinstance(dob_val, date) else parse_date_safe(dob_val)
    if not d and nic_val:
        d = parse_dob_from_nic(nic_val)
    if not d:
        return ""
    ret_d = d + relativedelta(years=60)
    return ret_d.strftime("%Y-%m-%d")


def calc_duration(d):
    if not d:
        return ""
    dt = d if isinstance(d, date) else parse_date_safe(d)
    if not dt:
        return ""
    today = date.today()
    if dt > today:
        return "වලංගු නොවන දිනයකි"
    diff = relativedelta(today, dt)
    return f"වසර {diff.years}, මාස {diff.months}, දින {diff.days}"


def calc_service_years_float(d) -> float | None:
    if not d:
        return None
    dt = d if isinstance(d, date) else parse_date_safe(d)
    if not dt:
        return None
    today = date.today()
    if dt > today:
        return None
    diff = relativedelta(today, dt)
    return diff.years + diff.months / 12.0 + diff.days / 365.25


def enrich_teachers_df(df_t: pd.DataFrame) -> pd.DataFrame:
    """Auto-calculate DOB (if missing from NIC), Retirement_Date, Total_Service_Duration, and School_Service_Duration."""
    if df_t is None or df_t.empty:
        return pd.DataFrame(columns=TEACHER_COLS)
    work = df_t.copy()
    work = work.reindex(columns=TEACHER_COLS, fill_value="").fillna("").astype(str)

    for idx, r in work.iterrows():
        nic_s = str(r.get("NIC", "")).strip()
        dob_d = parse_date_safe(r.get("DOB", ""))
        if not dob_d and nic_s:
            nic_dob = parse_dob_from_nic(nic_s)
            if nic_dob:
                dob_d = nic_dob
                work.at[idx, "DOB"] = nic_dob.strftime("%Y-%m-%d")

        ret_s = calc_retirement_date(dob_d, nic_s)
        if ret_s:
            work.at[idx, "Retirement_Date"] = ret_s

        fd_d = parse_date_safe(r.get("First_Appointment_Date", ""))
        if fd_d:
            work.at[idx, "Total_Service_Duration"] = calc_duration(fd_d)
        sd_d = parse_date_safe(r.get("Present_School_Date", ""))
        if sd_d:
            work.at[idx, "School_Service_Duration"] = calc_duration(sd_d)
    return work


def deduplicate_teachers_df(df_t: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Keep all rows without NIC; only deduplicate non-empty NICs."""
    if df_t is None or df_t.empty:
        return pd.DataFrame(columns=TEACHER_COLS), 0
    work = enrich_teachers_df(df_t)
    work["_nic_norm"] = work["NIC"].apply(normalize_nic)
    non_empty = work[work["_nic_norm"] != ""]
    empty = work[work["_nic_norm"] == ""]
    before_cnt = len(non_empty)
    dedup_non_empty = non_empty.drop_duplicates(subset=["_nic_norm"], keep="last")
    removed_cnt = before_cnt - len(dedup_non_empty)
    combined = pd.concat([dedup_non_empty, empty], ignore_index=True).drop(columns=["_nic_norm"])
    return combined, removed_cnt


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
        non_empty_rows = [
            (list(r) + [""] * len(raw_hdrs))[: len(raw_hdrs)]
            for r in t_vals[1:]
            if any(str(x).strip() for x in r)
        ]
        if non_empty_rows:
            df_t = pd.DataFrame(non_empty_rows, columns=raw_hdrs)
            df_t = enrich_teachers_df(df_t)
        else:
            df_t = pd.DataFrame(columns=TEACHER_COLS)
    else:
        df_t = pd.DataFrame(columns=TEACHER_COLS)

    ws_s = ensure_ws(sh, "Schools", ["Division", "School", "Census_No"], rows=300)
    s_vals = ws_s.get_all_values()
    if len(s_vals) > 1:
        s_hdrs = [str(h).strip() for h in s_vals[0]]
        non_empty_s = [
            (list(r) + [""] * len(s_hdrs))[: len(s_hdrs)]
            for r in s_vals[1:]
            if any(str(x).strip() for x in r)
        ]
        df_s = pd.DataFrame(non_empty_s, columns=s_hdrs).reindex(columns=["Division", "School", "Census_No"], fill_value="").fillna("").astype(str) if non_empty_s else pd.DataFrame(columns=["Division", "School", "Census_No"])
    else:
        df_s = pd.DataFrame(columns=["Division", "School", "Census_No"])

    ws_l = ensure_ws(sh, "Lists", ["Divisions", "Subjects", "Qualifications", "Transfer_Types"], rows=250)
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

    merged_subs = list(dict.fromkeys(SUBJECT_ORDER_LIST + lists_dict["Subjects"]))
    lists_dict["Subjects"] = sort_subjects_by_custom_order(merged_subs)

    return df_t, df_s, lists_dict


def save_lists(lists_dict, update_session=True):
    sh = get_sheet()
    ws_l = ensure_ws(sh, "Lists", ["Divisions", "Subjects", "Qualifications", "Transfer_Types"], rows=250)
    lists_dict["Subjects"] = sort_subjects_by_custom_order(lists_dict["Subjects"])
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
    df_clean, _ = deduplicate_teachers_df(df_t)
    rows = [TEACHER_COLS] + df_clean.values.tolist()
    ws_t.clear()
    ws_t.update("A1", rows, value_input_option="USER_ENTERED")
    st.session_state["df_teachers"] = df_clean.copy()


def append_teacher_row(row_dict: dict):
    sh = get_sheet()
    ws_t = ensure_ws(sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1000)
    enriched = enrich_teachers_df(pd.DataFrame([row_dict])).iloc[0].to_dict()
    ordered = [str(enriched.get(c, "")).strip() for c in TEACHER_COLS]
    ws_t.append_row(ordered, value_input_option="USER_ENTERED")
    cur_df = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS))
    st.session_state["df_teachers"] = pd.concat(
        [cur_df, pd.DataFrame([ordered], columns=TEACHER_COLS)], ignore_index=True
    )


def update_teacher_by_nic(original_nic_norm: str, updated_row: dict) -> bool:
    cur_df = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS)).copy()
    if cur_df.empty:
        return False
    mask = cur_df["NIC"].apply(normalize_nic) == original_nic_norm
    if not mask.any():
        return False
    enriched = enrich_teachers_df(pd.DataFrame([updated_row])).iloc[0].to_dict()
    for col in TEACHER_COLS:
        if col == "Timestamp":
            continue
        cur_df.loc[mask, col] = str(enriched.get(col, "")).strip()
    save_teachers(cur_df)
    return True


def delete_teacher_by_nic(nic_norm: str) -> bool:
    cur_df = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS)).copy()
    if cur_df.empty:
        return False
    mask = cur_df["NIC"].apply(normalize_nic) != nic_norm
    if mask.all():
        return False
    save_teachers(cur_df[mask].reset_index(drop=True))
    return True


def save_schools(df_s: pd.DataFrame):
    sh = get_sheet()
    ws_s = ensure_ws(sh, "Schools", ["Division", "School", "Census_No"], rows=300)
    df_clean = df_s.reindex(columns=["Division", "School", "Census_No"], fill_value="").fillna("").astype(str)
    rows = [["Division", "School", "Census_No"]] + df_clean.values.tolist()
    ws_s.clear()
    ws_s.update("A1", rows, value_input_option="USER_ENTERED")
    st.session_state["df_schools"] = df_clean.copy()


def sort_df_by_school_and_subject(df_in: pd.DataFrame) -> pd.DataFrame:
    if df_in is None or df_in.empty:
        return enrich_teachers_df(df_in)
    work = enrich_teachers_df(df_in)
    work["_sch_grp"] = work["School"].apply(normalize_school_label)
    work["_sch_is_missing"] = (work["_sch_grp"] == "පාසල සඳහන් කර නැත").astype(int)
    work["_sub_r"] = work["Appointment_Subject"].apply(lambda x: subject_rank(x)[0])
    work["_name_k"] = work["Teacher_Name"].astype(str).str.strip()
    work = work.sort_values(
        by=["_sch_is_missing", "_sch_grp", "_sub_r", "_name_k"],
        kind="stable",
    )
    return work.drop(columns=["_sch_is_missing", "_name_k"])


def get_ordered_subject_counts(series: pd.Series) -> list[tuple[str, int]]:
    cleaned = series.astype(str).str.strip().replace("", "සඳහන් කර නැත")
    vc = cleaned.value_counts().to_dict()
    ordered_keys = sort_subjects_by_custom_order(list(vc.keys()))
    return [(k, int(vc[k])) for k in ordered_keys]


def build_school_wise_print_html(
    df_view: pd.DataFrame,
    cols: list[str],
    paper_size: str = "A4 landscape",
    font_px: float = 9.0,
    title_suffix: str = "School-wise Report",
    filter_note: str = "",
) -> str:
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    df_sorted = sort_df_by_school_and_subject(df_view)

    th = "".join(f"<th>{html.escape(COL_LABELS_SI.get(c, str(c)))}</th>" for c in cols)
    sections_html = []

    for school_name, grp in df_sorted.groupby("_sch_grp", sort=False):
        div_val = ", ".join(sorted({str(x).strip() for x in grp["Division"] if str(x).strip()}))
        cen_val = ", ".join(sorted({str(x).strip() for x in grp["Census_No"] if str(x).strip()}))
        cen_display = cen_val if cen_val else "-"

        ordered_counts = get_ordered_subject_counts(grp["Appointment_Subject"])
        subj_summary = " | ".join(f"{html.escape(k)}: <b>{v}</b>" for k, v in ordered_counts)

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
                        <span class="school-title">🏫 {html.escape(school_name)}</span>
                        <span class="meta"> | කොට්ඨාසය: {html.escape(div_val or 'සියල්ල')} | සංගණන: {html.escape(cen_display)} | මුළු ගුරුවරු: <b>{len(grp)}</b></span>
                    </div>
                    <div class="subj-totals"><b>විෂය Total (විෂය පිළිවෙළට):</b> {subj_summary}</div>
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
            .subj-totals {{ font-size: 10.5px; color: #0f172a; margin-top: 3px; }}
            table {{ width: 100%; border-collapse: collapse; font-size: {font_px}px; table-layout: auto; }}
            th, td {{ border: 1px solid #333; padding: 3px 5px; text-align: left; word-break: break-word; vertical-align: top; }}
            th {{ background: #e5e7eb; font-weight: bold; }}
            @media print {{ .btn {{ display: none; }} body {{ margin: 0; }} }}
        </style>
    </head>
    <body>
        <div class="bar">
            <div>
                <b>වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය — පාසල අනුව ගුරු වාර්තාව ({title_suffix})</b><br>
                <small>මුද්‍රණය කළ දිනය: {now_s} | {html.escape(filter_note)} | මුළු පාසල්: {df_sorted["_sch_grp"].nunique() if "_sch_grp" in df_sorted.columns else 0} | මුළු ගුරුවරු: {len(df_sorted)}</small>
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
        school = normalize_school_label(r.get("School", ""))
        main_sub = str(r.get("Appointment_Subject", "")).strip() or "සඳහන් කර නැත"
        records.append((school, main_sub))

        if include_other_subjects:
            for col in ("Other_Subject_1", "Other_Subject_2", "Other_Subject_3"):
                sub = str(r.get(col, "")).strip()
                if sub and sub != "නැත":
                    records.append((school, sub))

    sub_df = pd.DataFrame(records, columns=["School", "Subject"])
    grouped = sub_df.groupby("Subject", as_index=False).agg(
        Schools_Count=("School", "nunique"),
        Teachers_Count=("School", "count"),
    )
    grouped["_rank"] = grouped["Subject"].apply(lambda x: subject_rank(x)[0])
    grouped = (
        grouped.sort_values(by=["_rank", "Subject"], kind="stable")
        .drop(columns=["_rank"])
        .reset_index(drop=True)
    )
    return grouped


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
            th, td {{ border: 1px solid #333; padding: 4px 8px; vertical-align: middle; }}
            th {{ background: #e5e7eb; font-weight: 700; text-align: left; }}
            td.num, th.num {{ text-align: right; }}
            tr.total-row td {{ background: #dbeafe; font-size: 12px; border-top: 2px solid #1e3a8a; }}
            @media print {{ .btn {{ display: none; }} body {{ margin: 0; }} }}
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
                    <th>පත්වීම් විෂය (නිශ්චිත විෂය අනුපිළිවෙළට)</th>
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


def build_search_print_html(df_res: pd.DataFrame, cols: list[str], search_note: str = "") -> str:
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    th = "".join(f"<th>{html.escape(COL_LABELS_SI.get(c, str(c)))}</th>" for c in cols)
    trs = []
    for idx, (_, r) in enumerate(df_res.iterrows(), start=1):
        tds = f"<td>{idx}</td>" + "".join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols)
        trs.append(f"<tr>{tds}</tr>")
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            @page {{ size: A4 landscape; margin: 8mm; }}
            body {{ font-family: Arial, "Noto Sans Sinhala", sans-serif; margin: 6px; color: #111827; }}
            .bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
            .btn {{ background: #1e3a8a; color: #fff; border: none; padding: 7px 15px; border-radius: 5px; cursor: pointer; font-weight: 600; }}
            table {{ width: 100%; border-collapse: collapse; font-size: 9px; }}
            th, td {{ border: 1px solid #333; padding: 3px 5px; text-align: left; vertical-align: top; }}
            th {{ background: #e5e7eb; font-weight: bold; }}
            .tot {{ margin-top: 8px; font-weight: bold; font-size: 12px; color: #1e3a8a; }}
            @media print {{ .btn {{ display: none; }} body {{ margin: 0; }} }}
        </style>
    </head>
    <body>
        <div class="bar">
            <div>
                <b>වැල්ලවාය කලාප අධ්‍යාපන කාර්යාලය — ගුරු සෙවුම් වාර්තාව (Search Report)</b><br>
                <small>මුද්‍රණය කළ දිනය: {now_s} | {html.escape(search_note)}</small>
            </div>
            <button class="btn" onclick="window.print()">🖨️ Print Search Results</button>
        </div>
        <table>
            <thead><tr><th>අංකය</th>{th}</tr></thead>
            <tbody>{"".join(trs)}</tbody>
        </table>
        <div class="tot">මුළු ගුරුවරු ගණන (Total Teachers): {len(df_res)}</div>
    </body>
    </html>
    """


def build_excel_download(df_out: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    safe_out = df_out.reindex(columns=[c for c in TEACHER_COLS if c != "Timestamp"], fill_value="")
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        safe_out.rename(columns=COL_LABELS_SI).to_excel(writer, index=False, sheet_name="Teachers")
        ws = writer.sheets["Teachers"]
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    return buf.getvalue()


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
st.session_state.setdefault("search_reset_id", 0)
st.session_state.setdefault("nav", "📝 ඇතුළත් කිරීම")

with st.sidebar:
    st.markdown("### 🏫 කාර්යාල පද්ධතිය")
    nav = st.radio(
        "ප්‍රධාන මෙනුව",
        [
            "📝 ඇතුළත් කිරීම",
            "🔍 සෙවීම (Search, Print & Download)",
            "📋 නාමලේඛනය & Print",
            "🏫 පාසල් & සංගණන",
            "⚙️ Master Dropdowns",
            "📤 Excel Upload",
        ],
        key="nav",
    )
    st.divider()
    st.caption(f"Sheet: **{SHEET_NAME}**")
    st.caption(f"Tab: **{TEACHERS_WS_NAME}** (Unique NIC)")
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

df_teachers = enrich_teachers_df(st.session_state["df_teachers"])
df_schools = st.session_state["df_schools"]
lists_dict = st.session_state["lists_dict"]
rid = st.session_state["reset_id"]
srid = st.session_state["search_reset_id"]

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

    nic_dob = parse_dob_from_nic(nic)
    p4, p5, p6, p7 = st.columns([2, 2, 2, 3])
    with p4:
        dob = st.date_input("උපන් දිනය", value=nic_dob, min_value=date(1955, 1, 1), max_value=date.today(), key=f"dob_{rid}")
    with p5:
        ret_date_str = calc_retirement_date(dob, nic)
        st.markdown(f'<div class="retirement-box">විශ්‍රාම යන දිනය (60): {ret_date_str or "---"}</div>', unsafe_allow_html=True)
    with p6:
        phone = st.text_input("දුරකථන අංකය", key=f"phone_{rid}")
    with p7:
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
        st.markdown(f'<div class="duration-box">කලාපයේ / මුළු සේවා කාලය: {total_dur or "---"}</div>', unsafe_allow_html=True)
    with d2:
        sch_date = st.date_input("පාසලට පැමිණි දිනය", value=None, min_value=date(1975, 1, 1), max_value=date.today(), key=f"sd_{rid}")
        sch_dur = calc_duration(sch_date)
        st.markdown(f'<div class="duration-box">පාසලේ සේවා කාලය: {sch_dur or "---"}</div>', unsafe_allow_html=True)

    master_subjects = sort_subjects_by_custom_order(lists_dict["Subjects"])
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
            nic_clean = nic.strip()
            nic_norm = normalize_nic(nic_clean)
            if school == "-- පාසල තෝරන්න --" or not name.strip() or not nic_clean:
                st.error("⚠️ පාසල, නම සහ NIC අනිවාර්යයි.")
            elif app_sub in ("වෙනත් ගුරුවරුන්", "වෙනත්") and not app_sub_other.strip():
                st.error("⚠️ 'වෙනත් ගුරුවරුන්' සඳහා හේතුව ඇතුළත් කරන්න.")
            else:
                dup_rows = df_teachers[df_teachers["NIC"].apply(normalize_nic) == nic_norm]
                if not dup_rows.empty:
                    existing = dup_rows.iloc[0]
                    st.error(
                        f"🚫 Duplicate NIC! `{nic_clean}` දැනටමත් sheet එකේ තියෙනවා — "
                        f"**{existing.get('Teacher_Name', '')}** ({existing.get('School', '')}). Save කළේ නැහැ."
                    )
                else:
                    eff_dob = dob or nic_dob
                    row_dict = {
                        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Division": division,
                        "School": school,
                        "Census_No": census_no,
                        "Teacher_Name": name.strip(),
                        "Gender": gender,
                        "NIC": nic_clean,
                        "DOB": eff_dob.strftime("%Y-%m-%d") if eff_dob else "",
                        "Retirement_Date": calc_retirement_date(eff_dob, nic_clean),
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
                    st.success(f"✅ `{SHEET_NAME}` → `{TEACHERS_WS_NAME}` tab එකට Save විය.")
                    st.rerun()
    with b2:
        if st.button("🧹 Clear Form", use_container_width=True):
            st.session_state["reset_id"] += 1
            st.rerun()

elif nav == "🔍 සෙවීම (Search, Print & Download)":
    st.subheader("🔍 ගුරු තොරතුරු සෙවීම (Search, Edit, Print & Download)")
    if df_teachers.empty:
        st.info("දත්ත නැත.")
    else:
        clean_df, _ = deduplicate_teachers_df(df_teachers)
        top_bar1, top_bar2 = st.columns([4, 1])
        with top_bar1:
            st.caption(f"Sheet එකේ මුළු Teacher records: **{len(clean_df)}** (Filters නැති විට සියල්ල පෙන්වයි)")
        with top_bar2:
            if st.button("🧹 Reset Filters", use_container_width=True):
                st.session_state["search_reset_id"] += 1
                st.rerun()

        s1, s2, s3 = st.columns(3)
        with s1:
            q_nic = st.text_input("🆔 ජා.හැ. අංකය (ID No / NIC)", placeholder="උදා: 945241519V", key=f"q_nic_{srid}").strip()
        with s2:
            q_name = st.text_input("👤 ගුරුභවතාගේ නම", placeholder="නමේ කොටසක් ලියන්න...", key=f"q_name_{srid}").strip()
        with s3:
            school_opts = sorted({normalize_school_label(x) for x in clean_df["School"].unique()})
            q_schools = st.multiselect("🏫 පාසල් (කිහිපයක් තෝරන්න පුළුවන්)", school_opts, placeholder="සියල්ල...", key=f"q_sch_{srid}")

        s4, s5, s6 = st.columns([2.5, 1.25, 1.25])
        with s4:
            raw_subs = [str(x).strip() for x in clean_df["Appointment_Subject"].unique() if str(x).strip()]
            canon_subs = [canonical_subject_label(x) for x in raw_subs]
            subj_unique = sort_subjects_by_custom_order(list(dict.fromkeys(raw_subs + canon_subs)))
            q_subjs = st.multiselect(
                "📚 පත්වීම් විෂය පමණක් (Appointment_Subject — කිහිපයක් තෝරන්න පුළුවන්)",
                subj_unique,
                placeholder="සියල්ල...",
                key=f"q_sub_{srid}",
            )
        with s5:
            gender_unique = sorted([x for x in clean_df["Gender"].unique() if str(x).strip()])
            q_genders = st.multiselect("⚧ Gender", gender_unique, placeholder="සියල්ල...", key=f"q_gen_{srid}")
        with s6:
            q_divs = st.multiselect("📍 කොට්ඨාස", lists_dict["Divisions"], placeholder="සියල්ල...", key=f"q_div_{srid}")

        st.markdown("**📅 විශ්‍රාම යන දිනය (Pension Date) සහ පාසලේ සේවා කාලය අනුව Search:**")
        r1, r2, r3, r4 = st.columns([1.5, 1.5, 1.5, 1.5])
        with r1:
            q_ret_from = st.date_input("Pension Date සිට", value=None, min_value=date(1990, 1, 1), max_value=date(2100, 12, 31), key=f"q_ret_from_{srid}")
        with r2:
            q_ret_to = st.date_input("Pension Date දක්වා", value=None, min_value=date(1990, 1, 1), max_value=date(2100, 12, 31), key=f"q_ret_to_{srid}")
        with r3:
            q_sch_min_yrs = st.number_input("පාසල් සේවා කාලය Min (වසර)", min_value=0.0, max_value=50.0, value=0.0, step=0.5, key=f"q_sch_min_{srid}")
        with r4:
            q_sch_max_yrs = st.number_input("පාසල් සේවා කාලය Max (වසර, 0=සීමාවක් නැත)", min_value=0.0, max_value=50.0, value=0.0, step=0.5, key=f"q_sch_max_{srid}")

        res_df = clean_df.copy()
        if q_divs:
            div_set = {str(x).strip() for x in q_divs}
            res_df = res_df[res_df["Division"].astype(str).str.strip().isin(div_set)]
        if q_schools:
            sch_set = set(q_schools)
            res_df = res_df[res_df["School"].apply(normalize_school_label).isin(sch_set)]
        if q_subjs:
            q_norms = {normalize_subject_text(x) for x in q_subjs}
            q_canons = {canonical_subject_label(x) for x in q_subjs}

            def _match_appointment_subject_only(val: str) -> bool:
                v_norm = normalize_subject_text(val)
                if not v_norm:
                    return False
                v_canon = canonical_subject_label(val)
                return v_norm in q_norms or v_canon in q_canons

            res_df = res_df[res_df["Appointment_Subject"].apply(_match_appointment_subject_only)]
        if q_genders:
            g_set = {str(x).strip() for x in q_genders}
            res_df = res_df[res_df["Gender"].astype(str).str.strip().isin(g_set)]
        if q_nic:
            res_df = res_df[
                res_df["NIC"].str.contains(q_nic, case=False, na=False, regex=False)
                | res_df["NIC"].apply(normalize_nic).str.contains(normalize_nic(q_nic), na=False, regex=False)
            ]
        if q_name:
            res_df = res_df[res_df["Teacher_Name"].str.contains(q_name, case=False, na=False, regex=False)]
        if q_ret_from:
            res_df = res_df[res_df["Retirement_Date"].apply(lambda x: (parse_date_safe(x) or date.min) >= q_ret_from)]
        if q_ret_to:
            res_df = res_df[res_df["Retirement_Date"].apply(lambda x: (parse_date_safe(x) or date.max) <= q_ret_to)]
        if q_sch_min_yrs > 0:
            res_df = res_df[
                res_df["Present_School_Date"].apply(
                    lambda x: (calc_service_years_float(x) if calc_service_years_float(x) is not None else -1.0) >= q_sch_min_yrs
                )
            ]
        if q_sch_max_yrs > 0:
            res_df = res_df[
                res_df["Present_School_Date"].apply(
                    lambda x: (calc_service_years_float(x) if calc_service_years_float(x) is not None else 9999.0) <= q_sch_max_yrs
                )
            ]

        res_df = sort_df_by_school_and_subject(res_df)
        display_cols = [c for c in TEACHER_COLS if c != "Timestamp"]
        safe_res_df = enrich_teachers_df(res_df.reindex(columns=TEACHER_COLS, fill_value=""))

        st.dataframe(
            safe_res_df[display_cols].rename(columns=COL_LABELS_SI),
            use_container_width=True,
            hide_index=True,
            height=400,
        )
        st.markdown(f'<div class="total-banner">📊 මුළු ගුරුවරු ගණන (Total Teachers): {len(safe_res_df)}</div>', unsafe_allow_html=True)

        if not safe_res_df.empty:
            st.divider()
            st.markdown("### ✏️ සෙවූ ප්‍රතිඵලය Edit / Delete කිරීම")
            edit_options = []
            edit_map = {}
            for idx, (_, r) in enumerate(safe_res_df.iterrows()):
                t_name = str(r.get("Teacher_Name", "")).strip() or "නම නැත"
                t_nic = str(r.get("NIC", "")).strip()
                t_sch = normalize_school_label(r.get("School", ""))
                t_ret = str(r.get("Retirement_Date", "")).strip() or "-"
                lbl = f"{idx + 1}. {t_name} | NIC: {t_nic or '-'} | Pension: {t_ret} | {t_sch}"
                edit_options.append(lbl)
                edit_map[lbl] = r.to_dict()

            selected_lbl = st.selectbox("Edit කිරීමට ගුරුවරයා තෝරන්න:", edit_options, key="search_edit_sel")
            cur_rec = edit_map[selected_lbl]
            orig_nic_norm = normalize_nic(cur_rec.get("NIC", ""))

            with st.form(f"edit_teacher_form_{orig_nic_norm or selected_lbl}"):
                divs = lists_dict["Divisions"]
                cur_div = str(cur_rec.get("Division", "")).strip()
                div_idx = divs.index(cur_div) if cur_div in divs else 0

                e1, e2, e3 = st.columns([2, 3, 2])
                with e1:
                    e_div = st.selectbox("කොට්ඨාසය *", divs, index=div_idx)
                sch_pool = sorted(
                    list(
                        dict.fromkeys(
                            df_schools[df_schools["Division"] == e_div]["School"].tolist()
                            + ([str(cur_rec.get("School", "")).strip()] if str(cur_rec.get("School", "")).strip() else [])
                        )
                    )
                )
                cur_sch = str(cur_rec.get("School", "")).strip()
                sch_idx = sch_pool.index(cur_sch) if cur_sch in sch_pool else 0
                with e2:
                    e_sch = st.selectbox("පාසලේ නම *", sch_pool if sch_pool else [cur_sch or ""], index=sch_idx if sch_pool else 0)
                with e3:
                    e_census = st.text_input("සංගණන අංකය", value=str(cur_rec.get("Census_No", "")).strip())

                e4, e5, e6 = st.columns([3, 1.5, 2])
                with e4:
                    e_name = st.text_input("ගුරුභවතාගේ සම්පූර්ණ නම *", value=str(cur_rec.get("Teacher_Name", "")).strip())
                with e5:
                    g_opts = ["ස්ත්‍රී", "පුරුෂ"]
                    cur_g = str(cur_rec.get("Gender", "")).strip()
                    e_gender = st.selectbox("ස්ත්‍රී / පුරුෂ", g_opts, index=g_opts.index(cur_g) if cur_g in g_opts else 0)
                with e6:
                    e_nic = st.text_input("ජා.හැ. අංකය (NIC) *", value=str(cur_rec.get("NIC", "")).strip())

                e7, e8, e9, e10 = st.columns([2, 2, 2, 3])
                with e7:
                    e_dob = st.date_input("උපන් දිනය", value=parse_date_safe(cur_rec.get("DOB", "")) or parse_dob_from_nic(cur_rec.get("NIC", "")), min_value=date(1955, 1, 1), max_value=date.today())
                with e8:
                    st.text_input("විශ්‍රාම යන දිනය (Auto 60 yrs)", value=calc_retirement_date(e_dob, e_nic), disabled=True)
                with e9:
                    e_phone = st.text_input("දුරකථන අංකය", value=str(cur_rec.get("Phone", "")).strip())
                with e10:
                    e_addr = st.text_input("පෞද්ගලික ලිපිනය", value=str(cur_rec.get("Address", "")).strip())

                e11, e12 = st.columns([3, 2])
                with e11:
                    q_opts = list(dict.fromkeys(lists_dict["Qualifications"] + ([str(cur_rec.get("Qualification", "")).strip()] if str(cur_rec.get("Qualification", "")).strip() else [])))
                    cur_q = str(cur_rec.get("Qualification", "")).strip()
                    e_qual = st.selectbox("සුදුසුකම", q_opts, index=q_opts.index(cur_q) if cur_q in q_opts else 0)
                with e12:
                    t_opts = list(dict.fromkeys(lists_dict["Transfer_Types"] + ([str(cur_rec.get("Transfer_Request", "")).strip()] if str(cur_rec.get("Transfer_Request", "")).strip() else [])))
                    cur_t = str(cur_rec.get("Transfer_Request", "")).strip()
                    e_tr = st.selectbox("මාරුවීම් ඉල්ලුම්", t_opts, index=t_opts.index(cur_t) if cur_t in t_opts else 0)

                e13, e14 = st.columns(2)
                with e13:
                    e_fd = st.date_input("මුල් පත්වීම් දිනය", value=parse_date_safe(cur_rec.get("First_Appointment_Date", "")), min_value=date(1975, 1, 1), max_value=date.today())
                    st.caption(f"කලාපයේ සේවා කාලය (Auto): {calc_duration(e_fd) or '-'}")
                with e14:
                    e_sd = st.date_input("පාසලට පැමිණි දිනය", value=parse_date_safe(cur_rec.get("Present_School_Date", "")), min_value=date(1975, 1, 1), max_value=date.today())
                    st.caption(f"පාසලේ සේවා කාලය (Auto): {calc_duration(e_sd) or '-'}")

                master_subjects = sort_subjects_by_custom_order(lists_dict["Subjects"])
                cur_asub = str(cur_rec.get("Appointment_Subject", "")).strip()
                asub_opts = list(dict.fromkeys(([cur_asub] if cur_asub else []) + master_subjects))
                opt_subjects = ["නැත"] + master_subjects

                es1, es2 = st.columns([2, 2])
                with es1:
                    e_asub = st.selectbox("පත්වීම් විෂය *", asub_opts, index=asub_opts.index(cur_asub) if cur_asub in asub_opts else 0)
                with es2:
                    e_asub_o = st.text_input("වෙනත් ගුරුවරුන් හේතුව", value=str(cur_rec.get("Appointment_Subject_Other", "")).strip())

                eo1, eo2, eo3 = st.columns(3)
                cur_o1 = str(cur_rec.get("Other_Subject_1", "")).strip() or "නැත"
                cur_o2 = str(cur_rec.get("Other_Subject_2", "")).strip() or "නැත"
                cur_o3 = str(cur_rec.get("Other_Subject_3", "")).strip() or "නැත"
                o1_opts = list(dict.fromkeys(([cur_o1] if cur_o1 not in opt_subjects else []) + opt_subjects))
                o2_opts = list(dict.fromkeys(([cur_o2] if cur_o2 not in opt_subjects else []) + opt_subjects))
                o3_opts = list(dict.fromkeys(([cur_o3] if cur_o3 not in opt_subjects else []) + opt_subjects))
                with eo1:
                    e_os1 = st.selectbox("වෙනත් විෂය 1", o1_opts, index=o1_opts.index(cur_o1))
                with eo2:
                    e_os2 = st.selectbox("වෙනත් විෂය 2", o2_opts, index=o2_opts.index(cur_o2))
                with eo3:
                    e_os3 = st.selectbox("වෙනත් විෂය 3", o3_opts, index=o3_opts.index(cur_o3))

                e_od = st.text_area("වෙනත් විස්තර", value=str(cur_rec.get("Other_Details", "")).strip(), height=70)

                fb1, fb2 = st.columns([2, 1])
                with fb1:
                    save_edit_btn = st.form_submit_button("💾 Update Teacher Record", type="primary", use_container_width=True)
                with fb2:
                    del_btn = st.form_submit_button("🗑️ Delete Teacher", use_container_width=True)

                if save_edit_btn:
                    new_nic_clean = e_nic.strip()
                    new_nic_norm = normalize_nic(new_nic_clean)
                    if not e_name.strip() or not new_nic_clean:
                        st.error("⚠️ නම සහ NIC අනිවාර්යයි.")
                    else:
                        dup_check = df_teachers[
                            (df_teachers["NIC"].apply(normalize_nic) == new_nic_norm)
                            & (df_teachers["NIC"].apply(normalize_nic) != orig_nic_norm)
                        ]
                        if not dup_check.empty:
                            st.error(f"🚫 NIC `{new_nic_clean}` වෙනත් ගුරුවරයෙකුට දැනටමත් ඇත.")
                        else:
                            eff_dob = e_dob or parse_dob_from_nic(new_nic_clean)
                            updated_row = {
                                "Division": e_div,
                                "School": e_sch.strip(),
                                "Census_No": e_census.strip(),
                                "Teacher_Name": e_name.strip(),
                                "Gender": e_gender,
                                "NIC": new_nic_clean,
                                "DOB": eff_dob.strftime("%Y-%m-%d") if eff_dob else "",
                                "Retirement_Date": calc_retirement_date(eff_dob, new_nic_clean),
                                "Phone": e_phone.strip(),
                                "Address": e_addr.strip(),
                                "Qualification": e_qual,
                                "First_Appointment_Date": e_fd.strftime("%Y-%m-%d") if e_fd else "",
                                "Total_Service_Duration": calc_duration(e_fd),
                                "Present_School_Date": e_sd.strftime("%Y-%m-%d") if e_sd else "",
                                "School_Service_Duration": calc_duration(e_sd),
                                "Appointment_Subject": e_asub,
                                "Appointment_Subject_Other": e_asub_o.strip(),
                                "Other_Subject_1": "" if e_os1 == "නැත" else e_os1,
                                "Other_Subject_2": "" if e_os2 == "නැත" else e_os2,
                                "Other_Subject_3": "" if e_os3 == "නැත" else e_os3,
                                "Transfer_Request": e_tr,
                                "Other_Details": e_od.strip(),
                            }
                            if update_teacher_by_nic(orig_nic_norm, updated_row):
                                st.success("✅ ගුරු තොරතුරු යාවත්කාලීන (Update) විය!")
                                st.rerun()
                            else:
                                st.error("⚠️ Record එක update කිරීමට නොහැකි විය (NIC match නැත).")

                if del_btn:
                    if orig_nic_norm and delete_teacher_by_nic(orig_nic_norm):
                        st.success("🗑️ Record එක delete විය!")
                        st.rerun()
                    else:
                        st.error("⚠️ Delete කිරීමට NIC සොයාගත නොහැකි විය.")

        dl1, dl2, dl3 = st.columns(3)
        with dl1:
            st.download_button(
                "📊 Excel (.xlsx) Download",
                data=build_excel_download(safe_res_df[display_cols]),
                file_name="wellawaya_search_results.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with dl2:
            st.download_button(
                "⬇️ CSV Download",
                data=safe_res_df[display_cols].rename(columns=COL_LABELS_SI).to_csv(index=False).encode("utf-8-sig"),
                file_name="wellawaya_search_results.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with dl3:
            show_search_print = st.toggle("🖨️ Print Preview (Search Results)", value=False)

        if show_search_print and not safe_res_df.empty:
            print_cols = st.multiselect(
                "Print සඳහා අවශ්‍ය Fields:",
                options=display_cols,
                default=["Division", "School", "Census_No", "Teacher_Name", "NIC", "Retirement_Date", "Appointment_Subject", "School_Service_Duration"],
                format_func=lambda x: f"{COL_LABELS_SI.get(x, x)}",
            )
            if print_cols:
                div_lbl = ", ".join(q_divs) if q_divs else "සියල්ල"
                sch_lbl = ", ".join(q_schools) if q_schools else "සියල්ල"
                sub_lbl = ", ".join(q_subjs) if q_subjs else "සියල්ල"
                ret_lbl = f"{q_ret_from or '-'} සිට {q_ret_to or '-'}"
                s_note = f"කොට්ඨාස: {div_lbl} | පාසල්: {sch_lbl} | පත්වීම් විෂයන්: {sub_lbl} | Pension: {ret_lbl}"
                components.html(build_search_print_html(safe_res_df, print_cols, search_note=s_note), height=480, scrolling=True)

elif nav == "📋 නාමලේඛනය & Print":
    st.subheader("📋 ගුරු නාමලේඛනය (පාසල අනුව) & විෂය Summary Print")
    _, dup_count = deduplicate_teachers_df(df_teachers)
    d_col1, d_col2 = st.columns([3, 1])
    with d_col1:
        if dup_count > 0:
            st.warning(f"⚠️ Sheet එකේ Duplicate NIC rows **{dup_count}** ක් හමු වුණා.")
        else:
            st.success("✅ Duplicate NIC rows නැත (Unique).")
    with d_col2:
        if st.button("🧹 Remove Duplicate NICs from Sheet", use_container_width=True, disabled=(dup_count == 0)):
            save_teachers(df_teachers)
            st.success(f"✅ {dup_count} duplicate rows sheet එකෙන් ඉවත් කළා!")
            st.rerun()

    if df_teachers.empty:
        st.info("දත්ත නැත.")
    else:
        f1, f2, f3 = st.columns(3)
        with f1:
            fd = st.selectbox("කොට්ඨාසය ('සියල්ල' තේරුවම මුළු ගුරු විස්තරයම ලැබේ)", ["සියල්ල"] + lists_dict["Divisions"])
        with f2:
            school_pool = df_teachers if fd == "සියල්ල" else df_teachers[df_teachers["Division"].astype(str).str.strip() == fd]
            school_opts = ["සියල්ල"] + sorted({normalize_school_label(x) for x in school_pool["School"].unique()})
            fs = st.selectbox("පාසල", school_opts)
        with f3:
            fq = st.text_input("නම / NIC සොයන්න")

        view_df, _ = deduplicate_teachers_df(df_teachers)
        if fd != "සියල්ල":
            view_df = view_df[view_df["Division"].astype(str).str.strip() == fd]
        if fs != "සියල්ල":
            view_df = view_df[view_df["School"].apply(normalize_school_label) == fs]
        if fq.strip():
            q = fq.strip().lower()
            view_df = view_df[
                view_df["Teacher_Name"].str.lower().str.contains(q, na=False)
                | view_df["NIC"].str.lower().str.contains(q, na=False)
            ]

        view_df = sort_df_by_school_and_subject(view_df)
        st.markdown(f"**මුළු ගුරුවරු ගණන:** {len(view_df)}  |  **පාසල් ගණන:** {view_df['_sch_grp'].nunique() if not view_df.empty else 0}")

        for school_name, grp in view_df.groupby("_sch_grp", sort=False):
            ordered_counts = get_ordered_subject_counts(grp["Appointment_Subject"])
            subj_text = " | ".join(f"**{k}**: {v}" for k, v in ordered_counts)
            census_vals = sorted({str(x).strip() for x in grp["Census_No"] if str(x).strip()})
            census_val = ", ".join(census_vals) if census_vals else "-"
            with st.expander(f"🏫 {school_name}  (සංගණන: {census_val} | මුළු ගුරුවරු: {len(grp)})", expanded=True):
                st.markdown(f"**විෂය Total (නිශ්චිත විෂය පිළිවෙළට):** {subj_text}")
                show_cols = [c for c in TEACHER_COLS if c != "Timestamp"]
                st.dataframe(grp[show_cols].rename(columns=COL_LABELS_SI), use_container_width=True, hide_index=True)

        st.divider()
        print_mode = st.radio(
            "Print ක්‍රමය:",
            ["📄 A4 Landscape (ඔයා තෝරන Fields පමණක්)", "🗞️ A3 Landscape (මුළු Sheet එකම - සියලුම Fields)"],
            horizontal=True,
        )
        filter_txt = f"කොට්ඨාසය: {fd} | පාසල: {fs}"
        if print_mode == "🗞️ A3 Landscape (මුළු Sheet එකම - සියලුම Fields)":
            full_cols = [c for c in TEACHER_COLS if c != "Timestamp"]
            if not view_df.empty:
                components.html(
                    build_school_wise_print_html(view_df, full_cols, "A3 landscape", 7.5, "A3 Landscape - School-wise Full", filter_txt),
                    height=540,
                    scrolling=True,
                )
        else:
            default_a4_cols = [
                "Teacher_Name", "NIC", "Retirement_Date", "Appointment_Subject",
                "Total_Service_Duration", "School_Service_Duration", "Transfer_Request",
            ]
            selectable = [c for c in TEACHER_COLS if c != "Timestamp"]
            sel_cols = st.multiselect(
                "A4 Landscape Print Fields:",
                options=selectable,
                default=[c for c in default_a4_cols if c in selectable],
                format_func=lambda x: f"{COL_LABELS_SI.get(x, x)} ({x})",
            )
            if sel_cols and not view_df.empty:
                components.html(
                    build_school_wise_print_html(view_df, sel_cols, "A4 landscape", 9.5, "A4 Landscape - School-wise", filter_txt),
                    height=540,
                    scrolling=True,
                )

        st.divider()
        st.markdown("### 📊 විෂය Total Summary (නිශ්චිත විෂය අනුපිළිවෙළට — A4 කොළයට Print)")
        sc1, sc2 = st.columns(2)
        with sc1:
            inc_other_subs = st.checkbox("Other_Subject_1..3 විෂයනුත් ඇතුළත් කරන්න", value=False, key="inc_other_subs")
        with sc2:
            a4_orient = st.radio("A4 Orientation", ["portrait", "landscape"], horizontal=True, key="a4_sum_orient")

        summary_df = build_subject_summary_df(view_df, include_other_subjects=inc_other_subs)
        if not summary_df.empty:
            st.dataframe(
                summary_df.rename(columns={"Subject": "පත්වීම් විෂය", "Schools_Count": "පාසල් ගණන", "Teachers_Count": "ගුරුවරු ගණන"}),
                use_container_width=True,
                hide_index=True,
            )
            filter_note = f"කොට්ඨාසය: {fd} | පාසල: {fs} | මුළු ගුරුවරු: {len(view_df)}"
            components.html(build_subject_summary_a4_html(summary_df, "Subject Summary", a4_orient, filter_note), height=440, scrolling=True)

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

elif nav == "⚙️ Master Dropdowns":
    st.subheader("⚙️ Single Master Dropdown Lists")
    c1, c2 = st.columns(2)
    with c1:
        div_t = st.text_area("කොට්ඨාස (Divisions)", "\n".join(lists_dict["Divisions"]), height=120)
        tr_t = st.text_area("මාරුවීම් (Transfer Types)", "\n".join(lists_dict["Transfer_Types"]), height=120)
    with c2:
        sub_t = st.text_area("විෂයයන් (නිශ්චිත විෂය අනුපිළිවෙළට)", "\n".join(lists_dict["Subjects"]), height=220)
        qual_t = st.text_area("සුදුසුකම් (Qualifications)", "\n".join(lists_dict["Qualifications"]), height=130)
    if st.button("💾 Save Master Lists", type="primary"):
        new_l = {
            "Divisions": [x.strip() for x in div_t.splitlines() if x.strip()],
            "Transfer_Types": [x.strip() for x in tr_t.splitlines() if x.strip()],
            "Subjects": sort_subjects_by_custom_order([x.strip() for x in sub_t.splitlines() if x.strip()]),
            "Qualifications": [x.strip() for x in qual_t.splitlines() if x.strip()],
        }
        save_lists(new_l, update_session=True)
        st.success("✅ Save විය.")

elif nav == "📤 Excel Upload":
    st.subheader("📤 Excel (.xlsx) Bulk Upload (Duplicate NIC Skip)")
    up = st.file_uploader("Excel ගොනුව තෝරන්න", type=["xlsx"])
    if up:
        xl = pd.ExcelFile(up)
        sh_name = st.selectbox("Sheet", xl.sheet_names)
        df_xl = pd.read_excel(up, sheet_name=sh_name, dtype=str).fillna("")
        st.dataframe(df_xl.head(5), use_container_width=True)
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

        if st.button("🚀 Upload Excel Data (Skip Duplicates)", type="primary"):
            existing_nics = {normalize_nic(x) for x in df_teachers["NIC"].tolist() if normalize_nic(x)}
            now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            recs = []
            skipped_dups = 0
            for _, r in df_xl.iterrows():
                rec = {"Timestamp": now_s}
                for f in targets:
                    mc = mapping[f]
                    rec[f] = str(r[mc]).strip() if mc != "-- Skip --" else ""
                n_norm = normalize_nic(rec.get("NIC", ""))
                if n_norm and n_norm in existing_nics:
                    skipped_dups += 1
                    continue
                if n_norm:
                    existing_nics.add(n_norm)
                if not rec["Census_No"] and rec["School"]:
                    m = df_schools[df_schools["School"].str.strip() == rec["School"]]
                    if not m.empty:
                        rec["Census_No"] = str(m.iloc[0]["Census_No"]).strip()
                eff_dob = parse_date_safe(rec.get("DOB", "")) or parse_dob_from_nic(rec.get("NIC", ""))
                if eff_dob:
                    rec["DOB"] = eff_dob.strftime("%Y-%m-%d")
                rec["Retirement_Date"] = calc_retirement_date(eff_dob, rec.get("NIC", ""))
                for d_col, dur_col in [
                    ("First_Appointment_Date", "Total_Service_Duration"),
                    ("Present_School_Date", "School_Service_Duration"),
                ]:
                    if rec[d_col]:
                        pd_d = parse_date_safe(rec[d_col])
                        if pd_d:
                            rec[d_col] = pd_d.strftime("%Y-%m-%d")
                            rec[dur_col] = calc_duration(pd_d)
                recs.append(rec)
            if recs:
                save_teachers(pd.concat([df_teachers, pd.DataFrame(recs)], ignore_index=True))
            st.success(f"✅ {len(recs)} new rows uploaded. (Skipped duplicates: {skipped_dups})")
