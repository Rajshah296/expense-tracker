# Implementation Plan: Step 8 — Edit Expense

## Context
Implement the "Edit Expense" feature (Step 8) allowing logged-in users to edit their own expenses via a pre-populated form at `/expenses/<id>/edit`. This follows the same patterns established in Step 7 (Add Expense).

---

## Files to Modify

### 1. `database/queries.py`
Add two new query helpers and modify one existing:

**New: `get_expense_by_id(expense_id, user_id)`**
- Parameterized query: `SELECT * FROM expenses WHERE id = ? AND user_id = ?`
- Returns `sqlite3.Row` (dict-like) or `None` if not found/owned by another user

**New: `update_expense(expense_id, user_id, amount, category, date, description)`**
- Parameterized UPDATE scoped to both `id` and `user_id`:
  ```sql
  UPDATE expenses SET amount=?, category=?, date=?, description=? WHERE id=? AND user_id=?
  ```
- Returns rowcount (0 if not owned/not found)

**Modify: `get_recent_transactions`**
- Add `id` to SELECT column list: `SELECT id, date, description, category, amount ...`
- Update returned dict to include `'id': row['id']`

---

### 2. `app.py`
**Imports**: Add `get_expense_by_id, update_expense` from `database.queries`

**Route: `/expenses/<int:id>/edit`** — Replace placeholder with full GET + POST handler:
```python
@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    # Auth guard
    if "user_id" not in session:
        return redirect(url_for("login"))
    user_id = session["user_id"]

    # GET: load expense, 404 if not found/not owned
    expense = get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template("edit_expense.html", expense=expense, categories=VALID_CATEGORIES, active_page="profile")

    # POST: validate (same rules as add_expense)
    # amount required, >0, numeric
    # category required, in VALID_CATEGORIES
    # date required, valid YYYY-MM-DD, not future
    # description optional, strip, empty→None
    # On error: re-render with error + submitted values (200)
    # On success: update_expense(), flash, redirect to profile
```

**Validation logic**: Reuse `_parse_date` helper; mirror `add_expense` validation exactly.

---

### 3. `templates/profile.html`
**Transaction table modifications:**
- Add `<th>Actions</th>` to `<thead>`
- Per row: `<td><a href="{{ url_for('edit_expense', id=txn.id) }}">Edit</a></td>`
- Update empty-state colspan from 4 to 5

---

### 4. `templates/edit_expense.html` (NEW)
**Structure** — mirrors `add_expense.html` with these differences:
- Form `action="{{ url_for('edit_expense', id=expense.id) }}"`
- Pre-fill all fields from `expense` object:
  - `amount`: `value="{{ expense.amount }}"`
  - `category`: `{% if expense.category == cat %}selected{% endif %}`
  - `date`: `value="{{ expense.date }}"`
  - `description`: `{{ expense.description or '' }}`
- Submit button: "Save Changes"
- Cancel link: `<a href="{{ url_for('profile') }}">← Cancel</a>`
- Error display: same pattern as `add_expense.html`
- Extends `base.html`, includes `add_expense.css` (reuses form styles)

---

### 5. `static/css/edit_expense.css` (NEW, minimal)
Reuse `.auth-section`, `.auth-container`, etc. from `style.css` and `.add-expense-form` styles from `add_expense.css`. Only add/edit-expense-specific tweaks if needed.

---

## Tests to Write: `tests/test_edit_expense.py`

### Unit Tests
| Function | Test Cases |
|---|---|
| `get_expense_by_id` | Valid id + correct user_id → returns row; valid id + wrong user_id → None; non-existent id → None |
| `update_expense` | Valid id + correct user_id + new amount → DB updated; valid id + wrong user_id → 0 rows affected, no error |

### Route Tests (GET)
| Scenario | Expected |
|---|---|
| Unauthenticated | 302 → `/login` |
| Authenticated, own expense | 200, form pre-filled, correct category selected |
| Authenticated, other user's expense | 404 |
| Authenticated, non-existent id | 404 |

### Route Tests (POST)
| Scenario | Expected |
|---|---|
| Unauthenticated | 302 → `/login` |
| Authenticated, valid data | 302 → `/profile`, DB updated |
| Authenticated, other user's expense | 404 |
| Missing amount | 200, error shown, values preserved |
| Amount = 0 | 200, error shown |
| Non-numeric amount | 200, error shown |
| Invalid category | 200, error shown |
| Invalid date string | 200, error shown |
| No description | 302 → `/profile`, description = NULL in DB |

---

## Verification Steps
1. Run `pytest tests/test_edit_expense.py -v` — all tests pass
2. Manual test: Login → Profile → Click "Edit" on a transaction → Form pre-filled → Modify → Save → Redirected to profile with updated values
3. Verify ownership enforcement: Try editing another user's expense ID → 404
4. Verify validation: Submit invalid data → form re-renders with error + submitted values retained
5. Verify template uses `url_for` for all links, no hardcoded URLs

---

## Reused Patterns/Utilities
- `VALID_CATEGORIES` from `database.queries`
- `_parse_date()` helper from `app.py`
- Auth guard pattern from `add_expense` and `profile`
- Form validation logic identical to `add_expense`
- Template structure mirrors `add_expense.html`
- CSS reuses `add_expense.css` classes
- Flash message on success like `add_expense`