import datetime
import re
import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

SPREADSHEET_ID = "1wh_mpSGvsaUWzRsFGP5Qy_MyuI9hkEUztTadtzWspHc"
SHEET_NAME = "Teachers"
REF_DATE = datetime.date(2026, 12, 23)

st.set_page_config(page_title="Wellawaya Teacher Info - Edit", layout="wide")


@st.cache_resource
def get_worksheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"], scopes=scopes
    )
    client = gspread.authorize(creds)
    sh = client.open_by_key(SPREADSHEET_ID)
    return sh.worksheet(SHEET_NAME)


def parse_date(val):
    if val is None or str(val).strip() == "":
        return None
    if isinstance(val, (datetime.date, datetime.datetime)):
        return val.date() if isinstance(val, datetime.datetime) else val
    dt = pd.to_datetime(val, errors="coerce")
    return None if pd.isna(dt) else dt.date()


def diff_ymd(from_date, to_date=REF_DATE):
    if not from_date:
        return ""
    y = to_date.year - from_date.year
    m = to_date.month - from_date.month
    d = to_date.day - from_date.day
    if d < 0:
        m -= 1
        d += 30
    if m < 0:
        y -= 1
        m += 12
    return f"{y}y {m}m {d}d"


def decode_nic_birth_date(nic_val):
    s = re.sub(r"[^0-9VvXx]", "", str(nic_val or "")).strip().upper()
    if re.fullmatch(r"\d{9}[VX]", s):
        year = 1900 + int(s[0:2])
        day_code = int(s[2:5])
    elif re.fullmatch(r"\d{12}", s):
        year = int(s[0:4])
        day_code = int(s[4:7])
    else:
        return None
    day_num = day_code - 500 if day_code > 500 else day_code
    is_leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    if day_num < 1 or day_num > 366 or (day_num == 366 and not is_leap):
        return None
    return datetime.date(year, 1, 1) + datetime.timedelta(days=day_num - 1)


def load_data(ws):
    values = ws.get_all_values()
    if not values:
        return pd.DataFrame(), []
    headers = values[0]
    rows = values[1:]
    df = pd.DataFrame(rows, columns=headers)
    # Sheet row index (1-based, header is row 1 -> data starts at row 2)
    df["_sheet_row"] = [i + 2 for i in range(len(df))]
    return df, headers


def save_row(ws, headers, sheet_row, row_dict):
    row_values = [str(row_dict.get(h, "") or "") for h in headers]
    end_col = gspread.utils.rowcol_to_a1(1, len(headers)).replace("1", "")
    ws.update(f"A{sheet_row}:{end_col}{sheet_row}", [row_values], value_input_option="USER_ENTERED")


def main():
    st.title("Wellawaya Teacher Info — Search & Edit")

    ws = get_worksheet()
    df, headers = load_data(ws)
    if df.empty:
        st.info("Data හමු නොවීය.")
        return

    # Search controls
    c1, c2 = st.columns([3, 1])
    with c1:
        search_query = st.text_input(
            "සොයන්න (Name / NIC / School)",
            value="",
            placeholder="නම, NIC හෝ පාසල ඇතුළත් කරන්න...",
        )
    with c2:
        search_mode = st.selectbox("සෙවුම් ක්‍රමය", ["Contains", "Starts with"], index=0)

    q = search_query.strip().lower()
    if q:
        search_cols = [c for c in headers if any(k in c.lower() for k in ["name", "nic", "school", "id"])]
        if not search_cols:
            search_cols = headers

        mask = pd.Series(False, index=df.index)
        for col in search_cols:
            s = df[col].astype(str).str.lower()
            if search_mode == "Starts with":
                mask = mask | s.str.startswith(q, na=False)
            else:
                mask = mask | s.str.contains(re.escape(q), na=False)
        filtered_df = df[mask].copy()
    else:
        filtered_df = df.copy()

    st.caption(f"හමු වූ Records: {len(filtered_df)} / {len(df)}")

    if filtered_df.empty:
        st.warning("ගැළපෙන Record එකක් හමු නොවීය.")
        return

    # Display filtered table (top matches first)
    preview_cols = [c for c in headers if c != "_sheet_row"][:8]
    st.dataframe(filtered_df[preview_cols], use_container_width=True, height=220)

    # Select record strictly from filtered_df; reset to index 0 whenever search changes
    option_indices = filtered_df.index.tolist()
    name_col = next((c for c in headers if "name" in c.lower()), headers[0])
    nic_col = next((c for c in headers if "nic" in c.lower()), None)
    school_col = next((c for c in headers if "school" in c.lower()), None)

    def format_option(idx):
        r = filtered_df.loc[idx]
        parts = [f"#{r['_sheet_row']}", str(r.get(name_col, ""))]
        if nic_col:
            parts.append(str(r.get(nic_col, "")))
        if school_col:
            parts.append(str(r.get(school_col, "")))
        return " | ".join([p for p in parts if p])

    select_key = f"edit_record_select_{q}_{search_mode}"
    selected_idx = st.selectbox(
        "Edit කිරීමට Record එක තෝරන්න",
        options=option_indices,
        index=0,
        format_func=format_option,
        key=select_key,
    )

    current_row = filtered_df.loc[selected_idx].to_dict()
    sheet_row = int(current_row["_sheet_row"])

    st.divider()
    st.subheader(f"Record Edit (Sheet Row {sheet_row})")

    # Editable form with keys tied to selected_idx so switching records never leaks stale inputs
    updated_row = dict(current_row)
    cols = st.columns(2)
    editable_headers = [h for h in headers if h != "_sheet_row"]

    for i, h in enumerate(editable_headers):
        with cols[i % 2]:
            val = str(current_row.get(h, "") or "")
            updated_row[h] = st.text_input(
                h,
                value=val,
                key=f"field_{selected_idx}_{h}",
            )

    col_save, col_recalc = st.columns([1, 1])

    with col_save:
        if st.button("Save Changes", type="primary", use_container_width=True):
            # Auto-refresh durations & Birth_Date (if blank) before saving
            first_appt_col = next((c for c in headers if "first_appointment" in c.lower()), None)
            total_svc_col = next((c for c in headers if "total_service" in c.lower()), None)
            school_dt_col = next((c for c in headers if "present_school_date" in c.lower()), None)
            school_svc_col = next((c for c in headers if "school_service" in c.lower()), None)
            birth_col = next((c for c in headers if c.lower() in ("birth_date", "dob")), None)

            if birth_col and not str(updated_row.get(birth_col, "")).strip() and nic_col:
                decoded = decode_nic_birth_date(updated_row.get(nic_col, ""))
                if decoded:
                    updated_row[birth_col] = decoded.isoformat()

            if first_appt_col and total_svc_col:
                d_first = parse_date(updated_row.get(first_appt_col))
                if d_first:
                    updated_row[total_svc_col] = diff_ymd(d_first, REF_DATE)

            if school_dt_col and school_svc_col:
                d_school = parse_date(updated_row.get(school_dt_col))
                if d_school:
                    updated_row[school_svc_col] = diff_ymd(d_school, REF_DATE)

            save_row(ws, headers, sheet_row, updated_row)
            st.cache_resource.clear()
            st.success(f"Row {sheet_row} save වුණා!")
            st.rerun()

    with col_recalc:
        if st.button("Recalculate All Durations (Sheet)", use_container_width=True):
            first_appt_col = next((c for c in headers if "first_appointment" in c.lower()), None)
            total_svc_col = next((c for c in headers if "total_service" in c.lower()), None)
            school_dt_col = next((c for c in headers if "present_school_date" in c.lower()), None)
            school_svc_col = next((c for c in headers if "school_service" in c.lower()), None)

            all_vals = ws.get_all_values()
            if len(all_vals) > 1:
                hdrs = all_vals[0]
                for r_i in range(1, len(all_vals)):
                    row_vals = all_vals[r_i]
                    row_map = {hdrs[c_i]: (row_vals[c_i] if c_i < len(row_vals) else "") for c_i in range(len(hdrs))}
                    if first_appt_col and total_svc_col:
                        d_first = parse_date(row_map.get(first_appt_col))
                        if d_first:
                            row_map[total_svc_col] = diff_ymd(d_first, REF_DATE)
                    if school_dt_col and school_svc_col:
                        d_school = parse_date(row_map.get(school_dt_col))
                        if d_school:
                            row_map[school_svc_col] = diff_ymd(d_school, REF_DATE)
                    save_row(ws, hdrs, r_i + 1, row_map)
            st.cache_resource.clear()
            st.success("සියලුම rows වල සේවා කාලය update වුණා!")
            st.rerun()


if __name__ == "__main__":
    main()
