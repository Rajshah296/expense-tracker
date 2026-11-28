# Implementation Plan: Profile Page (Step 4)

## Context
The profile page is currently a stub returning a raw string. This step implements the full UI layout with hardcoded data — establishing the complete design (user info card, summary stats row, transaction history table, category breakdown) before backend integration in Step 5.

## Critical Files to Modify
- `app.py` — Replace `/profile` stub with real view function
- `templates/profile.html` — New template file (create)

## Implementation Approach

### 1. Update `app.py` — Profile Route
Replace the stub at line 111-113 with a proper view function that:
- Checks `session.get("user_id")` — if absent, `redirect(url_for("login"))`
- Passes hardcoded context dicts/lists for all four sections:
  - **User info**: name, email, member_since (derived from session or hardcoded)
  - **Summary stats**: total_spent, transaction_count, top_category
  - **Transactions**: list of dicts with date, description, category, amount
  - **Categories**: list of dicts with category, total, percentage
- Renders `profile.html` with these context variables

### 2. Create `templates/profile.html`
Extend `base.html` with four distinct sections:

#### Section 1: User Info Card
- Avatar circle with initials (first letter of name)
- Name, email, "Member since" date
- Style similar to `.auth-card` but with avatar layout

#### Section 2: Summary Stats Row (3 columns)
- Reuse `.mock-card-header` / `.mock-stat` pattern from `landing.html`
- Three stat cards: Total Spent, Transactions, Top Category
- Use CSS variables only (--ink, --ink-muted, --paper-card, --border, --radius-md)

#### Section 3: Transaction History Table
- Semantic `<table>` with headers: Date, Description, Category, Amount
- Category rendered as badge using CSS class (not inline style)
- Hardcoded 5 rows matching seed data categories
- Amount right-aligned, negative values in --danger

#### Section 4: Category Breakdown
- Reuse `.mock-bars` / `.mock-bar-row` pattern from `landing.html`
- Progress bars with category label, track, and fill
- Use category-specific CSS classes for bar colors (add new classes to style.css)
- Show percentage and amount per category

### 3. Add Category Badge & Progress Bar Styles to `static/css/style.css`
Add minimal CSS for:
- `.category-badge` — inline-block, padding, radius, font-size
- Category-specific badge classes: `.cat-food`, `.cat-transport`, `.cat-bills`, `.cat-health`, `.cat-entertainment`, `.cat-shopping`, `.cat-other`
- Progress bar fills: `.bar-food`, `.bar-transport`, etc. (matching landing mock colors)

**No new dependencies** — work within existing Flask, werkzeug, sqlite3.

## Verification Checklist (Definition of Done)
- [ ] Visiting `/profile` without login → redirects to `/login`
- [ ] Visiting `/profile` while logged in → HTTP 200
- [ ] Page displays user info card with name and email
- [ ] Page displays 3 summary stats (total spent, transaction count, top category)
- [ ] Page displays transaction table with ≥3 hardcoded rows
- [ ] Page displays category breakdown with ≥3 categories as progress bars
- [ ] Navbar shows logged-in state (username + logout link)
- [ ] No hex colour values in `profile.html` — only CSS variables
- [ ] Category badges use CSS classes, not inline styles
- [ ] All templates extend `base.html`

## Test Steps
1. Start dev server: `python app.py`
2. Visit `http://localhost:5001/` → click "Get started" → register
3. After registration, should redirect to `/profile` and show full page
4. Logout → visit `/profile` → should redirect to `/login`
5. Login again → verify profile page renders correctly