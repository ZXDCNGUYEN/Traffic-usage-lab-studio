"""V3 control plane: aggregate-only, session-authorized APIs, no raw camera access."""
import time, sqlite3, os, json, logging
from contextlib import closing
from pathlib import Path
from accounts import AccountError
from lab_data import METRICS
VERSION = '3.3.0'
LOG = logging.getLogger('traffic')
ROOT = Path(__file__).resolve().parent
PUBLISHED = json.loads((ROOT/'web/published-traffic.json').read_text(encoding='utf-8'))

def initialize(accounts):
    with accounts.database() as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS v3_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS v3_feedback (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, text TEXT NOT NULL, created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS v3_audit (id INTEGER PRIMARY KEY, user_id INTEGER, action TEXT NOT NULL, created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS v3_roles (user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, role TEXT NOT NULL CHECK(role IN ('research','traffic')));''')

def settings(accounts):
    with accounts.database() as db:
        return {r['key']:r['value'] for r in db.execute('SELECT key,value FROM v3_settings')}

def maintenance(accounts):
    return settings(accounts).get('maintenance') == '1'

def role(accounts, user_id):
    with accounts.database() as db:
        r=db.execute('SELECT role FROM v3_roles WHERE user_id=?',(user_id,)).fetchone()
    return r['role'] if r else 'citizen'

def audit(db, uid, action):
    db.execute('INSERT INTO v3_audit(user_id,action,created) VALUES(?,?,?)',(uid,action,int(time.time())))
    db.execute('DELETE FROM v3_audit WHERE id NOT IN (SELECT id FROM v3_audit ORDER BY id DESC LIMIT 1000)')

def get(handler, app, path, query):
    from urllib.parse import parse_qs
    a=app.ACCOUNTS; lab=app.LAB
    if path == '/api/v3/status':
        s=settings(a)
        return {'version':VERSION,'maintenance':s.get('maintenance')=='1','notice':s.get('notice',''), 'storage':'configured external directory' if os.environ.get('TRAFFIC_DATA_DIR') else 'local filesystem', 'role': 'admin' if lab.is_admin(handler.user_id) else role(a,handler.user_id) if handler.user_id else 'guest'}
    if path == '/api/v3/open':
        return {'version':VERSION,'kind':'historical published references; not live','data':PUBLISHED}
    if path == '/api/v3/traffic':
        u=handler.user()
        if not lab.is_admin(u['id']) and role(a,u['id']) != 'traffic':
            raise app.ApiError(403,'Cần vai trò quản lý được cấp quyền.')
        import traffic_extensions as ext
        known={x['id'] for x in ext.CATALOG['locations']}
        result=ext.overview(a)
        return {'rows':[r for r in result['rows'] if r['location'] in known and r['cameras']>=3], 'scope':'Chỉ tổng hợp tự nguyện tại vị trí chuẩn, tối thiểu 3 camera; 24 giờ. Không phải dữ liệu chính thức.'}
    if path == '/api/v3/heatmap':
        u=handler.user()
        import traffic_extensions as ext
        known={x['id'] for x in ext.CATALOG['locations']}
        with a.database() as db:
            rows=db.execute("SELECT place_key AS location, AVG(value) AS mean, COUNT(*) AS samples FROM library WHERE owner_id=? AND metric='flow_vehicles_per_min' AND observed_at>=? GROUP BY place_key",(u['id'],int(time.time())-86400)).fetchall()
        return {'rows':[dict(r) for r in rows if r['location'] in known], 'unit':'xe/phút','scope':'Chỉ số đo cá nhân 24 giờ; lưu lượng, không phải mật độ.'}
    if path == '/api/v3/replay':
        u=handler.user(); q=parse_qs(query); metric=q.get('metric',['flow_vehicles_per_min'])[0]; place=q.get('place',[''])[0]
        if metric not in METRICS or not place.strip() or len(place)>100: raise AccountError('Chọn mã đoạn đường và chỉ số hợp lệ.')
        with a.database() as db:
            rows=db.execute('''SELECT (observed_at/3600)*3600 AS hour,COUNT(*) AS samples,AVG(value) AS mean FROM library WHERE owner_id=? AND metric=? AND (?='' OR place_key=?) AND observed_at>=? GROUP BY hour ORDER BY hour DESC LIMIT 168''',(u['id'],metric,place,place.casefold(),int(time.time())-7*86400)).fetchall()
        return {'metric':metric,'unit':METRICS[metric][1],'rows':[dict(r) for r in reversed(rows)],'scope':'Chỉ số đo của tài khoản hiện tại; trung bình theo giờ, 7 ngày gần nhất.'}
    if path == '/api/v3/admin':
        handler.admin()
        with a.database() as db:
            feedback=[dict(r) for r in db.execute('SELECT id,text,created FROM v3_feedback ORDER BY id DESC LIMIT 100')]
            events=[dict(r) for r in db.execute('SELECT action,created FROM v3_audit ORDER BY id DESC LIMIT 100')]
        return {'settings':settings(a),'feedback':feedback,'audit':events}
    return None

def post(handler, app, path, p):
    a=app.ACCOUNTS
    if path == '/api/v3/feedback':
        u=handler.user(); msg=p.get('text'); now=int(time.time())
        if not isinstance(msg,str) or not 5<=len(msg.strip())<=1000: raise AccountError('Góp ý cần 5–1000 ký tự.')
        with a.database() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM v3_feedback WHERE user_id=? AND created>?',(u['id'],now-60)).fetchone(): raise AccountError('Mỗi phút gửi tối đa một góp ý.')
            db.execute('INSERT INTO v3_feedback(user_id,text,created) VALUES(?,?,?)',(u['id'],msg.strip(),now))
            db.execute('DELETE FROM v3_feedback WHERE id NOT IN (SELECT id FROM v3_feedback ORDER BY id DESC LIMIT 1000)')
        return {'saved':True}
    if path == '/api/v3/admin/settings':
        u=handler.admin(); enabled=p.get('maintenance'); notice=p.get('notice','')
        if type(enabled) is not bool or not isinstance(notice,str) or len(notice)>400: raise AccountError('Cấu hình không hợp lệ.')
        with a.database() as db:
            db.executemany('INSERT INTO v3_settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',[('maintenance','1' if enabled else '0'),('notice',notice.strip())]); audit(db,u['id'],'maintenance '+str(enabled))
        return {'saved':True}
    if path == '/api/v3/admin/role':
        u=handler.admin(); email=p.get('email'); target=p.get('role')
        if not isinstance(email,str) or len(email)>254 or target not in ('citizen','research','traffic'): raise AccountError('Vai trò không hợp lệ.')
        with a.database() as db:
            r=db.execute('SELECT id FROM users WHERE email=?',(email.strip().casefold(),)).fetchone()
            if not r: raise AccountError('Không tìm thấy tài khoản.')
            if target=='citizen': db.execute('DELETE FROM v3_roles WHERE user_id=?',(r['id'],))
            else: db.execute('INSERT INTO v3_roles VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET role=excluded.role',(r['id'],target))
            audit(db,u['id'],'role '+target+' user '+str(r['id']))
        return {'saved':True}
    return None

def backup(accounts, dest):
    """Operator-only CLI; SQLite consistent snapshot. Never expose via HTTP."""
    if getattr(accounts,"backend","sqlite") != "sqlite": raise ValueError("PostgreSQL: dùng công cụ pg_dump, không dùng SQLite backup.")
    dest=Path(dest).resolve(); web=ROOT/'web'; src=Path(accounts.path).resolve()
    if dest == src or dest == web or web in dest.parents or dest.exists(): raise ValueError('Chọn file mới bên ngoài web.')
    if not src.is_file(): raise ValueError("Database không tồn tại.")
    fd=os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.close(fd)
    try:
        with closing(sqlite3.connect(src)) as a, closing(sqlite3.connect(dest)) as b: a.backup(b)
    except BaseException:
        dest.unlink(missing_ok=True); raise
    return dest
