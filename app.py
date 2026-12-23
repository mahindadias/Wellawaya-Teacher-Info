def get_sheet_headers_safe(ws, fallback_headers: list[str]) -> list[str]:
    hdrs = [str(h).strip() for h in ws.row_values(1)]
    hdrs = [h for h in hdrs if h]
    if hdrs:
        return hdrs
    ws.update("A1", [fallback_headers], value_input_option="USER_ENTERED")
    return list(fallback_headers)


def align_record_to_headers(row_dict: dict, headers: list[str]) -> list[str]:
    """Sheet එකේ Row 1 headers වලට කෙළින්ම ගැළපෙන විදියට row values සකසයි (fields මාරු නොකර)."""
    aligned = []
    for h in headers:
        if h in row_dict:
            aligned.append(str(row_dict.get(h, "")).strip())
        else:
            # Sinhala label එකක් sheet header එකේ තිබුණොත් reverse lookup
            inv_key = next((k for k, v in COL_LABELS_SI.items() if v == h), None)
            aligned.append(str(row_dict.get(inv_key, "")).strip() if inv_key else "")
    return aligned


def write_teachers_sheet_preserving_headers(df_teachers: pd.DataFrame, sh=None):
    """Sheet එකේ පවතින header order එක වෙනස් නොකර data update කරයි."""
    target_sh = sh or get_sheet()
    ws_t = ensure_ws(target_sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1500)
    sheet_headers = get_sheet_headers_safe(ws_t, TEACHER_COLS)

    enriched, _ = enrich_teachers_df(df_teachers, st.session_state.get("df_schools"))
    rows_out = [
        align_record_to_headers(r.to_dict(), sheet_headers)
        for _, r in enriched.iterrows()
    ]
    ws_t.clear()
    ws_t.update("A1", [sheet_headers] + rows_out, value_input_option="USER_ENTERED")
    st.session_state["df_teachers"] = enriched
    sync_summary_sheet(enriched, sh=target_sh)
    return enriched


def append_teacher_row_safe(row_dict: dict):
    """Append කරද්දී Sheet header order එකටම match කර row එක දමයි."""
    sh = get_sheet()
    ws_t = ensure_ws(sh, TEACHERS_WS_NAME, TEACHER_COLS, rows=1500)
    sheet_headers = get_sheet_headers_safe(ws_t, TEACHER_COLS)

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

    ordered_row = align_record_to_headers(row_map, sheet_headers)
    ws_t.append_row(ordered_row, value_input_option="USER_ENTERED")

    cur_df = st.session_state.get("df_teachers", pd.DataFrame(columns=TEACHER_COLS))
    updated_df = pd.concat([cur_df, pd.DataFrame([row_map], columns=TEACHER_COLS)], ignore_index=True)
    st.session_state["df_teachers"] = updated_df
    sync_summary_sheet(updated_df, sh=sh)
