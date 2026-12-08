"""Provision a trusted owner before the public HTTP server accepts requests."""
import hmac
import os
import secrets

from accounts import AccountError, clean_name, credentials, password_digest


def provision_owner(accounts, environment=None):
    env = os.environ if environment is None else environment
    email = env.get('TRAFFIC_OWNER_EMAIL', '').strip()
    password = env.get('TRAFFIC_OWNER_PASSWORD', '')
    if not email and not password:
        return False  # preserve existing deployments without owner configuration
    if not email or not password:
        raise AccountError('Set both TRAFFIC_OWNER_EMAIL and TRAFFIC_OWNER_PASSWORD.')
    email, password = credentials({'email': email, 'password': password})
    name = clean_name(env.get('TRAFFIC_OWNER_NAME', 'Chủ website'), 'họ tên', 100)
    with accounts.database() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        if row is None:
            salt = secrets.token_bytes(16)
            user_id = db.execute(
                'INSERT INTO users(full_name,email,password_hash,salt) VALUES(?,?,?,?)',
                (name, email, password_digest(password, salt), salt),
            ).lastrowid
        else:
            if not hmac.compare_digest(password_digest(password, row['salt']), row['password_hash']):
                raise AccountError('Owner account already exists with a different password. No admin rights granted; resolve the account securely before starting.')
            user_id = row['id']
        result = db.execute('INSERT OR IGNORE INTO admins(user_id) VALUES(?)', (user_id,))
        if result.rowcount:
            # Never elevate old sessions from a previously ordinary account.
            db.execute('DELETE FROM sessions WHERE user_id=?', (user_id,))
        db.execute("DELETE FROM access_blocks WHERE kind='user' AND target=?", (str(user_id),))
        db.execute("DELETE FROM access_blocks WHERE kind='visitor' AND target IN (SELECT id FROM visitors WHERE user_id=?)", (user_id,))
    return True
