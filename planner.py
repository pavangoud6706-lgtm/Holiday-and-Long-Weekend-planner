"""Core holiday loading, break discovery, and leave optimization logic."""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

import holidays

WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class HolidayEntry:
    """Represents a single public/custom holiday date."""

    date: date
    name: str
    is_observed: bool
    is_weekend: bool
    category: str
    is_custom: bool = False


@dataclass(frozen=True)
class BreakSuggestion:
    """A contiguous break opportunity (natural or leave-bridged)."""

    id: str
    start_date: date
    end_date: date
    total_days: int
    leave_days: int
    weekend_days: int
    holiday_days: int
    leave_dates: tuple[date, ...]
    holiday_dates: tuple[date, ...]
    holiday_names: tuple[str, ...]
    efficiency: float
    net_gain: int
    is_natural: bool
    spans_cross_year: bool


@dataclass(frozen=True)
class YearPlan:
    """An optimized full-year schedule of non-overlapping breaks."""

    strategy_key: str
    strategy_name: str
    description: str
    trips: tuple[BreakSuggestion, ...]
    natural_breaks: tuple[BreakSuggestion, ...]
    total_days_off_from_trips: int
    total_days_off_all: int
    total_leave_used: int
    leave_remaining: int
    longest_break: int
    avg_efficiency: float


def _format_country_name(raw_class_name: str) -> str:
    """Convert registry class names like 'UnitedStates' or 'DRCongo' to readable text."""
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", raw_class_name)
    minor_words = {"And", "Of", "The", "Da", "E", "De", "Et"}
    parts = spaced.split()
    formatted = [
        word.lower() if idx > 0 and word in minor_words else word
        for idx, word in enumerate(parts)
    ]
    return " ".join(formatted)


def get_country_options() -> list[tuple[str, str]]:
    """Return sorted list of (country_code, display_label) for all supported countries."""
    seen: dict[str, str] = {}
    for _, meta in holidays.registry.COUNTRIES.items():
        code = meta[1]
        if code not in seen:
            seen[code] = _format_country_name(meta[0])
    options = [(code, f"{name} ({code})") for code, name in seen.items()]
    options.sort(key=lambda item: item[1])
    return options


def get_country_metadata(country_code: str) -> dict:
    """Return supported subdivisions, categories, and default weekend weekdays for a country."""
    sample = holidays.country_holidays(country_code, years=date.today().year)
    aliases = sample.get_subdivision_aliases() or {}
    subdivisions: list[tuple[str, str]] = [("", "All / National holidays only")]
    subdiv_items: list[tuple[str, str]] = []
    for subdiv_code in sorted(sample.subdivisions):
        alias_list = aliases.get(subdiv_code, [])
        readable = alias_list[-1] if alias_list else subdiv_code
        subdiv_items.append((subdiv_code, f"{readable} ({subdiv_code})"))
    subdiv_items.sort(key=lambda x: x[1])
    subdivisions.extend(subdiv_items)

    supported_categories = tuple(getattr(sample, "supported_categories", ("public",)) or ("public",))
    default_category = getattr(sample, "default_category", "public") or "public"
    default_weekend = set(getattr(sample, "weekend", {5, 6}) or {5, 6})

    return {
        "subdivisions": subdivisions,
        "supported_categories": supported_categories,
        "default_category": default_category,
        "default_weekend": default_weekend,
    }


def _safe_country_holidays(
    country_code: str,
    years: list[int],
    subdiv: str | None,
    observed: bool,
    categories: tuple[str, ...] | None,
) -> holidays.HolidayBase:
    """Instantiate country_holidays safely handling category constraints."""
    kwargs: dict = {
        "years": years,
        "observed": observed,
    }
    if subdiv:
        kwargs["subdiv"] = subdiv
    if categories:
        kwargs["categories"] = categories
    try:
        return holidays.country_holidays(country_code, **kwargs)
    except (ValueError, KeyError):
        kwargs.pop("categories", None)
        return holidays.country_holidays(country_code, **kwargs)


def load_holidays(
    country_code: str,
    year: int,
    subdiv: str | None = None,
    observed: bool = True,
    categories: tuple[str, ...] | None = None,
    weekend_days: set[int] | None = None,
    custom_holidays: dict[date, str] | None = None,
    bridge_across_years: bool = True,
) -> tuple[dict[date, list[str]], list[HolidayEntry], set[int]]:
    """Load holiday mapping across planning horizon and structured entries for the target year."""
    years_to_load = [year - 1, year, year + 1] if bridge_across_years else [year]
    base = _safe_country_holidays(country_code, years_to_load, subdiv or None, observed, categories)
    resolved_weekend = set(weekend_days) if weekend_days is not None else set(base.weekend)

    holiday_map: dict[date, list[str]] = {}
    for dt, name in sorted(base.items(), key=lambda x: x[0]):
        holiday_map.setdefault(dt, [])
        if name not in holiday_map[dt]:
            holiday_map[dt].append(name)

    if custom_holidays:
        for dt, name in custom_holidays.items():
            clean_name = name.strip() or "Custom Holiday"
            holiday_map.setdefault(dt, [])
            if clean_name not in holiday_map[dt]:
                holiday_map[dt].append(clean_name)

    year_entries: list[HolidayEntry] = []
    for dt in sorted(holiday_map.keys()):
        if dt.year != year:
            continue
        names = holiday_map[dt]
        joined_name = " / ".join(names)
        is_obs = any("observed" in n.lower() for n in names)
        is_cust = bool(custom_holidays and dt in custom_holidays)
        cat_label = "custom" if is_cust else (", ".join(categories) if categories else "public")
        year_entries.append(
            HolidayEntry(
                date=dt,
                name=joined_name,
                is_observed=is_obs,
                is_weekend=dt.weekday() in resolved_weekend,
                category=cat_label,
                is_custom=is_cust,
            )
        )

    return holiday_map, year_entries, resolved_weekend


def _iter_dates(start: date, end: date) -> Iterable[date]:
    curr = start
    while curr <= end:
        yield curr
        curr += timedelta(days=1)


def _make_suggestion(
    start: date,
    end: date,
    holiday_map: dict[date, list[str]],
    weekend_days: set[int],
    target_year: int,
) -> BreakSuggestion:
    leave_dates: list[date] = []
    holiday_dates: list[date] = []
    holiday_names: list[str] = []
    weekend_count = 0

    for dt in _iter_dates(start, end):
        is_hol = dt in holiday_map
        is_wknd = dt.weekday() in weekend_days
        if is_hol:
            holiday_dates.append(dt)
            for n in holiday_map[dt]:
                if n not in holiday_names:
                    holiday_names.append(n)
        elif is_wknd:
            weekend_count += 1
        else:
            leave_dates.append(dt)
        if is_hol and is_wknd:
            # Count weekend days separately as non-holiday weekend or note overlap;
            # keep total_days == leave_days + holiday_days + weekend_days cleanly partitioned.
            pass

    total_days = (end - start).days + 1
    leave_days = len(leave_dates)
    holiday_days = len(holiday_dates)
    efficiency = round(total_days / leave_days, 2) if leave_days > 0 else float(total_days)
    net_gain = total_days - leave_days

    return BreakSuggestion(
        id=f"{start.isoformat()}_{end.isoformat()}",
        start_date=start,
        end_date=end,
        total_days=total_days,
        leave_days=leave_days,
        weekend_days=weekend_count,
        holiday_days=holiday_days,
        leave_dates=tuple(leave_dates),
        holiday_dates=tuple(holiday_dates),
        holiday_names=tuple(holiday_names),
        efficiency=efficiency,
        net_gain=net_gain,
        is_natural=(leave_days == 0),
        spans_cross_year=(start.year != target_year or end.year != target_year),
    )


def find_break_opportunities(
    year: int,
    holiday_map: dict[date, list[str]],
    weekend_days: set[int],
    available_leave: int,
    max_leave_per_trip: int = 9,
    min_break_days: int = 3,
    include_natural: bool = True,
    holiday_connected_only: bool = False,
    bridge_across_years: bool = True,
    excluded_dates: set[date] | None = None,
    excluded_months: set[int] | None = None,
) -> list[BreakSuggestion]:
    """Discover optimal bridge and extension break opportunities for the selected year."""
    horizon_start = date(year - 1, 12, 24) if bridge_across_years else date(year, 1, 1)
    horizon_end = date(year + 1, 1, 7) if bridge_across_years else date(year, 12, 31)
    blocked_dates = excluded_dates or set()
    blocked_months = excluded_months or set()

    # Build contiguous off-blocks (consecutive weekends and public holidays)
    off_blocks: list[tuple[date, date]] = []
    block_start: date | None = None
    prev_dt: date | None = None

    for dt in _iter_dates(horizon_start, horizon_end):
        is_off = (dt in holiday_map) or (dt.weekday() in weekend_days)
        if is_off:
            if block_start is None:
                block_start = dt
            prev_dt = dt
        else:
            if block_start is not None and prev_dt is not None:
                off_blocks.append((block_start, prev_dt))
                block_start = None
                prev_dt = None
    if block_start is not None and prev_dt is not None:
        off_blocks.append((block_start, prev_dt))

    leave_cap = min(max_leave_per_trip, available_leave)
    seen_spans: set[tuple[date, date]] = set()
    candidates: list[BreakSuggestion] = []

    def _is_valid_leave_set(leave_dts: tuple[date, ...]) -> bool:
        for d in leave_dts:
            if d.year != year:
                return False
            if d in blocked_dates or d.month in blocked_months:
                return False
        return True

    def _try_add(start: date, end: date) -> None:
        if (start, end) in seen_spans:
            return
        if start.year != year and end.year != year:
            return
        total_days = (end - start).days + 1
        if total_days < min_break_days:
            return

        suggestion = _make_suggestion(start, end, holiday_map, weekend_days, year)
        if suggestion.leave_days == 0:
            if not include_natural or suggestion.total_days < max(3, min_break_days):
                return
            if not any(d.year == year for d in _iter_dates(start, end)):
                return
            if any(d.month in blocked_months for d in _iter_dates(start, end)):
                return
        else:
            if suggestion.leave_days > leave_cap:
                return
            if not _is_valid_leave_set(suggestion.leave_dates):
                return
            if holiday_connected_only and suggestion.holiday_days == 0:
                return

        seen_spans.add((start, end))
        candidates.append(suggestion)

    # 1. Natural off-blocks & bridges between pairs of off-blocks
    for i, (b_start, b_end) in enumerate(off_blocks):
        _try_add(b_start, b_end)

        # Also consider extending a holiday-containing off-block by 1-2 workdays on one edge
        # (catches cases like taking Thu before a Fri-Sat-Sun holiday weekend -> 4 days for 1 leave).
        if leave_cap >= 1 and any(d in holiday_map for d in _iter_dates(b_start, b_end)):
            prev_end = off_blocks[i - 1][1] if i > 0 else horizon_start - timedelta(days=1)
            next_start = off_blocks[i + 1][0] if i + 1 < len(off_blocks) else horizon_end + timedelta(days=1)

            for ext in (1, 2):
                if ext > leave_cap:
                    break
                ext_left = b_start - timedelta(days=ext)
                if ext_left > prev_end and ext_left >= horizon_start:
                    _try_add(ext_left, b_end)
                ext_right = b_end + timedelta(days=ext)
                if ext_right < next_start and ext_right <= horizon_end:
                    _try_add(b_start, ext_right)

        for j in range(i + 1, len(off_blocks)):
            span_start = b_start
            span_end = off_blocks[j][1]
            # Fast workday count before building full dataclass
            workdays = sum(
                1
                for d in _iter_dates(span_start, span_end)
                if d not in holiday_map and d.weekday() not in weekend_days
            )
            if workdays > leave_cap:
                break
            _try_add(span_start, span_end)

    return candidates


def rank_suggestions(suggestions: list[BreakSuggestion], strategy: str = "efficiency") -> list[BreakSuggestion]:
    """Sort break suggestions according to user preference strategy."""
    if strategy == "longest_single":
        return sorted(
            suggestions,
            key=lambda s: (-s.total_days, s.leave_days, -s.efficiency, s.start_date),
        )
    if strategy == "fewest_leave":
        return sorted(
            suggestions,
            key=lambda s: (s.leave_days, -s.total_days, -s.efficiency, s.start_date),
        )
    if strategy == "chronological":
        return sorted(suggestions, key=lambda s: (s.start_date, -s.total_days))
    if strategy == "max_net_gain":
        return sorted(
            suggestions,
            key=lambda s: (-s.net_gain, -s.efficiency, -s.total_days, s.start_date),
        )
    # Default: efficiency (best multiplier / value per leave day)
    return sorted(
        suggestions,
        key=lambda s: (-s.efficiency, -s.total_days, s.leave_days, s.start_date),
    )


def _score_trip_for_strategy(trip: BreakSuggestion, strategy: str) -> float:
    """Objective score used by the full-year portfolio optimizer."""
    holiday_bonus = 0.25 if trip.holiday_days > 0 else 0.0
    if strategy == "max_days":
        # Maximize total break days; slight tie-break for higher efficiency & holiday synergy
        return trip.total_days * 100.0 + trip.net_gain * 5.0 + holiday_bonus
    if strategy == "longest_single":
        # Strongly reward longer continuous vacations
        return (trip.total_days ** 1.35) * 20.0 - trip.leave_days * 2.0 + holiday_bonus
    if strategy == "quick_breaks":
        # Reward many short high-multiplier escapes (1-3 leave days)
        if trip.leave_days > 3:
            return -1e6
        return (trip.net_gain * 45.0) + (trip.efficiency * 25.0) + 30.0 + holiday_bonus
    # Default: "efficiency" (maximize net free days gained + multiplier)
    return trip.net_gain * 100.0 + trip.efficiency * 20.0 + trip.total_days * 2.0 + holiday_bonus


def optimize_year_plan(
    suggestions: list[BreakSuggestion],
    available_leave: int,
    strategy_key: str = "efficiency",
    strategy_name: str = "Best Return on Leave",
    description: str = "",
    min_gap_days: int = 7,
) -> YearPlan:
    """Select non-overlapping leave-funded trips within budget via weighted interval DP."""
    leave_trips = sorted(
        [s for s in suggestions if not s.is_natural and s.leave_days <= available_leave],
        key=lambda s: (s.end_date, s.start_date),
    )
    if strategy_key == "quick_breaks":
        filtered = [s for s in leave_trips if s.leave_days <= 3]
        if filtered:
            leave_trips = filtered

    n = len(leave_trips)
    chosen_trips: list[BreakSuggestion] = []

    if n > 0 and available_leave > 0:
        # Precompute compatible predecessor index p[i] respecting min_gap_days
        p = [-1] * n
        for i in range(n):
            req_before = leave_trips[i].start_date - timedelta(days=min_gap_days + 1)
            for j in range(i - 1, -1, -1):
                if leave_trips[j].end_date <= req_before:
                    p[i] = j
                    break

        scores = [_score_trip_for_strategy(t, strategy_key) for t in leave_trips]
        # dp[i][b] = (best_score, total_days, -leave_used) for prefix 0..i with budget <= b
        # Use 1D-rolled or full table (n is small, typically <= 250, budget <= 60)
        dp_score = [[0.0] * (available_leave + 1) for _ in range(n + 1)]
        take = [[False] * (available_leave + 1) for _ in range(n + 1)]

        for i in range(1, n + 1):
            trip = leave_trips[i - 1]
            cost = trip.leave_days
            sc = scores[i - 1]
            pred_row = p[i - 1] + 1  # 1-indexed DP row (0 means no predecessor)

            for b in range(available_leave + 1):
                best = dp_score[i - 1][b]
                picked = False
                if cost <= b and sc > 0:
                    cand = dp_score[pred_row][b - cost] + sc
                    if cand > best + 1e-9:
                        best = cand
                        picked = True
                dp_score[i][b] = best
                take[i][b] = picked

        # Backtrack optimal non-overlapping selection
        idx = n
        rem_b = available_leave
        while idx > 0 and rem_b >= 0:
            if take[idx][rem_b]:
                trip = leave_trips[idx - 1]
                chosen_trips.append(trip)
                rem_b -= trip.leave_days
                idx = p[idx - 1] + 1
            else:
                idx -= 1
        chosen_trips.sort(key=lambda t: t.start_date)

    # Collect natural 0-leave breaks that do not overlap chosen leave trips
    natural_breaks = [
        s
        for s in sorted(suggestions, key=lambda x: x.start_date)
        if s.is_natural
        and not any(
            not (s.end_date < t.start_date or s.start_date > t.end_date)
            for t in chosen_trips
        )
    ]

    total_leave_used = sum(t.leave_days for t in chosen_trips)
    total_days_trips = sum(t.total_days for t in chosen_trips)
    total_days_all = total_days_trips + sum(nb.total_days for nb in natural_breaks)
    all_breaks = chosen_trips + natural_breaks
    longest_break = max((b.total_days for b in all_breaks), default=0)
    avg_eff = round(total_days_trips / total_leave_used, 2) if total_leave_used > 0 else 0.0

    return YearPlan(
        strategy_key=strategy_key,
        strategy_name=strategy_name,
        description=description,
        trips=tuple(chosen_trips),
        natural_breaks=tuple(natural_breaks),
        total_days_off_from_trips=total_days_trips,
        total_days_off_all=total_days_all,
        total_leave_used=total_leave_used,
        leave_remaining=max(0, available_leave - total_leave_used),
        longest_break=longest_break,
        avg_efficiency=avg_eff,
    )


def generate_strategy_plans(
    suggestions: list[BreakSuggestion],
    available_leave: int,
    min_gap_days: int = 7,
) -> list[YearPlan]:
    """Generate three distinct full-year leave strategies for easy comparison."""
    specs = [
        (
            "efficiency",
            "Smart Bridge (Best Multiplier)",
            "Stretches every leave day by prioritizing high-ratio bridges around holidays and weekends.",
        ),
        (
            "max_days",
            "Maximum Total Days Off",
            "Maximizes the sum of consecutive break days across the entire year within your leave budget.",
        ),
        (
            "longest_single",
            "Longest Vacations First",
            "Favors fewer, longer uninterrupted stretches (e.g., 9–16 day trips) before filling shorter gaps.",
        ),
        (
            "quick_breaks",
            "Frequent Long Weekends",
            "Caps trips at 1–3 leave days each to spread refreshing 4–6 day escapes throughout the year.",
        ),
    ]
    return [
        optimize_year_plan(
            suggestions=suggestions,
            available_leave=available_leave,
            strategy_key=key,
            strategy_name=name,
            description=desc,
            min_gap_days=min_gap_days,
        )
        for key, name, desc in specs
    ]


def check_trip_overlaps(trips: list[BreakSuggestion]) -> list[tuple[BreakSuggestion, BreakSuggestion]]:
    """Return pairs of selected trips that share at least one calendar day."""
    ordered = sorted(trips, key=lambda t: t.start_date)
    overlaps: list[tuple[BreakSuggestion, BreakSuggestion]] = []
    for i in range(len(ordered)):
        for j in range(i + 1, len(ordered)):
            if ordered[j].start_date <= ordered[i].end_date:
                overlaps.append((ordered[i], ordered[j]))
            else:
                break
    return overlaps


def build_month_grid(
    year: int,
    month: int,
    holiday_map: dict[date, list[str]],
    weekend_days: set[int],
    leave_dates: set[date],
    highlight_range: tuple[date, date] | None = None,
) -> list[list[dict]]:
    """Build Monday-start weeks for a given month with day classification metadata."""
    cal = calendar.Calendar(firstweekday=0)
    weeks: list[list[dict]] = []
    for week in cal.monthdatescalendar(year, month):
        row: list[dict] = []
        for dt in week:
            in_month = dt.month == month and dt.year == year
            is_hol = dt in holiday_map
            is_wknd = dt.weekday() in weekend_days
            is_leave = dt in leave_dates
            in_trip = bool(highlight_range and highlight_range[0] <= dt <= highlight_range[1])

            if is_leave:
                kind = "leave"
            elif is_hol:
                kind = "holiday"
            elif is_wknd:
                kind = "weekend"
            else:
                kind = "workday"

            row.append(
                {
                    "date": dt,
                    "day": dt.day,
                    "in_month": in_month,
                    "kind": kind,
                    "in_trip": in_trip,
                    "holiday_names": holiday_map.get(dt, []),
                }
            )
        weeks.append(row)
    return weeks


def generate_ics(trips: Iterable[BreakSuggestion], plan_title: str = "Holiday & Long Weekend Plan") -> str:
    """Create a valid iCalendar (.ics) string for selected breaks and leave days."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Holiday & Long Weekend Planner//EN",
        f"X-WR-CALNAME:{plan_title}",
    ]
    for trip in sorted(trips, key=lambda t: t.start_date):
        dt_start = trip.start_date.strftime("%Y%m%d")
        dt_end_excl = (trip.end_date + timedelta(days=1)).strftime("%Y%m%d")
        summary = f"{trip.total_days}-Day Break ({trip.leave_days} leave)"
        holidays_text = ", ".join(trip.holiday_names) if trip.holiday_names else "Weekend bridge"
        leave_text = ", ".join(d.strftime("%b %d") for d in trip.leave_dates) or "None (Natural)"
        desc = f"Total days off: {trip.total_days}\\nLeave dates: {leave_text}\\nHolidays: {holidays_text}"
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:break-{trip.id}@holiday-planner",
                f"DTSTART;VALUE=DATE:{dt_start}",
                f"DTEND;VALUE=DATE:{dt_end_excl}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{desc}",
                "END:VEVENT",
            ]
        )
        for ld in trip.leave_dates:
            l_start = ld.strftime("%Y%m%d")
            l_end = (ld + timedelta(days=1)).strftime("%Y%m%d")
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:leave-{ld.isoformat()}@holiday-planner",
                    f"DTSTART;VALUE=DATE:{l_start}",
                    f"DTEND;VALUE=DATE:{l_end}",
                    "SUMMARY:Take Annual Leave (Long Weekend Plan)",
                    f"DESCRIPTION:Part of {trip.total_days}-day break ({trip.start_date.isoformat()} to {trip.end_date.isoformat()})",
                    "END:VEVENT",
                ]
            )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
