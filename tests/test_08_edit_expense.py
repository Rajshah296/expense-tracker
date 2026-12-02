"""Tests for Edit Expense feature (Step 8): get_expense_by_id, update_expense helpers and /expenses/<id>/edit route.

Covers:
- Unit tests for get_expense_by_id query helper (3 cases)
- Unit tests for update_expense query helper (2 cases)
- Route tests for GET /expenses/<id>/edit (4 cases)
- Route tests for POST /expenses/<id>/edit (8 cases)
- Integration tests for Edit link on profile page
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from app import app
import database.db as db
import database.queries as queries
from datetime import datetime, timedelta

VALID_CATEGORIES = ("Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other")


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


def create_test_user(name="Test User", email="test@example.com", password="password123"):
    """Create a test user and return their ID."""
    from werkzeug.security import generate_password_hash
    conn = db.get_db()
    password_hash = generate_password_hash(password)
    cursor = conn.execute(
        'INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)',
        (name, email, password_hash)
    )
    conn.commit()
    return cursor.lastrowid


def create_test_expense(user_id, amount=50.0, category="Food", date="2026-11-01", description="Test expense"):
    """Create a test expense and return its ID."""
    conn = db.get_db()
    cursor = conn.execute(
        'INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)',
        (user_id, amount, category, date, description)
    )
    conn.commit()
    return cursor.lastrowid


# ============================================================
# Unit tests for get_expense_by_id query helper
# ============================================================

class TestGetExpenseById:
    """Tests for the get_expense_by_id database helper."""

    def test_get_expense_by_id_valid_owner(self, app_context):
        """Valid expense_id with correct user_id returns the matching row."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # Get an existing expense from seed data
        conn = db.get_db()
        expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
        assert expense is not None

        # Call the helper
        result = queries.get_expense_by_id(expense['id'], user_id)

        assert result is not None
        assert result['id'] == expense['id']
        assert result['user_id'] == user_id
        assert result['amount'] == expense['amount']
        assert result['category'] == expense['category']
        assert result['date'] == expense['date']
        assert result['description'] == expense['description']

    def test_get_expense_by_id_wrong_user(self, app_context):
        """Valid expense_id with wrong user_id returns None."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # Get an existing expense from seed data
        conn = db.get_db()
        expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
        assert expense is not None

        # Create another user
        other_user_id = create_test_user("Other User", "other@test.com")

        # Call the helper with other user's ID
        result = queries.get_expense_by_id(expense['id'], other_user_id)

        assert result is None

    def test_get_expense_by_id_non_existent(self, app_context):
        """Non-existent expense_id returns None."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # Use an ID that doesn't exist
        result = queries.get_expense_by_id(99999, user_id)

        assert result is None


# ============================================================
# Unit tests for update_expense query helper
# ============================================================

class TestUpdateExpense:
    """Tests for the update_expense database helper."""

    def test_update_expense_valid_owner_updates_row(self, app_context):
        """Valid expense_id with correct user_id updates the row and returns 1."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # Create a test expense
        expense_id = create_test_expense(user_id, amount=25.0, category="Food", date="2026-11-10", description="Original")

        # Update the expense
        rows_affected = queries.update_expense(expense_id, user_id, 99.0, "Transport", "2026-11-11", "Updated")

        assert rows_affected == 1

        # Verify the row was updated in database
        conn = db.get_db()
        updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()

        assert updated is not None
        assert updated['amount'] == 99.0
        assert updated['category'] == "Transport"
        assert updated['date'] == "2026-11-11"
        assert updated['description'] == "Updated"

    def test_update_expense_wrong_user_no_change(self, app_context):
        """Valid expense_id with wrong user_id does not update the row and returns 0."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # Create a test expense for the original user
        expense_id = create_test_expense(user_id, amount=25.0, category="Food", date="2026-11-10", description="Original")

        # Create another user
        other_user_id = create_test_user("Other User", "other@test.com")

        # Try to update with other user's ID
        rows_affected = queries.update_expense(expense_id, other_user_id, 99.0, "Transport", "2026-11-11", "Updated")

        assert rows_affected == 0

        # Verify the row was NOT changed
        conn = db.get_db()
        unchanged = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()

        assert unchanged is not None
        assert unchanged['amount'] == 25.0
        assert unchanged['category'] == "Food"
        assert unchanged['date'] == "2026-11-10"
        assert unchanged['description'] == "Original"

    def test_update_expense_with_none_description(self, app_context):
        """Update expense with description=None stores NULL in database."""
        user_id = get_seed_user_id()
        assert user_id is not None

        expense_id = create_test_expense(user_id, amount=25.0, category="Food", date="2026-11-10", description="Has description")

        rows_affected = queries.update_expense(expense_id, user_id, 30.0, "Bills", "2026-11-12", None)

        assert rows_affected == 1

        conn = db.get_db()
        updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
        assert updated['description'] is None


# ============================================================
# Route tests for GET /expenses/<id>/edit
# ============================================================

class TestEditExpenseGetRoute:
    """Tests for GET /expenses/<id>/edit route."""

    def _login_user(self, client, user_id, name="Demo User"):
        """Helper to log in a user via session."""
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = name

    # --- Auth guard ---
    def test_unauthenticated_redirects_to_login(self, app_context):
        """Unauthenticated GET /expenses/<id>/edit redirects to /login (302)."""
        with app.test_client() as client:
            response = client.get('/expenses/1/edit', follow_redirects=False)
            assert response.status_code == 302
            assert '/login' in response.location

    # --- Authenticated, own expense ---
    def test_authenticated_own_expense_returns_200(self, app_context):
        """Authenticated GET for own expense returns 200."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            assert response.status_code == 200

    def test_authenticated_own_expense_form_pre_filled(self, app_context):
        """Form is pre-filled with the expense's current values."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            assert response.status_code == 200

            html = response.get_data(as_text=True)

            # Check amount is pre-filled
            assert f'value="{expense["amount"]}"' in html or f"value='{expense['amount']}'" in html

            # Check date is pre-filled
            assert f'value="{expense["date"]}"' in html or f"value='{expense['date']}'" in html

            # Check description is pre-filled
            if expense['description']:
                assert expense['description'] in html

    def test_authenticated_own_expense_category_pre_selected(self, app_context):
        """Category dropdown has the correct category pre-selected."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            assert response.status_code == 200

            html = response.get_data(as_text=True)

            # Check the correct category option has selected attribute
            # The template uses: {% if category == cat or (not category and expense.category == cat) %}selected{% endif %}
            assert f'value="{expense["category"]}" selected' in html or f'value="{expense["category"]}"selected' in html

    def test_authenticated_own_expense_form_structure(self, app_context):
        """Form has correct structure: POST method, correct action, all fields."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            html = response.get_data(as_text=True)

            # Form method and action
            assert 'method="POST"' in html or "method='POST'" in html
            assert f'action="/expenses/{expense["id"]}/edit"' in html or f"action='/expenses/{expense['id']}/edit'" in html

            # All required fields
            assert 'name="amount"' in html
            assert 'type="number"' in html
            assert 'step="0.01"' in html
            assert 'min="0.01"' in html
            assert 'required' in html

            assert 'name="category"' in html
            assert '<select' in html

            assert 'name="date"' in html
            assert 'type="date"' in html

            assert 'name="description"' in html

            # Submit button
            assert 'Save Changes' in html

            # Cancel link
            assert 'href="/profile"' in html or "href='/profile'" in html

    def test_authenticated_own_expense_all_categories_in_dropdown(self, app_context):
        """Category dropdown contains all 7 valid categories."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            html = response.get_data(as_text=True)

            for cat in VALID_CATEGORIES:
                assert f'value="{cat}"' in html

    def test_authenticated_own_expense_date_max_today(self, app_context):
        """Date input has max attribute set to today (not future)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            html = response.get_data(as_text=True)

            today = datetime.now().date().isoformat()
            assert f'max="{today}"' in html or f"max='{today}'" in html

    # --- Authenticated, other user's expense ---
    def test_authenticated_other_user_expense_returns_404(self, app_context):
        """Authenticated GET for another user's expense returns 404."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            # Create another user with an expense
            other_user_id = create_test_user("Other User", "other@test.com")
            other_expense_id = create_test_expense(other_user_id, amount=100.0, category="Shopping", date="2026-11-20")

            response = client.get(f'/expenses/{other_expense_id}/edit')
            assert response.status_code == 404

    # --- Authenticated, non-existent expense ---
    def test_authenticated_non_existent_expense_returns_404(self, app_context):
        """Authenticated GET for non-existent expense ID returns 404."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.get('/expenses/99999/edit')
            assert response.status_code == 404


# ============================================================
# Route tests for POST /expenses/<id>/edit
# ============================================================

class TestEditExpensePostRoute:
    """Tests for POST /expenses/<id>/edit route."""

    def _login_user(self, client, user_id, name="Demo User"):
        """Helper to log in a user via session."""
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = name

    # --- Auth guard ---
    def test_unauthenticated_redirects_to_login(self, app_context):
        """Unauthenticated POST /expenses/<id>/edit redirects to /login (302)."""
        with app.test_client() as client:
            response = client.post('/expenses/1/edit', data={
                'amount': '50.0',
                'category': 'Food',
                'date': '2026-11-01',
                'description': 'Updated'
            }, follow_redirects=False)
            assert response.status_code == 302
            assert '/login' in response.location

    # --- Happy path ---
    def test_authenticated_valid_data_redirects_to_profile(self, app_context):
        """Valid expense update redirects to /profile (302)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '75.50',
                'category': 'Transport',
                'date': '2026-11-10',
                'description': 'Updated expense'
            }, follow_redirects=False)

            assert response.status_code == 302
            assert '/profile' in response.location

    def test_authenticated_valid_data_updates_database(self, app_context):
        """Valid expense update reflects changes in the database."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None
            original_amount = expense['amount']
            original_category = expense['category']

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '99.99',
                'category': 'Health',
                'date': '2026-11-11',
                'description': 'New description'
            }, follow_redirects=False)

            assert response.status_code == 302

            # Verify database was updated
            updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense['id'],)).fetchone()
            assert updated['amount'] == 99.99
            assert updated['category'] == 'Health'
            assert updated['date'] == '2026-11-11'
            assert updated['description'] == 'New description'
            # Ensure it's a different value from original
            assert updated['amount'] != original_amount or updated['category'] != original_category

    def test_authenticated_valid_data_shows_flash_message(self, app_context):
        """Valid update shows 'Expense updated!' flash message on profile."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '50.0',
                'category': 'Food',
                'date': '2026-11-01',
                'description': 'Test'
            }, follow_redirects=True)

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'Expense updated!' in html

    # --- Other user's expense ---
    def test_authenticated_other_user_expense_returns_404(self, app_context):
        """Authenticated POST for another user's expense returns 404."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            other_user_id = create_test_user("Other User", "other@test.com")
            other_expense_id = create_test_expense(other_user_id, amount=100.0, category="Shopping", date="2026-11-20")

            response = client.post(f'/expenses/{other_expense_id}/edit', data={
                'amount': '50.0',
                'category': 'Food',
                'date': '2026-11-01',
                'description': 'Attempted update'
            })

            assert response.status_code == 404

            # Verify the other user's expense was NOT changed
            conn = db.get_db()
            unchanged = conn.execute("SELECT * FROM expenses WHERE id = ?", (other_expense_id,)).fetchone()
            assert unchanged['amount'] == 100.0
            assert unchanged['category'] == 'Shopping'

    # --- Validation: missing amount ---
    def test_missing_amount_returns_200_with_error(self, app_context):
        """Missing amount returns 200 with error message."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '',
                'category': 'Food',
                'date': '2026-11-01',
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'error' in html.lower() or 'amount' in html.lower()

    def test_missing_amount_preserves_submitted_values(self, app_context):
        """Missing amount re-renders form with submitted (not original) values."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '',
                'category': 'Transport',
                'date': '2026-11-15',
                'description': 'Submitted description'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)

            # Should preserve submitted values, not original
            assert 'Transport' in html
            assert '2026-11-15' in html
            assert 'Submitted description' in html

    # --- Validation: amount = 0 ---
    def test_zero_amount_returns_200_with_error(self, app_context):
        """Amount = 0 returns 200 with error message."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '0',
                'category': 'Food',
                'date': '2026-11-01',
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'greater than 0' in html.lower() or 'error' in html.lower()

    def test_zero_amount_preserves_submitted_values(self, app_context):
        """Zero amount preserves other submitted form values."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '0',
                'category': 'Health',
                'date': '2026-11-20',
                'description': 'Medicine update'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'Health' in html
            assert '2026-11-20' in html
            assert 'Medicine update' in html

    # --- Validation: non-numeric amount ---
    def test_non_numeric_amount_returns_200_with_error(self, app_context):
        """Non-numeric amount returns 200 with error message."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': 'abc',
                'category': 'Food',
                'date': '2026-11-01',
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'valid number' in html.lower() or 'error' in html.lower()

    def test_non_numeric_amount_preserves_submitted_values(self, app_context):
        """Non-numeric amount preserves other submitted form values."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': 'not-a-number',
                'category': 'Shopping',
                'date': '2026-11-22',
                'description': 'New shirt'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'Shopping' in html
            assert '2026-11-22' in html
            assert 'New shirt' in html

    # --- Validation: invalid category ---
    def test_invalid_category_returns_200_with_error(self, app_context):
        """Category not in fixed list returns 200 with error message."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '50.0',
                'category': 'InvalidCategory',
                'date': '2026-11-01',
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'invalid category' in html.lower() or 'error' in html.lower()

    def test_invalid_category_preserves_submitted_values(self, app_context):
        """Invalid category preserves other submitted form values."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '50.0',
                'category': 'FakeCategory',
                'date': '2026-11-01',
                'description': 'Test description'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert '50.0' in html  # amount preserved
            assert '2026-11-01' in html  # date preserved
            assert 'Test description' in html  # description preserved

    # --- Validation: invalid date string ---
    def test_invalid_date_string_returns_200_with_error(self, app_context):
        """Invalid date format returns 200 with error message."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '50.0',
                'category': 'Food',
                'date': 'not-a-date',
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'invalid date' in html.lower() or 'error' in html.lower()

    def test_invalid_date_preserves_submitted_values(self, app_context):
        """Invalid date preserves other submitted form values."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '25.0',
                'category': 'Entertainment',
                'date': 'invalid-date',
                'description': 'Movie update'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert '25.0' in html
            assert 'Entertainment' in html
            assert 'Movie update' in html

    # --- Validation: future date ---
    def test_future_date_returns_200_with_error(self, app_context):
        """Future date returns 200 with error message."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            future_date = (datetime.now().date() + timedelta(days=1)).isoformat()

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '50.0',
                'category': 'Food',
                'date': future_date,
                'description': 'Future expense'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'future' in html.lower() or 'error' in html.lower()

    # --- Validation: no description ---
    def test_no_description_saves_as_null(self, app_context):
        """Submitting without description saves expense with description = NULL."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '30.0',
                'category': 'Bills',
                'date': '2026-11-05',
                'description': ''  # empty string
            }, follow_redirects=False)

            assert response.status_code == 302
            assert '/profile' in response.location

            # Verify description is NULL in database
            updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense['id'],)).fetchone()
            assert updated['description'] is None

    def test_whitespace_only_description_becomes_null(self, app_context):
        """Description with only whitespace becomes NULL."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '20.0',
                'category': 'Food',
                'date': '2026-11-10',
                'description': '   '
            }, follow_redirects=False)

            assert response.status_code == 302

            updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense['id'],)).fetchone()
            assert updated['description'] is None

    # --- Validation: description whitespace stripped ---
    def test_description_whitespace_stripped(self, app_context):
        """Description with leading/trailing whitespace is stripped."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '20.0',
                'category': 'Food',
                'date': '2026-11-10',
                'description': '  Coffee with extra space  '
            }, follow_redirects=False)

            assert response.status_code == 302

            updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense['id'],)).fetchone()
            assert updated['description'] == 'Coffee with extra space'


# ============================================================
# Integration tests: Edit link on profile page
# ============================================================

class TestProfilePageEditLink:
    """Tests for the Edit link on the profile page transaction table."""

    def _login_user(self, client, user_id, name="Demo User"):
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = name

    def test_profile_page_has_actions_column_header(self, app_context):
        """Profile page transaction table has 'Actions' column header."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.get('/profile')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            assert '<th>Actions</th>' in html

    def test_profile_page_each_transaction_has_edit_link(self, app_context):
        """Each transaction row has an Edit link pointing to /expenses/<id>/edit."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.get('/profile')
            assert response.status_code == 200

            html = response.get_data(as_text=True)

            # Get all expenses for this user
            conn = db.get_db()
            expenses = conn.execute("SELECT id FROM expenses WHERE user_id = ?", (user_id,)).fetchall()

            for expense in expenses:
                edit_url = f'/expenses/{expense["id"]}/edit'
                # Check the link exists with correct href
                assert f'href="{edit_url}"' in html or f"href='{edit_url}'" in html
                # Check link text
                assert 'Edit' in html

    def test_edit_link_navigates_to_correct_form(self, app_context):
        """Clicking an Edit link navigates to the correct edit form."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            assert 'Edit Expense' in html
            assert 'Save Changes' in html
            # Form should be pre-filled with this expense's data
            assert str(expense['amount']) in html
            assert expense['date'] in html


# ============================================================
# Edge cases and additional tests
# ============================================================

class TestEditExpenseEdgeCases:
    """Additional edge cases for edit expense feature."""

    def _login_user(self, client, user_id, name="Demo User"):
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = name

    def test_all_seven_categories_accepted_on_update(self, app_context):
        """All 7 valid categories are accepted and stored correctly on update."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)
            conn = db.get_db()

            for cat in VALID_CATEGORIES:
                # Create a fresh expense for each category test
                expense_id = create_test_expense(user_id, amount=10.0, category="Food", date="2026-11-01", description=f"Test {cat}")

                response = client.post(f'/expenses/{expense_id}/edit', data={
                    'amount': '10.0',
                    'category': cat,
                    'date': '2026-11-01',
                    'description': f'Updated to {cat}'
                }, follow_redirects=False)

                assert response.status_code == 302, f"Category {cat} should be valid on update"

                # Verify stored
                expense = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
                assert expense['category'] == cat
                assert expense['description'] == f'Updated to {cat}'

    def test_amount_with_decimal_precision_on_update(self, app_context):
        """Amount with decimal precision (e.g., 50.99) is stored correctly on update."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '50.99',
                'category': 'Food',
                'date': '2026-11-01',
                'description': 'Precise amount update'
            }, follow_redirects=False)

            assert response.status_code == 302

            updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense['id'],)).fetchone()
            assert updated['amount'] == 50.99

    def test_today_date_accepted_on_update(self, app_context):
        """Today's date is accepted (not considered future) on update."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            today = datetime.now().date().isoformat()

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '25.0',
                'category': 'Food',
                'date': today,
                'description': 'Today expense update'
            }, follow_redirects=False)

            assert response.status_code == 302

            updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense['id'],)).fetchone()
            assert updated['date'] == today

    def test_form_retains_amount_on_validation_error(self, app_context):
        """Form retains the exact amount string entered on validation error."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': 'abc',  # invalid
                'category': 'Food',
                'date': '2026-11-01',
                'description': 'Test'
            })

            assert response.status_code == 200
            html = response.get_data(as_text=True)
            # The invalid amount value should be preserved in the input
            assert 'abc' in html

    def test_form_retains_category_on_validation_error(self, app_context):
        """Form retains selected category on validation error."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/edit', data={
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
        """Cancel link on edit expense form points to /profile."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            html = response.get_data(as_text=True)

            assert 'href="/profile"' in html or "href='/profile'" in html
            assert 'Cancel' in html or 'cancel' in html.lower()

    def test_update_expense_does_not_change_user_id(self, app_context):
        """Update expense does not allow changing the user_id (ownership preserved)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            # Update the expense
            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '99.0',
                'category': 'Transport',
                'date': '2026-11-11',
                'description': 'Updated'
            }, follow_redirects=False)

            assert response.status_code == 302

            # Verify user_id is unchanged
            updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense['id'],)).fetchone()
            assert updated['user_id'] == user_id

    def test_update_expense_does_not_change_created_at(self, app_context):
        """Update expense does not modify the created_at timestamp."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None
            original_created_at = expense['created_at']

            # Update the expense
            response = client.post(f'/expenses/{expense["id"]}/edit', data={
                'amount': '99.0',
                'category': 'Transport',
                'date': '2026-11-11',
                'description': 'Updated'
            }, follow_redirects=False)

            assert response.status_code == 302

            # Verify created_at is unchanged
            updated = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense['id'],)).fetchone()
            assert updated['created_at'] == original_created_at

    def test_edit_form_shows_original_values_on_initial_get(self, app_context):
        """Initial GET shows original expense values, not empty form."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.get(f'/expenses/{expense["id"]}/edit')
            html = response.get_data(as_text=True)

            # Should show original values
            assert str(expense['amount']) in html
            assert expense['date'] in html
            assert expense['category'] in html
            if expense['description']:
                assert expense['description'] in html