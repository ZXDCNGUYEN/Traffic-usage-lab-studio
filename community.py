"""Opt-in, pseudonymous community milestones, never raw activity logs."""
import secrets
import hmac
import os
from accounts import AccountError, clean_name, credentials, password_digest
from web_capacity import AUTH_SLOTS

MILESTONES = {'map','route','simulation','library','tutorial'}

def initialize(a):
    with a.database() as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS community_profiles (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            alias TEXT NOT NULL UNIQUE);
            CREATE TABLE IF NOT EXISTS community_milestones (
            user_id INTEGER NOT NULL REFERENCES community_profiles(user_id) ON DELETE CASCADE,
            milestone TEXT NOT NULL, PRIMARY KEY(user_id,milestone));''')

def profile(a, uid):
    with a.database() as db:
        row = db.execute('SELECT alias FROM community_profiles WHERE user_id=?',(uid,)).fetchone()
        items = [r[0] for r in db.execute('SELECT milestone FROM community_milestones WHERE user_id=? ORDER BY milestone',(uid,))]
    return {'enabled':bool(row),'alias':row[0] if row else None,'milestones':items}

def get(h, app, path):
    u=h.user(); a=app.ACCOUNTS; initialize(a)
    if path == '/api/community/profile':
        result=profile(a,u['id']);result['canChangePassword']=not (u['email']==os.environ.get('TRAFFIC_OWNER_EMAIL','').strip().casefold() and hasattr(h.server,'public_host'))
        return result
    if path == '/api/community/feed':
        with a.database() as db:
            rows=db.execute('''SELECT p.alias,m.milestone FROM community_profiles p JOIN community_milestones m USING(user_id)
                WHERE NOT EXISTS(SELECT 1 FROM access_blocks b WHERE b.kind='user' AND b.target=CAST(p.user_id AS TEXT))
                ORDER BY p.alias,m.milestone LIMIT 200''').fetchall()
        return {'items':[dict(r) for r in rows], 'scope':'Self-reported, opt-in milestones only. No timestamps or personal details.'}
    raise app.ApiError(404,'Không tìm thấy API.')

def post(h,app,path,p):
    u=h.user(); a=app.ACCOUNTS; uid=u['id']; initialize(a)
    if path == '/api/community/profile':
        enabled=p.get('enabled');
        if type(enabled) is not bool: raise AccountError('Cài đặt chia sẻ không hợp lệ.')
        with a.database() as db:
            if enabled: db.execute('INSERT OR IGNORE INTO community_profiles VALUES (?,?)',(uid,'Explorer-'+secrets.token_hex(6).upper()))
            else:
                db.execute('DELETE FROM community_profiles WHERE user_id=?',(uid,))
                # Projects may not exist in databases created by older test fixtures.
                db.execute('CREATE TABLE IF NOT EXISTS research_projects (id TEXT PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, title TEXT NOT NULL, snapshot TEXT NOT NULL, created INTEGER NOT NULL, shared INTEGER NOT NULL DEFAULT 0)')
                db.execute('UPDATE research_projects SET shared=0 WHERE owner_id=?',(uid,))
        return profile(a,uid)
    if path == '/api/community/milestone':
        m=p.get('milestone'); enabled=p.get('enabled')
        if not isinstance(m,str) or m not in MILESTONES or type(enabled) is not bool: raise AccountError('Mốc hoạt động không hợp lệ.')
        with a.database() as db:
            if not db.execute('SELECT 1 FROM community_profiles WHERE user_id=?',(uid,)).fetchone(): raise app.ApiError(403,'Bật chia sẻ trước khi công khai mốc.')
            if enabled: db.execute('INSERT OR IGNORE INTO community_milestones VALUES (?,?)',(uid,m))
            else: db.execute('DELETE FROM community_milestones WHERE user_id=? AND milestone=?',(uid,m))
        return profile(a,uid)
    if path == '/api/community/password':
        if u['email']==os.environ.get('TRAFFIC_OWNER_EMAIL','').strip().casefold() and hasattr(h.server,'public_host'):
            raise app.ApiError(403,'Mật khẩu Owner Admin được quản lý bằng cấu hình máy chủ.')
        _, old=credentials({'email':u['email'],'password':p.get('currentPassword')})
        _, new=credentials({'email':u['email'],'password':p.get('newPassword')})
        if old==new: raise AccountError('Chọn mật khẩu khác mật khẩu hiện tại.')
        if not AUTH_SLOTS.acquire(blocking=False): raise app.ApiError(503,'Đang bận xử lý xác thực. Thử lại sau.')
        try:
            with a.database() as db:
                db.execute('BEGIN IMMEDIATE')
                row=db.execute('SELECT password_hash,salt FROM users WHERE id=?',(uid,)).fetchone()
                if row is None or not hmac.compare_digest(password_digest(old,row['salt']),row['password_hash']):
                    raise app.ApiError(401,'Mật khẩu hiện tại chưa đúng.')
                salt=secrets.token_bytes(16)
                db.execute('UPDATE users SET password_hash=?,salt=? WHERE id=?',(password_digest(new,salt),salt,uid))
                db.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
        finally: AUTH_SLOTS.release()
        return {'changed':True}
    if path == '/api/community/name':
        name=clean_name(p.get('fullName'),'tên hiển thị',100)
        with a.database() as db: db.execute('UPDATE users SET full_name=? WHERE id=?',(name,uid))
        return {'fullName':name}
    raise app.ApiError(404,'Không tìm thấy API.')
