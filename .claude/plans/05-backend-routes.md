# Implementation Plan: Step 5 — Backend Routes for Profile Page

## Context
The profile page (`/profile`) currently renders with hardcoded data in `app.py`. This step connects the UI to real database queries so that each logged-in user sees their own expenses, summary stats, and category breakdown. The template (`profile.html`) is already built and expects four context variables: `user`, `summary`, `transactions`, and `categories`.

## Approach
1. **Create `database/queries.py`** — Pure query helpers (no Flask imports) for the four data concerns
2. **Update `database/db.py`** — Export `get_db` so `queries.py` can use it
3. **Update `app.py`** — Replace hardcoded data in `/profile` route with calls to query helpers
4. **Verify `templates/profile.html`** — Confirm ₹ symbol usage (already present)
5. **Write tests** — Unit tests for query helpers + route integration tests

---

## Files to Modify

### 1. `database/db.py` (minor)
- Add `get_db` to `__all__` for clean imports
- No functional changes needed — `get_db()` already works correctly

### 2. `app.py` (modify `/profile` route)
- Import query helpers from `database.queries`
- Replace hardcoded `user`, `summary`, `transactions`, `categories` dicts with DB calls using `session["user_id"]`
- Keep authentication guard unchanged

### 3. `templates/profile.html` (verify only)
- Already uses `₹{{ "%.2f"|format(...) }}` for all amounts — no changes needed
- Category badge CSS classes (`cat-{{ category.lower() }}`) match existing styles

---

## Files to Create

### 1. `database/queries.py` (new)
Four pure functions, each handling one data concern:

| Function | Purpose | Returns |
|----------|---------|---------|
| `get_user_by_id(user_id)` | Fetch user profile info | `{"name", "email", "member_since", "initials"}` or `None` |
| `get_summary_stats(user_id)` | Compute totals | `{"total_spent": float, "transaction_count": int, "top_category": str}` |
| `get_recent_transactions(user_id, limit=10)` | Fetch expense list | List of `{"date", "description", "category", "amount"}` ordered newest-first |
| `get_category_breakdown(user_id)` | Aggregate by category | List of `{"name", "amount", "pct"}` ordered by amount DESC; `pct` sums to 100 |

**Implementation details:**
- All functions call `get_db()` internally
- Use parameterized queries only (`?` placeholders)
- Handle empty expense case gracefully (return zeros/empty lists)
- `member_since`: format `users.created_at` as "Month YYYY"
- `top_category`: category with highest SUM(amount)
- `pct`: integer percentages summing to 100 (adjust largest category for rounding remainder)

---

## Database Queries Reference

### `get_user_by_id`
```sql
SELECT name, email, created_at FROM users WHERE id = ?
```

### `get_summary_stats`
```sql
SELECT 
    COALESCE(SUM(amount), 0) as total_spent,
    COUNT(*) as transaction_count,
    (
        SELECT category 
        FROM expenses 
        WHERE user_id = ? 
        GROUP BY category 
        ORDER BY SUM(amount) DESC 
        LIMIT 1
    ) as top_category
FROM expenses WHERE user_id = ?
```

### `get_recent_transactions`
```sql
SELECT date, description, category, amount 
FROM expenses 
WHERE user_id = ? 
ORDER BY date DESC, created_at DESC 
LIMIT ?
```

### `get_category_breakdown`
```sql
SELECT category as name, SUM(amount) as amount
FROM expenses
WHERE user_id = ?
GROUP BY category
ORDER BY amount DESC
```
Then compute percentages in Python (adjust largest for rounding).

---

## Tests to Write

### File: `tests/test_backend_connection.py`

**Unit tests for query helpers:**
| Test | Input | Expected |
|------|-------|----------|
| `test_get_user_by_id_valid` | seed user_id | dict with correct name, email, member_since, initials |
| `test_get_user_by_id_invalid` | 99999 | None |
| `test_get_summary_stats_with_expenses` | seed user_id | total_spent=346.24, count=8, top_category="Bills" |
| `test_get_summary_stats_no_expenses` | new user_id | zeros and "—" |
| `test_get_recent_transactions_with_expenses` | seed user_id | 8 items, newest-first |
| `test_get_recent_transactions_empty` | new user_id | empty list |
| `test_get_category_breakdown_with_expenses` | seed user_id | 7 categories, pct sums to 100 |
| `test_get_category_breakdown_empty` | new user_id | empty list |

**Route tests:**
| Test | Condition | Expected |
|------|-----------|----------|
| `test_profile_unauthenticated` | no session | 302 redirect to /login |
| `test_profile_seed_user` | logged in as demo@spendly.com | 200, contains "Demo User", "demo@spendly.com", ₹346.24, 8 transactions, "Bills" top category, 7 category rows |

---

## Verification Steps

1. **Run unit tests:**
   ```bash
   pytest tests/test_backend_connection.py -v
   ```

2. **Manual verification:**
   - Start app: `python app.py`
   - Login as `demo@spendly.com` / `demo123`
   - Visit `http://localhost:5001/profile`
   - Verify: Name shows "Demo User", email shows "demo@spendly.com"
   - Verify: Total spent = ₹346.24, Transactions = 8, Top category = "Bills"
   - Verify: Transaction table shows 8 rows, newest first (2026-11-18 first)
   - Verify: Category breakdown shows 7 categories, percentages sum to 100%
   - Verify: All amounts show ₹ symbol
   - Register new user → visit /profile → shows ₹0.00, 0 transactions, empty categories

3. **Run all tests:**
   ```bash
   pytest -v
   ```

---

## Dependencies & Constraints

- **No new pip packages** — use stdlib `sqlite3`, `datetime`
- **No ORM** — raw SQL via `get_db()`
- **Parameterized queries only** — `?` placeholders
- **CSS variables only** — no hardcoded hex in templates (already compliant)
- **Currency: ₹** — template already uses this
- **Categories fixed**: Food, Transport, Bills, Health, Entertainment, Shopping, Other

---

## Step-by-Step Execution Order

1. Create `database/queries.py` with four helper functions
2. Update `app.py` to import and use query helpers in `/profile` route
3. Create `tests/test_backend_connection.py` with unit + route tests
4. Run tests to verify implementation
5. Manual smoke test via browser