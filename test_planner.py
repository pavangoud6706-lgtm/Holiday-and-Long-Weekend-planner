"""Unit tests for Holiday & Long Weekend Planner core engine."""

from datetime import date
import unittest

from planner import (
    build_month_grid,
    check_trip_overlaps,
    find_break_opportunities,
    generate_ics,
    generate_strategy_plans,
    get_country_metadata,
    get_country_options,
    load_holidays,
    optimize_year_plan,
    rank_suggestions,
)


class TestPlannerEngine(unittest.TestCase):
    def test_country_options_and_metadata(self) -> None:
        options = get_country_options()
        codes = {c[0] for c in options}
        self.assertIn("US", codes)
        self.assertIn("IN", codes)
        self.assertIn("SA", codes)

        in_meta = get_country_metadata("IN")
        subdiv_codes = {s[0] for s in in_meta["subdivisions"]}
        self.assertIn("KA", subdiv_codes)
        self.assertEqual(in_meta["default_weekend"], {5, 6})

        sa_meta = get_country_metadata("SA")
        self.assertEqual(sa_meta["default_weekend"], {4, 5})

    def test_bridge_and_extension_discovery(self) -> None:
        # Synthetic year: Thursday Jan 7 is a holiday -> Fri Jan 8 bridges to Sat Jan 9 + Sun Jan 10 (4 days for 1 leave)
        # Also Monday Jan 18 is a holiday -> Sat 16, Sun 17, Mon 18 (3-day natural) + Tue 19 extension (4 days for 1 leave)
        holiday_map = {
            date(2027, 1, 7): ["Thursday Holiday"],
            date(2027, 1, 18): ["Monday Holiday"],
        }
        suggestions = find_break_opportunities(
            year=2027,
            holiday_map=holiday_map,
            weekend_days={5, 6},
            available_leave=5,
            max_leave_per_trip=4,
            min_break_days=3,
            include_natural=True,
            holiday_connected_only=True,
            bridge_across_years=False,
        )

        # Should find Jan 7-10 (4 days, 1 leave on Jan 8)
        jan7_bridge = [s for s in suggestions if s.start_date == date(2027, 1, 7) and s.end_date == date(2027, 1, 10)]
        self.assertEqual(len(jan7_bridge), 1)
        self.assertEqual(jan7_bridge[0].leave_days, 1)
        self.assertEqual(jan7_bridge[0].leave_dates, (date(2027, 1, 8),))
        self.assertEqual(jan7_bridge[0].total_days, 4)
        self.assertEqual(jan7_bridge[0].efficiency, 4.0)

        # Should find natural Jan 16-18 (3 days, 0 leave)
        nat = [s for s in suggestions if s.start_date == date(2027, 1, 16) and s.end_date == date(2027, 1, 18)]
        self.assertEqual(len(nat), 1)
        self.assertTrue(nat[0].is_natural)

        # Should find extension Jan 16-19 (4 days, 1 leave on Jan 19)
        ext = [s for s in suggestions if s.start_date == date(2027, 1, 16) and s.end_date == date(2027, 1, 19)]
        self.assertEqual(len(ext), 1)
        self.assertEqual(ext[0].leave_dates, (date(2027, 1, 19),))

    def test_excluded_dates_and_months(self) -> None:
        holiday_map = {date(2027, 1, 7): ["Thursday Holiday"]}
        suggestions = find_break_opportunities(
            year=2027,
            holiday_map=holiday_map,
            weekend_days={5, 6},
            available_leave=5,
            max_leave_per_trip=2,
            min_break_days=3,
            excluded_dates={date(2027, 1, 8)},
        )
        # Cannot suggest leave on Jan 8
        for s in suggestions:
            self.assertNotIn(date(2027, 1, 8), s.leave_dates)

    def test_optimizer_budget_and_non_overlap(self) -> None:
        holiday_map, _, wknd = load_holidays("US", 2027, subdiv="CA", observed=True)
        suggestions = find_break_opportunities(
            year=2027,
            holiday_map=holiday_map,
            weekend_days=wknd,
            available_leave=10,
            max_leave_per_trip=5,
            min_break_days=3,
            holiday_connected_only=True,
        )
        plans = generate_strategy_plans(suggestions, available_leave=10, min_gap_days=7)
        self.assertEqual(len(plans), 4)
        for plan in plans:
            self.assertLessEqual(plan.total_leave_used, 10)
            self.assertEqual(plan.leave_remaining, 10 - plan.total_leave_used)
            self.assertEqual(check_trip_overlaps(list(plan.trips)), [])
            # Verify min_gap_days respected between leave trips
            for a, b in zip(plan.trips, plan.trips[1:]):
                gap = (b.start_date - a.end_date).days - 1
                self.assertGreaterEqual(gap, 7)

    def test_calendar_grid_and_ics_export(self) -> None:
        holiday_map = {date(2027, 1, 1): ["New Year's Day"]}
        grid = build_month_grid(
            2027,
            1,
            holiday_map=holiday_map,
            weekend_days={5, 6},
            leave_dates={date(2027, 1, 4)},
            highlight_range=(date(2027, 1, 1), date(2027, 1, 4)),
        )
        jan1 = next(cell for wk in grid for cell in wk if cell["date"] == date(2027, 1, 1))
        self.assertEqual(jan1["kind"], "holiday")
        self.assertTrue(jan1["in_trip"])

        plan = optimize_year_plan(
            find_break_opportunities(2027, holiday_map, {5, 6}, available_leave=5, max_leave_per_trip=4),
            available_leave=5,
        )
        ics = generate_ics(plan.trips)
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("END:VCALENDAR", ics)

    def test_ranking_modes(self) -> None:
        holiday_map, _, wknd = load_holidays("GB", 2027, subdiv="ENG", observed=True)
        suggestions = find_break_opportunities(2027, holiday_map, wknd, available_leave=12, max_leave_per_trip=5)
        eff = rank_suggestions(suggestions, "efficiency")
        longest = rank_suggestions(suggestions, "longest_single")
        if eff and longest:
            self.assertGreaterEqual(eff[0].efficiency, eff[-1].efficiency)
            self.assertGreaterEqual(longest[0].total_days, longest[-1].total_days)


if __name__ == "__main__":
    unittest.main()
