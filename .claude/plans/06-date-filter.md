# Implementation Plan: Date Filter for Profile Page (Step 6)

## Context
This feature adds a date-range filter to the existing `/profile` route so users can narrow the transaction list, summary stats, and category breakdown to a specific period. The filter is driven by query-string parameters (`date_from` and `date_to`) on `GET /profile`, requiring no new routes. A compact filter bar with four quick-select presets ("This Month", "Last 3 Months", "Last 6 Months", "All Time") and two `<input type="date">` fields lets users pick any custom range. All three data sections must respect the active date filter.

## Files to Modify

### 1. `database/queries.py`
Add optional `date_from` and `date_to` parameters to three query functions:
- `get_summary_stats(user_id, date_from=None, date_to=None)` — add `AND date BETWEEN ? AND ?` when both provided
- `get_recent_transactions(user_id, limit=10, date_from=None, date_to=None)` — same pattern
- `get_category_breakdown(user_id, date_from=None, date_to=None)` — same pattern

All queries must use parameterized `?` placeholders. When dates are absent, behavior must match Step 5 exactly.

### 2. `app.py`
In the `profile()` view:
- Read `date_from` and `date_to` from `request.args`
- Validate using `datetime.strptime(value, "%Y-%m-%d")`; on `ValueError`, treat as absent
- If `date_from > date_to` after validation, treat both as absent and flash "Start date must be before end date."
- Compute preset date ranges in Python (not template):
  - "This Month": first day of current month → today
  - "Last 3 Months": 3 months ago → today
  - "Last 6 Months": 6 months ago → today
  - "All Time": no params
- Pass validated `date_from`, `date_to` to all three query helpers
- Pass `active_preset` (one of: "this-month", "last-3-months", "last-6-months", "all-time", "custom") and the validated date strings back to template for active state highlighting
- Use `url_for("profile", date_from=..., date_to=...)` for preset links

### 3. `templates/profile.html`
Add filter bar section above the summary stats row (inside `.profile-container`, before `.stats-card`):
- Four preset links as `<a>` tags with `class="filter-preset"` and `data-preset` attribute
- Custom range form with two `<input type="date">` (name="date_from", name="date_to") and submit button
- Active preset highlighted via `class="active"` on the preset link
- Custom range inputs pre-filled when `active_preset == "custom"`
- Section titles (Transaction History, Category Breakdown) should show active filter label, e.g., "Transaction History — This Month"

### 4. `static/css/profile.css` (new file)
Create new CSS file for filter bar styles using CSS variables only:
- `.filter-bar` — flex container with gap
- `.filter-preset` — button-like links with hover/active states using `--accent`, `--accent-light`
- `.filter-preset.active` — distinct active state
- `.filter-custom` — flex group for date inputs and apply button
- `.filter-custom input[type="date"]` — styled with CSS variables
- Responsive: stack on mobile

Link this CSS in `profile.html` via `{% block head %}`.

### 5. `tests/test_date_filter.py` (new file)
Unit tests for query helpers with date filters:
- `get_summary_stats` with date range → filtered totals
- `get_summary_stats` without dates → full totals (backward compatible)
- `get_recent_transactions` with date range → only transactions within range
- `get_recent_transactions` without dates → all transactions
- `get_category_breakdown` with date range → categories/percentages within range
- `get_category_breakdown` without dates → all categories

Route tests:
- `GET /profile?start_date=2026-11-01&end_date=2026-11-30` → November expenses only
- `GET /profile?start_date=2026-11-12&end_date=2026-11-15` → 2 transactions
- Invalid date params → fallback to all time
- Preset buttons generate correct query params

## Verification Steps

1. Run the dev server: `python app.py`
2. Login as seed user (demo@spendly.com / demo123)
3. Visit `/profile` — verify unfiltered view matches Step 5
4. Click "This Month" — verify filtered to current month
5. Click "Last 3 Months" — verify 3-month window
6. Click "Last 6 Months" — verify 6-month window
7. Click "All Time" — verify all expenses shown, clean URL
8. Enter custom date range and click Apply — verify correct filtering
9. Enter `date_from > date_to` — verify flash error and fallback
10. Enter malformed date — verify silent fallback to all time
11. Verify active preset button is visually highlighted
12. Verify URL updates with query params (shareable)
13. Verify ₹ symbol displays correctly in all filtered views
14. Verify category breakdown percentages sum to 100 in filtered view
15. Run tests: `pytest tests/test_date_filter.py -v`