"""Tests for Add Expense feature (Step 7): insert_expense helper and /expenses/add route.

Covers:
- Unit tests for insert_expense query helper
- Route tests for GET /expenses/add (auth guard, form structure, categories, date max)
- Route tests for POST /expenses/add (auth guard, valid data, all validation errors, preserves values)
- Integration tests for profile page Add Expense button
- Integration tests for navbar Add Expense link
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from app import app
import database.db as db
import database.queries as queries
from datetime import date, datetime, timedelta


@pytest.fixture
def app_context(tmp_path):
    """Create app context with temporary database."""
    db_file = tmp_path / "test_spendly.db"
    db.DATABASE = str(db_file)

    with app.app_context():
        db.init_db()
        db.seed_db()
        yield


def get_seed_user_id():
    """Get the demo user's ID from the seeded database."""
    conn = db.get_db()
    user = conn.execute("SELECT id FROM users WHERE email = 'demo@spendly.com'").fetchone()
    return user['id'] if user else None


# ============================================================
# Unit tests for insert_expense query helper
# ============================================================

class TestInsertExpense:
    """Tests for the insert_expense database helper."""

    def test_insert_expense_with_valid_data(self, app_context):
        """Insert expense with all valid fields returns new row ID and persists data."""
        user_id = get_seed_user_id()
        assert user_id is not None

        expense_id = queries.insert_expense(
            user_id, amount=50.0, category="Food", date="2026-03-20", description="Lunch"
        )

        assert expense_id is not None
        assert isinstance(expense_id, int)
        assert expense_id > 0

        # Verify row exists in database
        conn = db.get_db()
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()

        assert row is not None
        assert row['user_id'] == user_id
        assert row['amount'] == 50.0
        assert row['category'] == "Food"
        assert row['date'] == "2026-03-20"
        assert row['description'] == "Lunch"

    def test_insert_expense_with_none_description(self, app_context):
        """Insert expense with description=None stores NULL in database."""
        user_id = get_seed_user_id()
        assert user_id is not None

        expense_id = queries.insert_expense(
            user_id, amount=25.50, category="Transport", date="2026-03-21", description=None
        )

        assert expense_id is not None

        conn = db.get_db()
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()

        assert row is not None
        assert row['description'] is None

    def test_insert_expense_with_empty_string_description(self, app_context):
        """Insert expense with empty string description stores empty string (route converts to None)."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # The route handler converts empty string to None before calling insert_expense
        # This test verifies the helper accepts empty string if passed directly
        expense_id = queries.insert_expense(
            user_id, amount=10.0, category="Other", date="2026-03-22", description=""
        )

        conn = db.get_db()
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()

        assert row is not None
        assert row['description'] == ""


# ============================================================
# Route tests for GET /expenses/add
# ============================================================

VALID_CATEGORIES = ("Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other")


class TestAddExpenseGetRoute:
    """Tests for GET /expenses/add route."""

    def test_unauthenticated_redirects_to_login(self, app_context):
        """Unauthenticated GET /expenses/add redirects to /login (302)."""
        with app.test_client() as client:
            response = client.get('/expenses/add', follow_redirects=False)
            assert response.status_code == 302
            assert '/login' in response.location

    def test_authenticated_returns_200(self, app_context):
        """Authenticated GET /expenses/add returns 200."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            with client.session_transaction() as sess:
                sess['user_id'] = user_id
                sess['user_name'] = 'Demo User'

            response = client.get('/expenses/add')
            assert response.status_code == 200

    def test_authenticated_form_contains_post_method(self, app_context):
        """Response contains <form> with method POST."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            with client.session_transaction() as sess:
                sess['user_id'] = user_id
                sess['user_name'] = 'Demo User'

            response = client.get('/expenses/add')
            html = response.get_data(as_text=True)
            assert '<form' in html
            assert 'method="POST"' in html or "method='POST'" in html
            assert 'action="/expenses/add"' in html or 'action=\'/expenses/add\'' in html

    def test_authenticated_form_contains_all_categories(self, app_context):
        """Category select contains all 7 valid options."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            with client.session_transaction() as sess:
                sess['user_id'] = user_id
                sess['user_name'] = 'Demo User'

            response = client.get('/expenses/add')
            html = response.get_data(as_text=True)

            for cat in VALID_CATEGORIES:
                assert f'<option value="{cat}"' in html, f"Missing category: {cat}"
                assert f'>{cat}</option>' in html, f"Missing category label: {cat}"

    def test_authenticated_form_has_default_date_today(self, app_context):
        """Date input has max attribute set to today (not future)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            with client.session_transaction() as sess:
                sess['user_id'] = user_id
                sess['user_name'] = 'Demo User'

            response = client.get('/expenses/add')
            html = response.get_data(as_text=True)

            today = datetime.now().date().isoformat()
            assert f'max="{today}"' in html or f"max='{today}'" in html

    def test_authenticated_form_has_required_fields(self, app_context):
        """Form contains all required input fields with correct attributes."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            with client.session_transaction() as sess:
                sess['user_id'] = user_id
                sess['user_name'] = 'Demo User'

            response = client.get('/expenses/add')
            html = response.get_data(as_text=True)

            # Amount field
            assert 'name="amount"' in html
            assert 'type="number"' in html
            assert 'step="0.01"' in html
            assert 'min="0.01"' in html
            assert 'required' in html

            # Category field
            assert 'name="category"' in html
            assert '<select' in html

            # Date field
            assert 'name="date"' in html
            assert 'type="date"' in html
            assert 'required' in html

            # Description field (optional)
            assert 'name="description"' in html

            # Submit button
            assert 'Save Expense' in html

            # Cancel link
            assert 'href="/profile"' in html or 'href=\'/profile\'' in html


# ============================================================
# Route tests for POST /expenses/add
# ============================================================

class TestAddExpensePostRoute:
    """Tests for POST /expenses/add route."""

    def _login_seed_user(self, client):
        """Helper to log in as the seeded demo user."""
        user_id = get_seed_user_id()
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = 'Demo User'
        return user_id

    # --- Auth guard ---
    def test_unauthenticated_redirects_to_login(self, app_context):
        """Unauthenticated POST /expenses/add redirects to /login (302)."""
        with app.test_client() as client:
            response = client.post('/expenses/add', data={
                'amount': '50.0',
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Lunch'
            }, follow_redirects=False)
            assert response.status_code == 302
            assert '/login' in response.location

    # --- Happy path ---
    def test_valid_data_redirects_to_profile(self, app_context):
        """Valid expense data redirects to /profile (302)."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '50.0',
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Lunch'
            }, follow_redirects=False)

            assert response.status_code == 302
            assert '/profile' in response.location

    def test_valid_data_inserts_row_in_database(self, app_context):
        """Valid expense data creates a new row in expenses table for the user."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            # Count expenses before
            conn = db.get_db()
            before_count = conn.execute(
                "SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)
            ).fetchone()[0]

            response = client.post('/expenses/add', data={
                'amount': '75.25',
                'category': 'Transport',
                'date': '2026-03-21',
                'description': 'Taxi fare'
            }, follow_redirects=False)

            assert response.status_code == 302

            # Count expenses after
            after_count = conn.execute(
                "SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)
            ).fetchone()[0]

            assert after_count == before_count + 1

            # Verify the new row data
            new_expense = conn.execute(
                "SELECT * FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()

            assert new_expense is not None
            assert new_expense['amount'] == 75.25
            assert new_expense['category'] == 'Transport'
            assert new_expense['date'] == '2026-03-21'
            assert new_expense['description'] == 'Taxi fare'

    def test_valid_data_without_description_stores_null(self, app_context):
        """Valid data with no description stores NULL in database."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '30.0',
                'category': 'Bills',
                'date': '2026-03-22',
                'description': ''  # empty string
            }, follow_redirects=False)

            assert response.status_code == 302

            conn = db.get_db()
            new_expense = conn.execute(
                "SELECT * FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()

            assert new_expense is not None
            assert new_expense['description'] is None

    def test_valid_data_shows_flash_message(self, app_context):
        """Valid submission shows 'Expense added!' flash message."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '50.0',
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Lunch'
            }, follow_redirects=True)  # Follow redirect to see flash

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'Expense added!' in html

    # --- Validation: missing amount ---
    def test_missing_amount_returns_200_with_error(self, app_context):
        """Missing amount returns 200 with error message."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '',
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Lunch'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'error' in html.lower() or 'amount' in html.lower()

    def test_missing_amount_preserves_other_values(self, app_context):
        """Missing amount re-renders form with category, date, description preserved."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '',
                'category': 'Transport',
                'date': '2026-03-21',
                'description': 'Bus ticket'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)

            # Check preserved values
            assert 'Transport' in html  # category selected
            assert '2026-03-21' in html  # date value
            assert 'Bus ticket' in html  # description value

    # --- Validation: amount = 0 ---
    def test_zero_amount_returns_200_with_error(self, app_context):
        """Amount = 0 returns 200 with error message."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '0',
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Lunch'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'greater than 0' in html.lower() or 'error' in html.lower()

    def test_zero_amount_preserves_values(self, app_context):
        """Zero amount preserves other form values."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '0',
                'category': 'Health',
                'date': '2026-03-22',
                'description': 'Medicine'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'Health' in html
            assert '2026-03-22' in html
            assert 'Medicine' in html

    # --- Validation: negative amount ---
    def test_negative_amount_returns_200_with_error(self, app_context):
        """Negative amount returns 200 with error message."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '-10.0',
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Lunch'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'greater than 0' in html.lower() or 'error' in html.lower()

    # --- Validation: non-numeric amount ---
    def test_non_numeric_amount_returns_200_with_error(self, app_context):
        """Non-numeric amount returns 200 with error message."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': 'abc',
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Lunch'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'valid number' in html.lower() or 'error' in html.lower()

    def test_non_numeric_amount_preserves_values(self, app_context):
        """Non-numeric amount preserves other form values."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': 'not-a-number',
                'category': 'Shopping',
                'date': '2026-03-23',
                'description': 'New shirt'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'Shopping' in html
            assert '2026-03-23' in html
            assert 'New shirt' in html

    # --- Validation: invalid category ---
    def test_invalid_category_returns_200_with_error(self, app_context):
        """Category not in fixed list returns 200 with error message."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '50.0',
                'category': 'InvalidCategory',
                'date': '2026-03-20',
                'description': 'Lunch'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'invalid category' in html.lower() or 'error' in html.lower()

    def test_invalid_category_preserves_values(self, app_context):
        """Invalid category preserves other form values."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '50.0',
                'category': 'FakeCategory',
                'date': '2026-03-20',
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert '50.0' in html  # amount preserved
            assert '2026-03-20' in html  # date preserved
            assert 'Test' in html  # description preserved

    # --- Validation: invalid date string ---
    def test_invalid_date_string_returns_200_with_error(self, app_context):
        """Invalid date format returns 200 with error message."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '50.0',
                'category': 'Food',
                'date': 'not-a-date',
                'description': 'Lunch'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'invalid date' in html.lower() or 'error' in html.lower()

    def test_invalid_date_preserves_values(self, app_context):
        """Invalid date preserves other form values."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '25.0',
                'category': 'Entertainment',
                'date': 'invalid-date',
                'description': 'Movie'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert '25.0' in html
            assert 'Entertainment' in html
            assert 'Movie' in html

    # --- Validation: future date ---
    def test_future_date_returns_200_with_error(self, app_context):
        """Future date returns 200 with error message."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            future_date = (datetime.now().date() + timedelta(days=1)).isoformat()

            response = client.post('/expenses/add', data={
                'amount': '50.0',
                'category': 'Food',
                'date': future_date,
                'description': 'Lunch'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'future' in html.lower() or 'error' in html.lower()

    def test_future_date_preserves_values(self, app_context):
        """Future date preserves other form values."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            future_date = (datetime.now().date() + timedelta(days=30)).isoformat()

            response = client.post('/expenses/add', data={
                'amount': '100.0',
                'category': 'Other',
                'date': future_date,
                'description': 'Future expense'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert '100.0' in html
            assert 'Other' in html
            assert 'Future expense' in html


# ============================================================
# Integration tests: Profile page Add Expense button
# ============================================================

class TestProfilePageAddExpenseButton:
    """Tests for the Add Expense button on the profile page."""

    def _login_seed_user(self, client):
        user_id = get_seed_user_id()
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = 'Demo User'

    def test_profile_page_contains_add_expense_button(self, app_context):
        """Profile page contains 'Add Expense' button/link pointing to /expenses/add."""
        with app.test_client() as client:
            self._login_seed_user(client)

            response = client.get('/profile')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            assert 'Add Expense' in html
            assert '/expenses/add' in html or 'url_for' in html  # href points to add_expense route

    def test_add_expense_button_navigates_to_form(self, app_context):
        """Clicking Add Expense button navigates to /expenses/add form."""
        with app.test_client() as client:
            self._login_seed_user(client)

            response = client.get('/expenses/add')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            assert 'Add Expense' in html  # Page title
            assert 'Save Expense' in html  # Submit button


# ============================================================
# Integration tests: Navbar Add Expense link
# ============================================================

class TestNavbarAddExpenseLink:
    """Tests for the Add Expense link in the navbar."""

    def test_navbar_shows_add_expense_when_logged_in(self, app_context):
        """Navbar shows 'Add Expense' link when user is logged in."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            with client.session_transaction() as sess:
                sess['user_id'] = user_id
                sess['user_name'] = 'Demo User'

            response = client.get('/profile')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            assert 'Add Expense' in html
            assert '/expenses/add' in html

    def test_navbar_hides_add_expense_when_logged_out(self, app_context):
        """Navbar does NOT show 'Add Expense' link when user is logged out."""
        with app.test_client() as client:
            response = client.get('/')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            assert 'Add Expense' not in html

    def test_navbar_add_expense_link_points_to_correct_route(self, app_context):
        """Navbar Add Expense link points to /expenses/add route."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            with client.session_transaction() as sess:
                sess['user_id'] = user_id
                sess['user_name'] = 'Demo User'

            response = client.get('/profile')
            html = response.get_data(as_text=True)

            # Check the link exists with correct href
            assert 'href="/expenses/add"' in html or 'href=\'/expenses/add\'' in html


# ============================================================
# Edge cases and additional validation tests
# ============================================================

class TestAddExpenseEdgeCases:
    """Additional edge cases for add expense feature."""

    def _login_seed_user(self, client):
        user_id = get_seed_user_id()
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = 'Demo User'
        return user_id

    def test_all_seven_categories_accepted(self, app_context):
        """All 7 valid categories are accepted and stored correctly."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)
            conn = db.get_db()

            for cat in VALID_CATEGORIES:
                response = client.post('/expenses/add', data={
                    'amount': '10.0',
                    'category': cat,
                    'date': '2026-03-20',
                    'description': f'Test {cat}'
                }, follow_redirects=False)

                assert response.status_code == 302, f"Category {cat} should be valid"

                # Verify stored
                expense = conn.execute(
                    "SELECT * FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
                ).fetchone()
                assert expense['category'] == cat

    def test_amount_with_decimal_precision(self, app_context):
        """Amount with decimal precision (e.g., 50.99) is stored correctly."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '50.99',
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Precise amount'
            }, follow_redirects=False)

            assert response.status_code == 302

            conn = db.get_db()
            expense = conn.execute(
                "SELECT * FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()
            assert expense['amount'] == 50.99

    def test_description_whitespace_stripped(self, app_context):
        """Description with leading/trailing whitespace is stripped."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '20.0',
                'category': 'Food',
                'date': '2026-03-20',
                'description': '  Coffee with extra space  '
            }, follow_redirects=False)

            assert response.status_code == 302

            conn = db.get_db()
            expense = conn.execute(
                "SELECT * FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()
            assert expense['description'] == 'Coffee with extra space'

    def test_description_only_whitespace_becomes_none(self, app_context):
        """Description with only whitespace becomes NULL."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '15.0',
                'category': 'Food',
                'date': '2026-03-20',
                'description': '   '
            }, follow_redirects=False)

            assert response.status_code == 302

            conn = db.get_db()
            expense = conn.execute(
                "SELECT * FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()
            assert expense['description'] is None

    def test_today_date_accepted(self, app_context):
        """Today's date is accepted (not considered future)."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)
            today = datetime.now().date().isoformat()

            response = client.post('/expenses/add', data={
                'amount': '25.0',
                'category': 'Food',
                'date': today,
                'description': 'Today expense'
            }, follow_redirects=False)

            assert response.status_code == 302

            conn = db.get_db()
            expense = conn.execute(
                "SELECT * FROM expenses WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
            ).fetchone()
            assert expense['date'] == today

    def test_form_retains_amount_on_validation_error(self, app_context):
        """Form retains the exact amount string entered on validation error."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': 'abc',  # invalid
                'category': 'Food',
                'date': '2026-03-20',
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            # The invalid amount value should be preserved in the input
            assert 'abc' in html

    def test_form_retains_category_on_validation_error(self, app_context):
        """Form retains selected category on validation error."""
        with app.test_client() as client:
            user_id = self._login_seed_user(client)

            response = client.post('/expenses/add', data={
                'amount': '50.0',
                'category': 'Transport',
                'date': 'invalid-date',  # invalid
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            # Transport should be selected in dropdown
            assert 'value="Transport" selected' in html or 'value="Transport"selected' in html

    def test_cancel_link_on_form_points_to_profile(self, app_context):
        """Cancel link on add expense form points to /profile."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            with client.session_transaction() as sess:
                sess['user_id'] = user_id
                sess['user_name'] = 'Demo User'

            response = client.get('/expenses/add')
            html = response.get_data(as_text=True)

            assert 'href="/profile"' in html or 'href=\'/profile\'' in html
            assert 'Cancel' in html or 'cancel' in html.lower()