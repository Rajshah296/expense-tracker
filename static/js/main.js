// main.js — students will add JavaScript here as features are built

// Delete confirmation for expense forms
document.addEventListener('submit', (e) => {
    const form = e.target;
    if (form.matches('form[action*="/delete"]')) {
        if (!confirm('Delete this expense?')) {
            e.preventDefault();
        }
    }
});
