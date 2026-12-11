"""Holiday & Long Weekend Planner — Streamlit web application."""

from __future__ import annotations

import calendar
import csv
import html
import io
from datetime import date, datetime
from importlib.metadata import PackageNotFoundError, version

import streamlit as st

from planner import (
    WEEKDAY_NAMES,
    BreakSuggestion,
    HolidayEntry,
    YearPlan,
    build_month_grid,
    check_trip_overlaps,
    find_break_opportunities,
    generate_ics,
    generate_strategy_plans,
    get_country_metadata,
    get_country_options,
    load_holidays,
    rank_suggestions,
)

st.set_page_config(
    page_title="Holiday & Long Weekend Planner",
    page_icon="🗓️",
    layout="wide",
    initial_sidebar_state="expanded",
)

try:
    HOLIDAYS_PKG_VERSION = version("holidays")
except PackageNotFoundError:
    HOLIDAYS_PKG_VERSION = "installed"


def inject_styles() -> None:
    st.markdown(
        """<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');
:root {
  --ink: #0f223d;
  --muted: #5e7390;
  --line: #dbe4f0;
  --wash: #f4f7fb;
  --card: #ffffff;
  --blue: #2563eb;
  --blue-soft: #eaf1ff;
  --teal: #0f766e;
  --teal-soft: #e6f7f4;
  --amber: #b45309;
  --amber-soft: #fef3c7;
  --slate-soft: #eef2f7;
}
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; color: var(--ink); }
.stApp { background: var(--wash); }
.block-container { max-width: 1260px; padding-top: 1.5rem; padding-bottom: 3rem; }
h1, h2, h3, h4 { font-family: 'Manrope', sans-serif; letter-spacing: -0.025em; color: var(--ink); }
[data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid var(--line); }

.hero-banner {
  background: linear-gradient(135deg, #ffffff 0%, #f0f5ff 100%);
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 22px 26px;
  margin-bottom: 18px;
  box-shadow: 0 4px 16px rgba(15, 34, 61, 0.04);
}
.hero-eyebrow {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--blue);
  margin-bottom: 4px;
}
.hero-title { font-size: 1.75rem; font-weight: 800; margin: 0 0 4px 0; color: var(--ink); }
.hero-sub { color: var(--muted); font-size: 0.96rem; margin: 0; }

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}
.kpi-card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 15px 18px;
  box-shadow: 0 2px 10px rgba(15, 34, 61, 0.03);
}
.kpi-label {
  font-size: 0.74rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted);
  margin-bottom: 6px;
}
.kpi-val {
  font-family: 'Manrope', sans-serif;
  font-size: 1.45rem;
  font-weight: 800;
  color: var(--ink);
  line-height: 1.15;
}
.kpi-note { font-size: 0.82rem; color: var(--muted); margin-top: 4px; }

.trip-card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 18px 20px;
  margin-bottom: 14px;
  box-shadow: 0 3px 14px rgba(15, 34, 61, 0.035);
}
.trip-card.pinned { border-color: var(--blue); box-shadow: 0 4px 18px rgba(37, 99, 235, 0.1); }
.badge {
  display: inline-block;
  border-radius: 999px;
  padding: 4px 10px;
  font-size: 0.78rem;
  font-weight: 700;
  margin-right: 6px;
  margin-bottom: 4px;
}
.badge-blue { background: var(--blue-soft); color: #1d4ed8; }
.badge-teal { background: var(--teal-soft); color: var(--teal); }
.badge-amber { background: var(--amber-soft); color: var(--amber); }
.badge-slate { background: var(--slate-soft); color: #334155; }

.date-chip {
  display: inline-block;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  color: #1e40af;
  border-radius: 8px;
  padding: 3px 9px;
  font-size: 0.8rem;
  font-weight: 600;
  margin: 2px 4px 2px 0;
}
.hol-chip {
  display: inline-block;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #065f46;
  border-radius: 8px;
  padding: 3px 9px;
  font-size: 0.8rem;
  font-weight: 600;
  margin: 2px 4px 2px 0;
}

.legend-row { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; margin: 8px 0 12px 0; font-size: 0.82rem; color: var(--muted); }
.legend-item { display: inline-flex; align-items: center; gap: 6px; }
.legend-dot { width: 12px; height: 12px; border-radius: 4px; display: inline-block; }

.cal-wrap {
  background: #f8fafd;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 10px 12px;
}
.cal-title { font-family: 'Manrope', sans-serif; font-weight: 700; font-size: 0.86rem; margin-bottom: 6px; text-align: center; color: var(--ink); }
.cal-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 3px;
  text-align: center;
}
.cal-dow { font-size: 0.68rem; font-weight: 700; color: var(--muted); padding-bottom: 3px; }
.cal-cell {
  font-size: 0.74rem;
  font-weight: 600;
  padding: 4px 0;
  border-radius: 6px;
  line-height: 1.25;
  border: 1px solid transparent;
}
.cal-out { color: #cbd5e1; background: transparent; }
.cal-workday { color: #334155; background: #ffffff; }
.cal-weekend { color: #475569; background: #e2e8f0; }
.cal-holiday { color: #065f46; background: #a7f3d0; font-weight: 700; }
.cal-leave { color: #ffffff; background: #2563eb; font-weight: 700; }
.cal-intrip { box-shadow: inset 0 0 0 1.5px #1e3a8a; }

.year-cal-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.strategy-card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 15px;
  padding: 16px 18px;
  height: 100%;
}

.data-table-wrap {
  overflow-x: auto;
  background: #ffffff;
  border: 1px solid var(--line);
  border-radius: 14px;
  box-shadow: 0 2px 10px rgba(15, 34, 61, 0.03);
  margin-bottom: 14px;
}
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.86rem;
  text-align: left;
}
.data-table th {
  background: #f8fafd;
  color: var(--muted);
  font-size: 0.74rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  padding: 10px 14px;
  border-bottom: 1px solid var(--line);
  white-space: nowrap;
}
.data-table td {
  padding: 10px 14px;
  border-bottom: 1px solid #eef2f7;
  color: var(--ink);
  vertical-align: top;
}
.data-table tr:last-child td { border-bottom: none; }
.data-table tbody tr:hover td { background: #f8fafd; }

.month-chart {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 8px;
  align-items: end;
  background: #ffffff;
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 18px 14px 12px 14px;
  margin-bottom: 18px;
}
.month-bar-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}
.month-bar-track {
  width: 100%;
  max-width: 34px;
  height: 120px;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: #f1f5f9;
  border-radius: 8px;
  overflow: hidden;
}
.month-bar-fill {
  width: 100%;
  background: linear-gradient(180deg, #3b82f6 0%, #2563eb 100%);
  border-radius: 6px 6px 0 0;
}
.month-bar-count { font-size: 0.78rem; font-weight: 700; color: var(--ink); }
.month-bar-label { font-size: 0.74rem; font-weight: 600; color: var(--muted); }
@media (max-width: 640px) {
  .month-chart { grid-template-columns: repeat(6, minmax(0, 1fr)); }
}

.footer-note {
  margin-top: 28px;
  padding: 14px 18px;
  background: #ffffff;
  border: 1px solid var(--line);
  border-radius: 12px;
  font-size: 0.84rem;
  color: var(--muted);
}

@media (max-width: 980px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .year-cal-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 600px) {
  .kpi-grid { grid-template-columns: 1fr; }
  .year-cal-grid { grid-template-columns: 1fr; }
  .hero-title { font-size: 1.4rem; }
}
</style>""",
        unsafe_allow_html=True,
    )


def render_legend_html() -> str:
    return (
        '<div class="legend-row">'
        '<span class="legend-item"><span class="legend-dot" style="background:#2563eb"></span>Recommended Leave</span>'
        '<span class="legend-item"><span class="legend-dot" style="background:#a7f3d0;border:1px solid #059669"></span>Public / Custom Holiday</span>'
        '<span class="legend-item"><span class="legend-dot" style="background:#e2e8f0"></span>Weekend</span>'
        '<span class="legend-item"><span class="legend-dot" style="background:#ffffff;border:1px solid #cbd5e1"></span>Workday</span>'
        '<span class="legend-item"><span class="legend-dot" style="background:#f8fafd;border:1.5px solid #1e3a8a"></span>Trip Span</span>'
        "</div>"
    )


def render_month_calendar_html(
    year: int,
    month: int,
    holiday_map: dict[date, list[str]],
    weekend_days: set[int],
    leave_dates: set[date],
    highlight_range: tuple[date, date] | None = None,
) -> str:
    weeks = build_month_grid(year, month, holiday_map, weekend_days, leave_dates, highlight_range)
    title = f"{calendar.month_name[month]} {year}"
    cells = ['<div class="cal-dow">M</div><div class="cal-dow">T</div><div class="cal-dow">W</div><div class="cal-dow">T</div><div class="cal-dow">F</div><div class="cal-dow">S</div><div class="cal-dow">S</div>']
    for week in weeks:
        for cell in week:
            if not cell["in_month"]:
                cells.append(f'<div class="cal-cell cal-out">{cell["day"]}</div>')
                continue
            cls = f"cal-{cell['kind']}"
            if cell["in_trip"]:
                cls += " cal-intrip"
            tip_parts = [cell["date"].strftime("%a, %b %d, %Y")]
            if cell["kind"] == "leave":
                tip_parts.append("Take Leave")
            if cell["holiday_names"]:
                tip_parts.append("Holiday: " + ", ".join(cell["holiday_names"]))
            elif cell["kind"] == "weekend":
                tip_parts.append("Weekend")
            tooltip = html.escape(" · ".join(tip_parts))
            cells.append(f'<div class="cal-cell {cls}" title="{tooltip}">{cell["day"]}</div>')
    return f'<div class="cal-wrap"><div class="cal-title">{html.escape(title)}</div><div class="cal-grid">{"".join(cells)}</div></div>'


def render_trip_calendar_html(
    trip: BreakSuggestion,
    holiday_map: dict[date, list[str]],
    weekend_days: set[int],
) -> str:
    months: list[tuple[int, int]] = []
    curr_y, curr_m = trip.start_date.year, trip.start_date.month
    while (curr_y, curr_m) <= (trip.end_date.year, trip.end_date.month):
        months.append((curr_y, curr_m))
        if curr_m == 12:
            curr_y += 1
            curr_m = 1
        else:
            curr_m += 1

    # Cap inline preview to 2 months side-by-side cleanly; rare >2 month trips still show start/end
    leave_set = set(trip.leave_dates)
    blocks = [
        render_month_calendar_html(
            y, m, holiday_map, weekend_days, leave_set, highlight_range=(trip.start_date, trip.end_date)
        )
        for y, m in months
    ]
    cols = "repeat(2, minmax(0, 1fr))" if len(blocks) > 1 else "1fr"
    return f'<div style="display:grid;grid-template-columns:{cols};gap:10px">{"".join(blocks)}</div>'


def parse_custom_holidays(raw_text: str) -> tuple[dict[date, str], list[str]]:
    parsed: dict[date, str] = {}
    errors: list[str] = []
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if ":" in stripped:
            dt_part, name_part = stripped.split(":", 1)
        elif "," in stripped:
            dt_part, name_part = stripped.split(",", 1)
        else:
            dt_part, name_part = stripped, "Custom Holiday"
        try:
            dt = datetime.strptime(dt_part.strip(), "%Y-%m-%d").date()
            parsed[dt] = name_part.strip() or "Custom Holiday"
        except ValueError:
            errors.append(stripped)
    return parsed, errors


def parse_blocked_dates(raw_text: str) -> tuple[set[date], list[str]]:
    blocked: set[date] = set()
    errors: list[str] = []
    for token in raw_text.replace(",", "\n").splitlines():
        stripped = token.strip()
        if not stripped:
            continue
        try:
            blocked.add(datetime.strptime(stripped, "%Y-%m-%d").date())
        except ValueError:
            errors.append(stripped)
    return blocked, errors


def fmt_range(start: date, end: date) -> str:
    if start.year == end.year:
        return f"{start.strftime('%a, %b %d')} – {end.strftime('%a, %b %d, %Y')}"
    return f"{start.strftime('%a, %b %d, %Y')} – {end.strftime('%a, %b %d, %Y')}"


def render_table(rows: list[dict], empty_msg: str = "No records to display.") -> None:
    """Render responsive HTML tables without requiring pandas or native DLL extensions."""
    if not rows:
        st.info(empty_msg)
        return
    headers = list(rows[0].keys())
    th_html = "".join(f"<th>{html.escape(str(col))}</th>" for col in headers)
    tr_html = []
    for row in rows:
        tds = "".join(f"<td>{html.escape(str(row.get(col, '')))}</td>" for col in headers)
        tr_html.append(f"<tr>{tds}</tr>")
    st.markdown(
        f'<div class="data-table-wrap"><table class="data-table"><thead><tr>{th_html}</tr></thead><tbody>{"".join(tr_html)}</tbody></table></div>',
        unsafe_allow_html=True,
    )


def rows_to_csv(rows: list[dict]) -> str:
    """Serialize a list of uniform dictionaries to CSV without pandas."""
    if not rows:
        return ""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def main() -> None:
    inject_styles()

    if "pinned_ids" not in st.session_state:
        st.session_state.pinned_ids = set()

    country_options = get_country_options()
    country_codes = [c[0] for c in country_options]
    country_labels = {c[0]: c[1] for c in country_options}
    default_country_idx = country_codes.index("US") if "US" in country_codes else 0

    default_year = date.today().year + 1 if date.today().month >= 11 else date.today().year

    with st.sidebar:
        st.markdown("## 🗓️ Planner Settings")
        st.caption("Configure your location, leave budget, and preferences.")

        selected_country = st.selectbox(
            "Country",
            options=country_codes,
            index=default_country_idx,
            format_func=lambda code: country_labels.get(code, code),
            key="country_select",
        )

        meta = get_country_metadata(selected_country)
        subdiv_options = [s[0] for s in meta["subdivisions"]]
        subdiv_labels = {s[0]: s[1] for s in meta["subdivisions"]}
        selected_subdiv = st.selectbox(
            "Region / State / Province",
            options=subdiv_options,
            index=0,
            format_func=lambda code: subdiv_labels.get(code, code),
            key=f"subdiv_{selected_country}",
            help="Regional holidays vary by state, province, or territory where supported.",
        )

        col_yr, col_lv = st.columns(2)
        with col_yr:
            selected_year = int(
                st.number_input("Year", min_value=2020, max_value=2035, value=default_year, step=1)
            )
        with col_lv:
            available_leave = int(
                st.number_input("Leave days", min_value=0, max_value=60, value=12, step=1)
            )

        st.divider()
        st.markdown("### Preferences")

        strategy_options = {
            "efficiency": "Smart Bridge (Best Multiplier)",
            "max_days": "Maximum Total Days Off",
            "longest_single": "Longest Vacations First",
            "quick_breaks": "Frequent Long Weekends (1–3 leave)",
        }
        preferred_strategy = st.selectbox(
            "Optimization Goal",
            options=list(strategy_options.keys()),
            format_func=lambda k: strategy_options[k],
            index=0,
        )

        max_leave_per_trip = st.slider(
            "Max leave days per single break",
            min_value=1,
            max_value=15,
            value=5,
            help="Limits how many leave days can be spent on a single continuous trip.",
        )
        min_break_days = st.slider(
            "Minimum break length (days)",
            min_value=3,
            max_value=10,
            value=3,
        )
        min_gap_days = st.slider(
            "Minimum days between planned trips",
            min_value=0,
            max_value=30,
            value=7,
            help="Used by the full-year optimizer to space out breaks.",
        )

        holiday_connected_only = st.checkbox(
            "Require at least 1 holiday per leave break",
            value=True,
            help="When checked, avoids suggesting ordinary 5-day Mon–Fri leave weeks with no public holiday.",
        )
        include_natural = st.checkbox("Include natural 0-leave long weekends", value=True)
        include_observed = st.checkbox(
            "Include observed / substitute holidays",
            value=True,
            help="Includes holidays shifted to Friday/Monday when falling on a weekend (where applicable).",
        )
        bridge_across_years = st.checkbox(
            "Allow Dec/Jan year-boundary bridges",
            value=True,
            help="Allows free weekends/holidays in late Dec or early Jan to extend breaks while using only this year's leave.",
        )

        supported_cats = meta["supported_categories"]
        if len(supported_cats) > 1:
            default_cats = [meta["default_category"]] if meta["default_category"] in supported_cats else [supported_cats[0]]
            selected_categories = tuple(
                st.multiselect(
                    "Holiday categories",
                    options=list(supported_cats),
                    default=default_cats,
                    help="Some countries distinguish public, government, bank, or optional holidays.",
                )
            )
            if not selected_categories:
                selected_categories = tuple(default_cats)
        else:
            selected_categories = tuple(supported_cats)

        with st.expander("Weekend & Advanced Filters"):
            default_wknd = sorted(meta["default_weekend"])
            selected_wknd = st.multiselect(
                "Weekend days",
                options=list(range(7)),
                default=default_wknd,
                format_func=lambda idx: WEEKDAY_NAMES[idx],
                key=f"wknd_{selected_country}",
                help="Auto-detected from the selected country; adjust if your workweek differs.",
            )
            weekend_days = set(selected_wknd)

            excluded_months = set(
                st.multiselect(
                    "Exclude months from leave suggestions",
                    options=list(range(1, 13)),
                    default=[],
                    format_func=lambda m: calendar.month_abbr[m],
                )
            )
            custom_hol_raw = st.text_area(
                "Custom / company holidays (YYYY-MM-DD: Name)",
                placeholder="2027-07-02: Company Wellness Day",
                height=72,
            )
            blocked_raw = st.text_area(
                "Unavailable / blackout dates (YYYY-MM-DD)",
                placeholder="2027-03-15",
                height=64,
            )

    custom_holidays, custom_errs = parse_custom_holidays(custom_hol_raw)
    blocked_dates, blocked_errs = parse_blocked_dates(blocked_raw)
    if custom_errs:
        st.sidebar.warning(f"Ignored invalid custom holiday line(s): {', '.join(custom_errs)}")
    if blocked_errs:
        st.sidebar.warning(f"Ignored invalid blackout date(s): {', '.join(blocked_errs)}")

    # Reset pinned trips if country/year context changes
    context_key = f"{selected_country}|{selected_subdiv}|{selected_year}"
    if st.session_state.get("last_context_key") != context_key:
        st.session_state.pinned_ids = set()
        st.session_state.last_context_key = context_key

    holiday_map, holiday_entries, resolved_weekend = load_holidays(
        country_code=selected_country,
        year=selected_year,
        subdiv=selected_subdiv or None,
        observed=include_observed,
        categories=selected_categories,
        weekend_days=weekend_days,
        custom_holidays=custom_holidays,
        bridge_across_years=bridge_across_years,
    )

    suggestions = find_break_opportunities(
        year=selected_year,
        holiday_map=holiday_map,
        weekend_days=resolved_weekend,
        available_leave=available_leave,
        max_leave_per_trip=max_leave_per_trip,
        min_break_days=min_break_days,
        include_natural=include_natural,
        holiday_connected_only=holiday_connected_only,
        bridge_across_years=bridge_across_years,
        excluded_dates=blocked_dates,
        excluded_months=excluded_months,
    )

    strategy_plans = generate_strategy_plans(
        suggestions=suggestions,
        available_leave=available_leave,
        min_gap_days=min_gap_days,
    )
    plan_by_key = {p.strategy_key: p for p in strategy_plans}
    active_plan: YearPlan = plan_by_key[preferred_strategy]

    suggestion_by_id = {s.id: s for s in suggestions}
    # Clean out any stale pinned IDs that no longer exist under current filters
    st.session_state.pinned_ids = {pid for pid in st.session_state.pinned_ids if pid in suggestion_by_id}
    pinned_trips = sorted(
        [suggestion_by_id[pid] for pid in st.session_state.pinned_ids],
        key=lambda t: t.start_date,
    )

    region_text = subdiv_labels.get(selected_subdiv, "All regions")
    location_label = f"{country_labels.get(selected_country, selected_country)}" + (
        f" · {region_text}" if selected_subdiv else ""
    )

    st.markdown(
        f"""<div class="hero-banner">
<div class="hero-eyebrow">Holiday &amp; Long Weekend Planner</div>
<h1 class="hero-title">{html.escape(location_label)} · {selected_year}</h1>
<p class="hero-sub">Discover the smartest leave dates to unlock extended breaks, preview trip calendars, and compare full-year strategies for your {available_leave}-day leave budget.</p>
</div>""",
        unsafe_allow_html=True,
    )

    workday_holidays = sum(1 for h in holiday_entries if not h.is_weekend)
    weekend_holidays = len(holiday_entries) - workday_holidays

    st.markdown(
        f"""<div class="kpi-grid">
<div class="kpi-card">
  <div class="kpi-label">Public Holidays ({selected_year})</div>
  <div class="kpi-val">{len(holiday_entries)}</div>
  <div class="kpi-note">{workday_holidays} on workdays · {weekend_holidays} on weekends</div>
</div>
<div class="kpi-card">
  <div class="kpi-label">Optimized Breaks</div>
  <div class="kpi-val">{len(active_plan.trips)} planned + {len(active_plan.natural_breaks)} free</div>
  <div class="kpi-note">Goal: {html.escape(active_plan.strategy_name)}</div>
</div>
<div class="kpi-card">
  <div class="kpi-label">Total Days Off (Plan)</div>
  <div class="kpi-val">{active_plan.total_days_off_all} days</div>
  <div class="kpi-note">Longest stretch: {active_plan.longest_break} days · {active_plan.avg_efficiency:.2f}× avg return</div>
</div>
<div class="kpi-card">
  <div class="kpi-label">Leave Budget Used</div>
  <div class="kpi-val">{active_plan.total_leave_used} / {available_leave}</div>
  <div class="kpi-note">{active_plan.leave_remaining} leave days remaining · {len(pinned_trips)} pinned</div>
</div>
</div>""",
        unsafe_allow_html=True,
    )

    tab_breaks, tab_compare, tab_calendar, tab_holidays = st.tabs(
        [
            "✨ Best Breaks & Suggestions",
            "⚖️ Compare Plans & My Itinerary",
            "📅 Full-Year Calendar",
            "🏛️ Public Holidays & Data Notes",
        ]
    )

    # ------------------------------------------------------------------
    # TAB 1: BEST BREAKS & SUGGESTIONS
    # ------------------------------------------------------------------
    with tab_breaks:
        if available_leave == 0:
            st.info(
                "Your available leave days are set to **0**, so only natural 0-leave long weekends are shown. "
                "Increase **Leave days** in the sidebar to see bridge suggestions."
            )

        with st.container():
            st.markdown(f"### Recommended {selected_year} Plan: {active_plan.strategy_name}")
            st.caption(active_plan.description)
            c_btn1, c_btn2 = st.columns([1.2, 3])
            with c_btn1:
                if active_plan.trips and st.button("Pin this recommended plan to My Itinerary", type="primary", key="adopt_active_plan"):
                    st.session_state.pinned_ids = {t.id for t in active_plan.trips}
                    st.rerun()
            with c_btn2:
                st.markdown(render_legend_html(), unsafe_allow_html=True)

            if active_plan.trips:
                for idx, trip in enumerate(active_plan.trips, start=1):
                    _render_trip_card(
                        trip=trip,
                        holiday_map=holiday_map,
                        weekend_days=resolved_weekend,
                        key_prefix=f"rec_{idx}",
                        badge_label=f"Recommended #{idx}",
                    )
            else:
                st.warning(
                    "No leave-bridged breaks matched your current filters. Try increasing **Max leave days per single break**, "
                    "lowering **Minimum break length**, or unchecking **Require at least 1 holiday per leave break**."
                )

        st.divider()
        st.markdown("### All Break Opportunities")
        ctrl1, ctrl2, ctrl3 = st.columns([2, 1.5, 1.5])
        with ctrl1:
            sort_mode = st.selectbox(
                "Sort opportunities by",
                options=["efficiency", "longest_single", "max_net_gain", "fewest_leave", "chronological"],
                format_func=lambda k: {
                    "efficiency": "Highest Leave Multiplier (Days off ÷ Leave)",
                    "longest_single": "Longest Total Break",
                    "max_net_gain": "Most Free Bonus Days Unlocked",
                    "fewest_leave": "Fewest Leave Days Required",
                    "chronological": "Earliest Date First",
                }[k],
            )
        with ctrl2:
            filter_type = st.selectbox(
                "Show",
                options=["leave_only", "all", "natural_only"],
                format_func=lambda k: {
                    "leave_only": "Leave-bridged breaks",
                    "all": "All (leave + natural)",
                    "natural_only": "Natural 0-leave weekends only",
                }[k],
            )
        with ctrl3:
            month_filter = st.selectbox(
                "Filter by start month",
                options=[0] + list(range(1, 13)),
                format_func=lambda m: "All months" if m == 0 else calendar.month_name[m],
            )

        filtered = list(suggestions)
        if filter_type == "leave_only":
            filtered = [s for s in filtered if not s.is_natural]
        elif filter_type == "natural_only":
            filtered = [s for s in filtered if s.is_natural]
        if month_filter != 0:
            filtered = [s for s in filtered if s.start_date.month == month_filter]

        ranked = rank_suggestions(filtered, sort_mode)
        st.caption(f"Showing {min(len(ranked), 25)} of {len(ranked)} matching break opportunities.")
        if not ranked:
            st.info("No opportunities match the selected filter.")
        else:
            for idx, trip in enumerate(ranked[:25], start=1):
                _render_trip_card(
                    trip=trip,
                    holiday_map=holiday_map,
                    weekend_days=resolved_weekend,
                    key_prefix=f"opp_{idx}_{sort_mode}",
                )

    # ------------------------------------------------------------------
    # TAB 2: COMPARE PLANS & MY ITINERARY
    # ------------------------------------------------------------------
    with tab_compare:
        st.markdown("### Compare Full-Year Strategies")
        st.caption("Compare four automated ways to spend your leave budget across the year, or customize your own itinerary below.")

        comp_rows = [
            {
                "Strategy": p.strategy_name,
                "Leave Used": f"{p.total_leave_used} / {available_leave}",
                "Leave Left": p.leave_remaining,
                "Planned Trips": len(p.trips),
                "Bonus Natural Weekends": len(p.natural_breaks),
                "Total Days Off": p.total_days_off_all,
                "Longest Break": f"{p.longest_break} days",
                "Avg Multiplier": f"{p.avg_efficiency:.2f}×" if p.total_leave_used else "—",
            }
            for p in strategy_plans
        ]
        render_table(comp_rows)

        strat_cols = st.columns(2)
        for idx, plan in enumerate(strategy_plans):
            with strat_cols[idx % 2]:
                trip_lines = "".join(
                    f"<div style='padding:6px 0;border-bottom:1px solid #eef2f7;font-size:0.86rem'>"
                    f"<strong>{html.escape(fmt_range(t.start_date, t.end_date))}</strong><br>"
                    f"<span style='color:#5e7390'>{t.total_days} days off · {t.leave_days} leave "
                    f"({', '.join(d.strftime('%b %d') for d in t.leave_dates)})</span></div>"
                    for t in plan.trips
                ) or "<div style='color:#5e7390;font-size:0.86rem'>No leave trips fit current filters.</div>"

                st.markdown(
                    f"""<div class="strategy-card">
<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
  <h4 style="margin:0">{html.escape(plan.strategy_name)}</h4>
  <span class="badge badge-blue">{plan.total_days_off_all} total days off</span>
</div>
<p style="color:#5e7390;font-size:0.84rem;margin:6px 0 10px 0">{html.escape(plan.description)}</p>
<div style="margin-bottom:8px">
  <span class="badge badge-teal">{plan.total_leave_used} leave used</span>
  <span class="badge badge-slate">Longest: {plan.longest_break}d</span>
  <span class="badge badge-amber">{plan.avg_efficiency:.2f}× avg</span>
</div>
{trip_lines}
</div>""",
                    unsafe_allow_html=True,
                )
                if plan.trips and st.button(f"Load '{plan.strategy_name}' into My Itinerary", key=f"load_strat_{plan.strategy_key}"):
                    st.session_state.pinned_ids = {t.id for t in plan.trips}
                    st.rerun()

        st.divider()
        st.markdown("### My Custom Itinerary (Pinned Trips)")
        if not pinned_trips:
            st.info(
                "You haven't pinned any trips yet. Use **Pin to My Plan** on any suggestion in the **Best Breaks** tab, "
                "or click **Load into My Itinerary** on a strategy above."
            )
        else:
            custom_leave = sum(t.leave_days for t in pinned_trips)
            custom_days_off = sum(t.total_days for t in pinned_trips)
            overlaps = check_trip_overlaps(pinned_trips)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Pinned Trips", len(pinned_trips))
            m2.metric("Leave Days Used", f"{custom_leave} / {available_leave}", delta=f"{available_leave - custom_leave} left")
            m3.metric("Total Days Off", f"{custom_days_off} days")
            m4.metric(
                "Avg Return",
                f"{(custom_days_off / custom_leave):.2f}×" if custom_leave else "Natural",
            )

            if custom_leave > available_leave:
                st.error(
                    f"Your pinned trips require **{custom_leave} leave days**, which exceeds your **{available_leave}-day** budget by {custom_leave - available_leave} day(s)."
                )
            if overlaps:
                pair_txt = "; ".join(
                    f"({fmt_range(a.start_date, a.end_date)} overlaps {fmt_range(b.start_date, b.end_date)})"
                    for a, b in overlaps
                )
                st.warning(f"Overlapping trips detected: {pair_txt}")

            pinned_rows = [
                {
                    "Start": t.start_date.isoformat(),
                    "End": t.end_date.isoformat(),
                    "Total Days Off": t.total_days,
                    "Leave Required": t.leave_days,
                    "Multiplier": f"{t.efficiency:.2f}×" if t.leave_days else "Free",
                    "Leave Dates": ", ".join(d.strftime("%Y-%m-%d") for d in t.leave_dates) or "None",
                    "Holidays": ", ".join(t.holiday_names) or "Weekend bridge",
                }
                for t in pinned_trips
            ]
            render_table(pinned_rows)

            dl1, dl2, dl3 = st.columns([1.2, 1.2, 2])
            with dl1:
                ics_data = generate_ics(pinned_trips, plan_title=f"{selected_country} {selected_year} Long Weekend Plan")
                st.download_button(
                    "📥 Export Calendar (.ics)",
                    data=ics_data,
                    file_name=f"holiday_plan_{selected_country}_{selected_year}.ics",
                    mime="text/calendar",
                )
            with dl2:
                st.download_button(
                    "📄 Download Summary (.csv)",
                    data=rows_to_csv(pinned_rows),
                    file_name=f"holiday_plan_{selected_country}_{selected_year}.csv",
                    mime="text/csv",
                )
            with dl3:
                if st.button("Clear all pinned trips", key="clear_pinned"):
                    st.session_state.pinned_ids = set()
                    st.rerun()

    # ------------------------------------------------------------------
    # TAB 3: FULL-YEAR CALENDAR
    # ------------------------------------------------------------------
    with tab_calendar:
        st.markdown(f"### {selected_year} Year-at-a-Glance Calendar")
        cal_source = st.radio(
            "Highlight leave dates from:",
            options=["recommended", "custom"],
            format_func=lambda k: (
                f"Recommended Plan ({active_plan.strategy_name})"
                if k == "recommended"
                else f"My Custom Itinerary ({len(pinned_trips)} pinned)"
            ),
            horizontal=True,
        )
        cal_trips = active_plan.trips if cal_source == "recommended" else pinned_trips
        leave_highlight = {d for t in cal_trips for d in t.leave_dates}
        st.markdown(render_legend_html(), unsafe_allow_html=True)

        month_blocks = [
            render_month_calendar_html(selected_year, m, holiday_map, resolved_weekend, leave_highlight)
            for m in range(1, 13)
        ]
        st.markdown(f'<div class="year-cal-grid">{"".join(month_blocks)}</div>', unsafe_allow_html=True)

        if cal_trips:
            ics_cal = generate_ics(cal_trips, plan_title=f"{selected_country} {selected_year} Holiday Plan")
            st.markdown("<div style='margin-top:14px'></div>", unsafe_allow_html=True)
            st.download_button(
                "📥 Download Highlighted Plan (.ics)",
                data=ics_cal,
                file_name=f"year_plan_{selected_country}_{selected_year}.ics",
                mime="text/calendar",
                key="dl_ics_year_cal",
            )

    # ------------------------------------------------------------------
    # TAB 4: PUBLIC HOLIDAYS & DATA NOTES
    # ------------------------------------------------------------------
    with tab_holidays:
        st.markdown(f"### Public Holidays in {location_label} ({selected_year})")
        if not holiday_entries:
            st.warning("No public holidays returned for this combination of country, region, year, and categories.")
        else:
            search_hol = st.text_input("Search holidays by name or month", placeholder="e.g. Independence, Dec, Monday")
            hol_rows = []
            for h in holiday_entries:
                day_type = "Weekend" if h.is_weekend else "Workday (Bridgeable)"
                row = {
                    "Date": h.date.isoformat(),
                    "Day": h.date.strftime("%A"),
                    "Month": h.date.strftime("%B"),
                    "Holiday": h.name,
                    "Falls On": day_type,
                    "Observed": "Yes" if h.is_observed else "No",
                    "Source Type": "Custom" if h.is_custom else h.category,
                }
                if search_hol:
                    q = search_hol.strip().lower()
                    if not (q in row["Holiday"].lower() or q in row["Month"].lower() or q in row["Day"].lower()):
                        continue
                hol_rows.append(row)

            render_table(hol_rows, empty_msg="No holidays match your search filter.")

            # Monthly distribution chart (pure HTML/CSS, preserves Jan-Dec order without pandas)
            month_order = [calendar.month_abbr[m] for m in range(1, 13)]
            month_counts = {abbr: 0 for abbr in month_order}
            for h in holiday_entries:
                month_counts[calendar.month_abbr[h.date.month]] += 1
            max_count = max(month_counts.values(), default=1) or 1
            bars_html = []
            for abbr in month_order:
                cnt = month_counts[abbr]
                pct = int(round((cnt / max_count) * 100)) if cnt > 0 else 0
                bars_html.append(
                    f'<div class="month-bar-col" title="{abbr}: {cnt} holiday(s)">'
                    f'<div class="month-bar-count">{cnt}</div>'
                    f'<div class="month-bar-track"><div class="month-bar-fill" style="height:{pct}%"></div></div>'
                    f'<div class="month-bar-label">{abbr}</div>'
                    f"</div>"
                )
            st.markdown("#### Holidays by Month")
            st.markdown(f'<div class="month-chart">{"".join(bars_html)}</div>', unsafe_allow_html=True)

        st.markdown("### Data Source & Limitations")
        st.markdown(
            f"""
- **Source**: Public holiday schedules are generated using the open-source Python [`holidays`](https://github.com/vacanza/python-holidays) package (version `{HOLIDAYS_PKG_VERSION}`), covering 250 countries and regional subdivisions.
- **Regional & Workplace Differences**: Municipal, industry-specific, school, and company-specific holidays are not included unless you add them under **Weekend & Advanced Filters → Custom / company holidays**.
- **Lunar, Religious & Future-Year Estimates**: Holidays determined by lunar sightings or astronomical calculations (e.g., Islamic, Hindu, Buddhist, Hebrew, or East Asian lunisolar festivals) may be marked as estimated or shift by 1–2 days upon official government announcement—especially for future years.
- **Observed / Substitute Rules**: Whether a weekend holiday shifts to Friday or Monday depends on national labor law and employer policy; you can toggle **Include observed / substitute holidays** in the sidebar.
- **Verification**: Always confirm final dates against official government gazettes and your HR/employer leave policy before booking non-refundable travel.
"""
        )

    st.markdown(
        f"""<div class="footer-note">
<strong>Data Source &amp; Limitations:</strong> Holiday data is sourced from the Python <code>holidays</code> library (v{html.escape(HOLIDAYS_PKG_VERSION)}).
Regional observances, employer policies, weekend-shift rules, and lunar/estimated religious dates for future years may vary from official final decrees. Always verify with official sources and your HR calendar before booking.
</div>""",
        unsafe_allow_html=True,
    )


def _render_trip_card(
    trip: BreakSuggestion,
    holiday_map: dict[date, list[str]],
    weekend_days: set[int],
    key_prefix: str,
    badge_label: str | None = None,
) -> None:
    is_pinned = trip.id in st.session_state.pinned_ids
    card_cls = "trip-card pinned" if is_pinned else "trip-card"
    date_title = fmt_range(trip.start_date, trip.end_date)

    badges = []
    if badge_label:
        badges.append(f'<span class="badge badge-blue">{html.escape(badge_label)}</span>')
    if trip.is_natural:
        badges.append('<span class="badge badge-teal">0 leave days · Natural break</span>')
    else:
        badges.append(f'<span class="badge badge-blue">{trip.leave_days} leave → {trip.total_days} days off</span>')
        badges.append(f'<span class="badge badge-amber">{trip.efficiency:.2f}× return (+{trip.net_gain} free days)</span>')
    if trip.spans_cross_year:
        badges.append('<span class="badge badge-slate">Cross-year bridge</span>')

    leave_chips = (
        "".join(f'<span class="date-chip">{d.strftime("%a, %b %d")}</span>' for d in trip.leave_dates)
        if trip.leave_dates
        else '<span style="color:#5e7390;font-size:0.86rem">None needed</span>'
    )
    hol_chips = (
        "".join(f'<span class="hol-chip">{html.escape(name)}</span>' for name in trip.holiday_names)
        if trip.holiday_names
        else '<span style="color:#5e7390;font-size:0.86rem">Weekend bridge only</span>'
    )

    with st.container():
        left_col, right_col = st.columns([1.35, 1.0])
        with left_col:
            st.markdown(
                f"""<div class="{card_cls}">
<div style="margin-bottom:6px">{"".join(badges)}</div>
<h4 style="margin:0 0 8px 0">{html.escape(date_title)}</h4>
<div style="font-size:0.86rem;color:#5e7390;margin-bottom:10px">
  Breakdown: <strong>{trip.total_days}</strong> total days off =
  <strong>{trip.leave_days}</strong> leave +
  <strong>{trip.holiday_days}</strong> holiday +
  <strong>{trip.weekend_days}</strong> weekend
</div>
<div style="font-size:0.78rem;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#5e7390;margin-bottom:4px">Take leave on</div>
<div style="margin-bottom:10px">{leave_chips}</div>
<div style="font-size:0.78rem;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#5e7390;margin-bottom:4px">Holidays included</div>
<div>{hol_chips}</div>
</div>""",
                unsafe_allow_html=True,
            )
            btn_label = "✓ Pinned to My Plan (click to remove)" if is_pinned else "+ Pin to My Plan"
            if st.button(btn_label, key=f"pin_{key_prefix}_{trip.id}"):
                if is_pinned:
                    st.session_state.pinned_ids.discard(trip.id)
                else:
                    st.session_state.pinned_ids.add(trip.id)
                st.rerun()
        with right_col:
            st.markdown(render_trip_calendar_html(trip, holiday_map, weekend_days), unsafe_allow_html=True)


if __name__ == "__main__":
    main()
