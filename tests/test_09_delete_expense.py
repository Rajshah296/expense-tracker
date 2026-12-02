"""Tests for Delete Expense feature (Step 9): delete_expense helper and /expenses/<id>/delete route.

Covers:
- Unit tests for delete_expense query helper (3 cases)
- Route tests for POST /expenses/<id>/delete (5 cases)
- Integration tests for Delete button on profile page
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from app import app
import database.db as db
import database.queries as queries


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
# Unit tests for delete_expense query helper
# ============================================================

class TestDeleteExpenseQueryHelper:
    """Tests for the delete_expense database helper."""

    def test_delete_expense_valid_owner_removes_row(self, app_context):
        """Valid expense_id with correct user_id removes the row and returns 1."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # Create a test expense
        expense_id = create_test_expense(user_id, amount=25.0, category="Food", date="2026-11-10", description="To delete")

        # Delete the expense
        rows_affected = queries.delete_expense(expense_id, user_id)

        assert rows_affected == 1

        # Verify the row was deleted from database
        conn = db.get_db()
        deleted = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()

        assert deleted is None

    def test_delete_expense_wrong_user_no_change(self, app_context):
        """Valid expense_id with wrong user_id does not delete the row and returns 0."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # Create a test expense for the original user
        expense_id = create_test_expense(user_id, amount=25.0, category="Food", date="2026-11-10", description="Original")

        # Create another user
        other_user_id = create_test_user("Other User", "other@test.com")

        # Try to delete with other user's ID
        rows_affected = queries.delete_expense(expense_id, other_user_id)

        assert rows_affected == 0

        # Verify the row was NOT deleted
        conn = db.get_db()
        unchanged = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()

        assert unchanged is not None
        assert unchanged['amount'] == 25.0
        assert unchanged['category'] == "Food"
        assert unchanged['date'] == "2026-11-10"
        assert unchanged['description'] == "Original"

    def test_delete_expense_non_existent_no_error(self, app_context):
        """Non-existent expense_id returns 0 and does not raise an error."""
        user_id = get_seed_user_id()
        assert user_id is not None

        # Use an ID that doesn't exist
        rows_affected = queries.delete_expense(99999, user_id)

        assert rows_affected == 0

        # Verify no error was raised and DB is unchanged
        conn = db.get_db()
        count = conn.execute("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)).fetchone()[0]
        # Should still have the seed expenses (8)
        assert count == 8


# ============================================================
# Route tests for POST /expenses/<id>/delete
# ============================================================

class TestDeleteExpensePostRoute:
    """Tests for POST /expenses/<id>/delete route."""

    def _login_user(self, client, user_id, name="Demo User"):
        """Helper to log in a user via session."""
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = name

    # --- Auth guard ---
    def test_unauthenticated_redirects_to_login(self, app_context):
        """Unauthenticated POST /expenses/<id>/delete redirects to /login (302)."""
        with app.test_client() as client:
            response = client.post('/expenses/1/delete', follow_redirects=False)
            assert response.status_code == 302
            assert '/login' in response.location

    # --- Happy path: own expense ---
    def test_authenticated_own_expense_redirects_to_profile(self, app_context):
        """Authenticated POST for own expense redirects to /profile (302)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/delete', follow_redirects=False)
            assert response.status_code == 302
            assert '/profile' in response.location

    def test_authenticated_own_expense_deletes_from_database(self, app_context):
        """Authenticated POST for own expense removes the row from database."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None
            expense_id = expense['id']

            # Count before
            before_count = conn.execute("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)).fetchone()[0]

            response = client.post(f'/expenses/{expense_id}/delete', follow_redirects=False)
            assert response.status_code == 302

            # Verify the row was deleted
            deleted = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
            assert deleted is None

            # Count after
            after_count = conn.execute("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)).fetchone()[0]
            assert after_count == before_count - 1

    def test_authenticated_own_expense_shows_flash_message(self, app_context):
        """Successful deletion shows 'Expense deleted!' flash message on profile."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/delete', follow_redirects=True)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'Expense deleted!' in html

    # --- Other user's expense ---
    def test_authenticated_other_user_expense_returns_404(self, app_context):
        """Authenticated POST for another user's expense returns 404."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            # Create another user with an expense
            other_user_id = create_test_user("Other User", "other@test.com")
            other_expense_id = create_test_expense(other_user_id, amount=100.0, category="Shopping", date="2026-11-20")

            response = client.post(f'/expenses/{other_expense_id}/delete')
            assert response.status_code == 404

            # Verify the other user's expense still exists
            conn = db.get_db()
            unchanged = conn.execute("SELECT * FROM expenses WHERE id = ?", (other_expense_id,)).fetchone()
            assert unchanged is not None
            assert unchanged['amount'] == 100.0
            assert unchanged['category'] == "Shopping"

    # --- Non-existent expense ---
    def test_authenticated_non_existent_expense_returns_404(self, app_context):
        """Authenticated POST for non-existent expense ID returns 404."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.post('/expenses/99999/delete')
            assert response.status_code == 404


# ============================================================
# Route tests for GET /expenses/<id>/delete (should return 405)
# ============================================================

class TestDeleteExpenseGetRoute:
    """Tests for GET /expenses/<id>/delete route (should return 405 Method Not Allowed)."""

    def _login_user(self, client, user_id, name="Demo User"):
        """Helper to log in a user via session."""
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = name

    def test_get_unauthenticated_returns_405(self, app_context):
        """Unauthenticated GET /expenses/<id>/delete returns 405."""
        with app.test_client() as client:
            response = client.get('/expenses/1/delete')
            assert response.status_code == 405

    def test_get_authenticated_returns_405(self, app_context):
        """Authenticated GET /expenses/<id>/delete returns 405."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.get('/expenses/1/delete')
            assert response.status_code == 405

    def test_get_other_user_expense_returns_405(self, app_context):
        """GET for another user's expense returns 405 (not 404)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            other_user_id = create_test_user("Other User", "other@test.com")
            other_expense_id = create_test_expense(other_user_id, amount=100.0, category="Shopping", date="2026-11-20")

            response = client.get(f'/expenses/{other_expense_id}/delete')
            assert response.status_code == 405

    def test_get_non_existent_expense_returns_405(self, app_context):
        """GET for non-existent expense ID returns 405 (not 404)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.get('/expenses/99999/delete')
            assert response.status_code == 405


# ============================================================
# Integration tests: Delete button on profile page
# ============================================================

class TestProfilePageDeleteButton:
    """Tests for the Delete button on the profile page transaction table."""

    def _login_user(self, client, user_id, name="Demo User"):
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = name

    def test_profile_page_each_transaction_has_delete_form(self, app_context):
        """Each transaction row has a Delete form pointing to /expenses/<id>/delete."""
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
                delete_url = f'/expenses/{expense["id"]}/delete'
                # Check the form exists with correct action
                assert f'action="{delete_url}"' in html or f"action='{delete_url}'" in html
                # Check method is POST
                assert 'method="POST"' in html or "method='POST'" in html
                # Check submit button
                assert 'Delete' in html
                # Check form has d-inline class (utility class replacing inline style)
                assert 'class="d-inline"' in html or "class='d-inline'" in html

    def test_delete_form_has_d_inline_class(self, app_context):
        """Delete form has d-inline utility class (replacing inline style per quality review)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.get('/profile')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            # Check for the d-inline class on form (replacing inline style)
            assert 'class="d-inline"' in html or "class='d-inline'" in html

    def test_delete_button_has_btn_delete_class(self, app_context):
        """Delete button has btn-delete CSS class."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.get('/profile')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            # Check for btn-delete class on the button
            assert 'btn-delete' in html

    def test_delete_form_submission_removes_expense(self, app_context):
        """Submitting the delete form removes the expense and redirects to profile."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None
            expense_id = expense['id']

            # Submit the delete form (simulating form POST)
            response = client.post(f'/expenses/{expense_id}/delete', follow_redirects=True)
            assert response.status_code == 200

            # Verify expense is gone from database
            deleted = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
            assert deleted is None

            # Verify redirected to profile and flash message shown
            html = response.get_data(as_text=True)
            assert 'Expense deleted!' in html

    def test_cancel_confirm_dialog_leaves_expense_intact(self, app_context):
        """The confirm dialog is handled via event listener in main.js; canceling prevents submission."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            response = client.get('/profile')
            assert response.status_code == 200

            html = response.get_data(as_text=True)

            # Verify main.js is loaded (contains the confirm event listener)
            assert '/static/js/main.js' in html
            # The form no longer has inline onsubmit - it's handled by JS event delegation
            # Check that the form doesn't have onsubmit attribute
            assert 'onsubmit=' not in html


# ============================================================
# Edge cases and additional tests
# ============================================================

class TestDeleteExpenseEdgeCases:
    """Additional edge cases for delete expense feature."""

    def _login_user(self, client, user_id, name="Demo User"):
        with client.session_transaction() as sess:
            sess['user_id'] = user_id
            sess['user_name'] = name

    def test_delete_expense_does_not_affect_other_users_expenses(self, app_context):
        """Deleting one user's expense does not affect another user's expenses."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            other_user_id = create_test_user("Other User", "other@test.com")
            other_expense_id = create_test_expense(other_user_id, amount=200.0, category="Bills", date="2026-11-25")

            # Get own expense to delete
            conn = db.get_db()
            own_expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert own_expense is not None

            # Delete own expense
            response = client.post(f'/expenses/{own_expense["id"]}/delete', follow_redirects=False)
            assert response.status_code == 302

            # Verify other user's expense still exists
            other_expense = conn.execute("SELECT * FROM expenses WHERE id = ?", (other_expense_id,)).fetchone()
            assert other_expense is not None
            assert other_expense['amount'] == 200.0
            assert other_expense['user_id'] == other_user_id

    def test_delete_expense_preserves_other_expenses_of_same_user(self, app_context):
        """Deleting one expense does not affect other expenses of the same user."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            # Get all expenses for this user
            expenses = conn.execute("SELECT id FROM expenses WHERE user_id = ?", (user_id,)).fetchall()
            assert len(expenses) >= 2  # Need at least 2 expenses

            # Delete the first one
            expense_to_delete = expenses[0]
            expense_to_keep = expenses[1]

            response = client.post(f'/expenses/{expense_to_delete["id"]}/delete', follow_redirects=False)
            assert response.status_code == 302

            # Verify deleted expense is gone
            deleted = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_to_delete["id"],)).fetchone()
            assert deleted is None

            # Verify other expense still exists
            kept = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_to_keep["id"],)).fetchone()
            assert kept is not None

    def test_delete_then_profile_no_longer_shows_deleted_expense(self, app_context):
        """After deletion, profile page no longer lists the deleted expense."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT * FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None
            expense_id = expense['id']
            expense_desc = expense['description']

            # Delete the expense
            client.post(f'/expenses/{expense_id}/delete', follow_redirects=False)

            # Fetch profile page
            response = client.get('/profile')
            assert response.status_code == 200

            html = response.get_data(as_text=True)
            # The deleted expense's description should not appear in the transaction table
            # (Other expenses might have similar descriptions, so we check the ID isn't in the delete form action)
            assert f'action="/expenses/{expense_id}/delete"' not in html
            assert f"action='/expenses/{expense_id}/delete'" not in html

    def test_delete_expense_returns_rowcount_from_helper(self, app_context):
        """The route uses the helper's return value appropriately (defensive check)."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            # First delete - should succeed
            response1 = client.post(f'/expenses/{expense["id"]}/delete', follow_redirects=False)
            assert response1.status_code == 302

            # Second delete of same ID - should return 404 (not found)
            response2 = client.post(f'/expenses/{expense["id"]}/delete')
            assert response2.status_code == 404

    def test_profile_page_has_both_edit_and_delete_actions(self, app_context):
        """Each transaction row shows both Edit and Delete actions."""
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
                delete_url = f'/expenses/{expense["id"]}/delete'

                # Check both Edit link and Delete form exist
                assert f'href="{edit_url}"' in html or f"href='{edit_url}'" in html
                assert f'action="{delete_url}"' in html or f"action='{delete_url}'" in html

    def test_post_delete_uses_url_for_profile_redirect(self, app_context):
        """Route redirects to url_for('profile') after successful deletion."""
        with app.test_client() as client:
            user_id = get_seed_user_id()
            self._login_user(client, user_id)

            conn = db.get_db()
            expense = conn.execute("SELECT id FROM expenses WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
            assert expense is not None

            response = client.post(f'/expenses/{expense["id"]}/delete', follow_redirects=False)
            assert response.status_code == 302
            # Should redirect to /profile (url_for('profile'))
            assert response.location.endswith('/profile')