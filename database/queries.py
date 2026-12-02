"""Pure query helpers for the profile page — no Flask imports."""

from database.db import get_db
from datetime import datetime

# Valid expense categories — source of truth for the domain
VALID_CATEGORIES = ("Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other")


def get_user_by_id(user_id: int):
    """Fetch user profile info by ID.

    Returns:
        dict with keys: name, email, member_since, initials
        or None if user not found
    """
    db = get_db()
    row = db.execute(
        'SELECT name, email, created_at FROM users WHERE id = ?',
        (user_id,)
    ).fetchone()

    if row is None:
        return None

    # Parse created_at and format as "Month YYYY"
    try:
        created = datetime.fromisoformat(row['created_at'])
        member_since = created.strftime('%B %Y')
    except (ValueError, TypeError):
        member_since = 'Unknown'

    return {
        'name': row['name'],
        'email': row['email'],
        'member_since': member_since,
        'initials': row['name'][0].upper() if row['name'] else 'U'
    }


def get_summary_stats(user_id: int, date_from: str = None, date_to: str = None):
    """Compute summary statistics for a user.

    Returns:
        dict with keys: total_spent (float), transaction_count (int), top_category (str)
    """
    db = get_db()

    # Build base query and params
    base_query = '''
        SELECT
            COALESCE(SUM(amount), 0) as total_spent,
            COUNT(*) as transaction_count
        FROM expenses WHERE user_id = ?
    '''
    params = [user_id]
    if date_from and date_to:
        base_query += " AND date BETWEEN ? AND ?"
        params.extend([date_from, date_to])

    row = db.execute(base_query, params).fetchone()

    total_spent = row['total_spent'] or 0.0
    transaction_count = row['transaction_count'] or 0

    # Find top category by total amount
    top_category_query = '''
        SELECT category
        FROM expenses
        WHERE user_id = ?
    '''
    top_category_params = [user_id]
    if date_from and date_to:
        top_category_query += " AND date BETWEEN ? AND ?"
        top_category_params.extend([date_from, date_to])
    top_category_query += '''
        GROUP BY category
        ORDER BY SUM(amount) DESC
        LIMIT 1
    '''

    top_category_row = db.execute(top_category_query, top_category_params).fetchone()

    top_category = top_category_row['category'] if top_category_row else '—'

    return {
        'total_spent': total_spent,
        'transaction_count': transaction_count,
        'top_category': top_category
    }


def get_recent_transactions(user_id: int, date_from: str = None, date_to: str = None, limit: int = 10):
    """Fetch recent transactions for a user, newest first.

    Returns:
        List of dicts with keys: id, date, description, category, amount
    """
    db = get_db()

    # Build base query and params
    base_query = '''
        SELECT id, date, description, category, amount
        FROM expenses
        WHERE user_id = ?
    '''
    params = [user_id]
    if date_from and date_to:
        base_query += " AND date BETWEEN ? AND ?"
        params.extend([date_from, date_to])
    base_query += '''
        ORDER BY date DESC, created_at DESC
        LIMIT ?
    '''
    params.append(limit)

    rows = db.execute(base_query, params).fetchall()

    return [
        {
            'id': row['id'],
            'date': row['date'],
            'description': row['description'] or '',
            'category': row['category'],
            'amount': row['amount']
        }
        for row in rows
    ]


def get_category_breakdown(user_id: int, date_from: str = None, date_to: str = None):
    """Get per-category breakdown with percentages.

    Returns:
        List of dicts with keys: category, total, percentage (int)
        Ordered by total descending. Percentages sum to 100.
    """
    db = get_db()

    # Build base query and params
    base_query = '''
        SELECT category, SUM(amount) as total
        FROM expenses
        WHERE user_id = ?
    '''
    params = [user_id]
    if date_from and date_to:
        base_query += " AND date BETWEEN ? AND ?"
        params.extend([date_from, date_to])
    base_query += '''
        GROUP BY category
        ORDER BY total DESC
    '''

    rows = db.execute(base_query, params).fetchall()

    if not rows:
        return []

    # Convert to list of dicts and compute total
    categories = [{'category': row['category'], 'total': row['total']} for row in rows]
    total = sum(c['total'] for c in categories)

    if total == 0:
        return []

    # Compute raw percentages
    for c in categories:
        c['pct_raw'] = (c['total'] / total) * 100

    # Round to integers
    for c in categories:
        c['percentage'] = round(c['pct_raw'])

    # Adjust largest category to absorb rounding difference
    pct_sum = sum(c['percentage'] for c in categories)
    if pct_sum != 100 and categories:
        diff = 100 - pct_sum
        categories[0]['percentage'] += diff

    # Return clean dicts with expected keys
    return [
        {'category': c['category'], 'total': c['total'], 'percentage': c['percentage']}
        for c in categories
    ]


def get_expense_by_id(expense_id: int, user_id: int):
    """Fetch a single expense by ID, scoped to the user.

    Returns:
        sqlite3.Row if found and owned by user, else None.
        sqlite3.Row supports key access (row['col']) and iteration.
    """
    db = get_db()
    row = db.execute(
        'SELECT * FROM expenses WHERE id = ? AND user_id = ?',
        (expense_id, user_id)
    ).fetchone()
    return row


def update_expense(expense_id: int, user_id: int, amount: float, category: str, date: str, description: str = None) -> int:
    """Update an existing expense for a user.

    Returns:
        Number of rows affected (0 if not found or not owned by user).
    """
    db = get_db()
    cursor = db.execute(
        'UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? WHERE id = ? AND user_id = ?',
        (amount, category, date, description, expense_id, user_id)
    )
    db.commit()
    return cursor.rowcount


def insert_expense(user_id: int, amount: float, category: str, date: str, description: str = None) -> int:
    """Insert a new expense for a user.

    Returns:
        The new expense's ID.
    """
    db = get_db()
    cursor = db.execute(
        'INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)',
        (user_id, amount, category, date, description)
    )
    db.commit()
    return cursor.lastrowid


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
