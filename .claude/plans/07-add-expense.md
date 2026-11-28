# Implementation Plan: Step 7 — Add Expense

## Overview
Implement the "Add Expense" feature allowing logged-in users to record new expenses with amount, category, date, and optional description.

## Files to Modify

### 1. `database/queries.py`
Add `insert_expense()` helper function:
- Parameters: `user_id`, `amount`, `category`, `date`, `description`
- Insert into `expenses` table using parameterized query
- Return the new expense ID

### 2. `app.py`
Replace the placeholder route at `/expenses/add` with full GET + POST handler:
- **GET**: Check authentication, render `add_expense.html`
- **POST**: Validate form data, call `insert_expense()`, flash success, redirect to `profile`
- Validation rules:
  - `amount`: required, positive float (> 0)
  - `category`: required, must be one of 7 fixed categories
  - `date`: required, valid YYYY-MM-DD, not future
  - `description`: optional, strip whitespace, store None if blank
- On validation error: re-render form with error message and preserve input values

### 3. `templates/profile.html`
Add "Add Expense" button/link near the Transaction History section title

### 4. `templates/base.html`
Add "Add Expense" link in navbar (visible only when logged in)

### 5. `static/css/style.css` (or create `static/css/add_expense.css`)
Add styles for the add-expense form page:
- Form layout matching auth pages (`.auth-section`, `.auth-container`, `.auth-card`)
- Form groups with labels and inputs
- Error message styling (reuse `.auth-error`)
- Submit button (`.btn-submit`)
- Cancel link

## Files to Create

### 6. `templates/add_expense.html`
New template extending `base.html`:
- Block `title`: "Add Expense — Spendly"
- Block `head`: link to `add_expense.css` (or use existing styles)
- Form with POST method to `/expenses/add`
- Fields: amount (number), category (select), date (date), description (textarea)
- Pre-fill values from request.form on validation error
- Show error message if present
- Submit button ("Save Expense") and cancel link to profile

## Categories (fixed list)
Food, Transport, Bills, Health, Entertainment, Shopping, Other

## Date constraints
- Default to today
- Max = today (no future dates)

## Implementation Order
1. `database/queries.py` — add `insert_expense()`
2. `app.py` — implement GET/POST routes
3. `templates/add_expense.html` — create form template
4. `static/css/add_expense.css` — add form styles (or extend style.css)
5. `templates/profile.html` — add "Add Expense" button
6. `templates/base.html` — add navbar link

## Testing Checklist
- [ ] GET `/expenses/add` while logged out → redirects to `/login`
- [ ] GET `/expenses/add` while logged in → shows form with all 7 categories
- [ ] POST valid data → redirects to `/profile`, expense appears in list
- [ ] POST missing amount → re-renders form with error, preserves values
- [ ] POST amount = 0 → re-renders form with error
- [ ] POST non-numeric amount → re-renders form with error
- [ ] POST invalid category → re-renders form with error
- [ ] POST invalid date → re-renders form with error
- [ ] POST future date → re-renders form with error
- [ ] POST no description → saves with NULL description, redirects to profile
- [ ] "Add Expense" button on profile page navigates to form
- [ ] Navbar shows "Add Expense" link when logged in