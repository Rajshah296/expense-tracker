# Implementation Plan: Delete Expense (Step 9)

## Context
This is Step 9 of the Spendly expense tracker roadmap. The feature allows logged-in users to permanently delete their own expenses from the profile transaction table. A "Delete" button per row submits a POST request to `/expenses/<id>/delete`; the handler verifies ownership, removes the row from the database, and redirects back to `/profile`. A browser-side `confirm()` dialog prevents accidental deletions.

## Files to Modify

### 1. `database/queries.py`
Add a new `delete_expense` function after `insert_expense` (around line 230):
```python
def delete_expense(expense_id: int, user_id: int) -> int:
    """Delete an expense for a user.

    Returns:
        Number of rows affected (0 if not found or not owned by user).
    """
    db = get_db()
    cursor = db.execute(
        'DELETE FROM expenses WHERE id = ? AND user_id = ?',
        (expense_id, user_id)
    )
    db.commit()
    return cursor.rowcount
```

### 2. `app.py`
- **Import**: Add `delete_expense` to the import from `database.queries` (line 4)
- **Replace route** (lines 372-374): Replace the GET-only placeholder with a POST-only handler:
  ```python
  @app.route("/expenses/<int:id>/delete", methods=["POST"])
  def delete_expense_route(id):
      if "user_id" not in session:
          return redirect(url_for("login"))

      user_id = session["user_id"]

      # Verify ownership first
      expense = get_expense_by_id(id, user_id)
      if expense is None:
          abort(404)

      delete_expense(id, user_id)
      flash("Expense deleted!")
      return redirect(url_for("profile"))
  ```

### 3. `templates/profile.html`
- In the transaction table's "Actions" `<td>` (line 90), add a delete form next to the Edit link:
  ```html
  <td>
      <a href="{{ url_for('edit_expense', id=txn.id) }}" class="action-link">Edit</a>
      <form method="POST" action="{{ url_for('delete_expense', id=txn.id) }}"
            style="display:inline"
            onsubmit="return confirm('Delete this expense?');">
          <button type="submit" class="action-link btn-delete">Delete</button>
      </form>
  </td>
  ```

### 4. `static/css/style.css`
Add a `.btn-delete` style in the Buttons section (after `.btn-ghost`, around line 395):
```css
.btn-delete {
    display: inline-block;
    background: transparent;
    color: var(--danger);
    padding: 0.65rem 1.5rem;
    border-radius: var(--radius-sm);
    font-size: 0.9rem;
    font-weight: 500;
    border: 1px solid var(--danger);
    transition: all 0.2s;
    text-decoration: none;
    cursor: pointer;
}

.btn-delete:hover {
    background: var(--danger);
    color: var(--paper);
    border-color: var(--danger);
}
```

Also add `.action-link.btn-delete` styling to make it look like a link-button in the table (near line 745):
```css
.action-link.btn-delete {
    color: var(--danger);
    border: 1px solid var(--danger);
    padding: 0.25rem 0.5rem;
    font-size: 0.8rem;
    border-radius: var(--radius-sm);
    background: transparent;
    transition: all 0.2s;
}

.action-link.btn-delete:hover {
    background: var(--danger);
    color: var(--paper);
}
```

## Patterns Reused
- **Mutation helpers**: Follows the pattern of `update_expense` and `insert_expense` in `database/queries.py` — parameterized queries, ownership scoping via `user_id`, returns rowcount
- **Route guards**: Authentication check + ownership verification via `get_expense_by_id` + abort(404) pattern from `edit_expense` route
- **Flash messages**: Uses existing `flash()` + redirect pattern from `add_expense` and `edit_expense`
- **CSS variables**: Uses existing `--danger` and `--danger-light` variables defined in `:root`
- **Action links**: Follows existing `.action-link` pattern in profile table

## Verification Steps
1. Start the dev server: `python app.py`
2. Register/login as a user
3. Go to `/profile` — verify each transaction row shows both "Edit" and "Delete" actions
4. Click "Delete" on a transaction — confirm browser `confirm()` dialog appears
5. Click "OK" — verify redirect to `/profile`, flash message "Expense deleted!" appears, transaction no longer in table
6. Click "Delete" then "Cancel" in dialog — verify transaction remains
7. Try accessing `/expenses/<id>/delete` via GET — verify 405 Method Not Allowed
8. Log out, try POST to delete endpoint — verify redirect to `/login`
9. Run tests: `pytest tests/test_delete_expense.py -v`

## Test File to Create
`tests/test_delete_expense.py` — unit tests for `delete_expense` and route tests per the spec's test table