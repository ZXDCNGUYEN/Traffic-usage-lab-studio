"""Private analytics and projects; no raw footage or location histories in public feed."""
import time, math, json, threading, collections, secrets
from urllib.parse import parse_qs
from accounts import AccountError, clean_name
from lab_data import METRICS, date_bounds, place_key
import traffic_extensions as ext

KINDS = {'car':'Ô tô','motorcycle':'Xe máy','bus':'Xe buýt','truck':'Xe tải','bicycle':'Xe đạp'}
for kind,label in KINDS.items():
    METRICS['frame_'+kind]=(label+' trong ảnh','xe/khung',0,500)

lock=threading.Lock(); requests=collections.deque(maxlen=2000); errors=collections.deque(maxlen=100); started=time.monotonic()
def record(method,status,seconds):
    with lock:
        requests.append((int(time.time()),int(status),round(seconds*1000,1)))
        if status>=500: errors.append({'time':int(time.time()),'status':int(status),'method':method})

def initialize(a):
    with a.database() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS research_projects (id TEXT PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, title TEXT NOT NULL, snapshot TEXT NOT NULL, created INTEGER NOT NULL, shared INTEGER NOT NULL DEFAULT 0)''')

def stats(a,uid,q):
    location=q.get('location',[''])[0]; start=q.get('start',[''])[0]; end=q.get('end',[''])[0]; metric=q.get('metric',['flow_vehicles_per_min'])[0]; source=q.get('source',['all'])[0]
    if metric not in METRICS or source not in ('all','reference','observed'): raise AccountError('Bộ lọc không hợp lệ.')
    lo,hi=date_bounds(start,end); key=place_key(location) if location else None
    where='(owner_id IS NULL OR owner_id=?) AND observed_at>=?'; args=[uid,lo]
    if hi is not None: where+=' AND observed_at<?'; args.append(hi)
    if key: where+=' AND place_key=?'; args.append(key)
    if source=='reference': where+=' AND owner_id IS NULL'
    if source=='observed': where+=' AND owner_id IS NOT NULL'
    with a.database() as db:
        rows=[dict(r) for r in db.execute('SELECT location,metric,value,observed_at,kind,CASE WHEN owner_id IS NULL THEN \'reference\' ELSE \'observed\' END AS series FROM library WHERE '+where+' AND metric=? ORDER BY observed_at DESC,id DESC LIMIT 1000',(*args,metric))]
        # Class composition uses a single metric per class. It represents sampled frames, not unique vehicles.
        composition=[dict(r) for r in db.execute('SELECT metric,SUM(value) AS total,COUNT(*) AS samples FROM library WHERE '+where+" AND owner_id IS NOT NULL AND metric IN ('frame_car','frame_motorcycle','frame_bus','frame_truck','frame_bicycle') GROUP BY metric",args)]
    rows.reverse()
    return {'rows':rows,'composition':composition,'metric':metric,'unit':METRICS[metric][1],'label':METRICS[metric][0],'limit':1000,'scope':'Chỉ dữ liệu tham chiếu và số đo của bạn. Tối đa 1000 mẫu gần nhất cho chuỗi; cơ cấu là tổng lượt xuất hiện trong các khung đã lưu, không phải số xe duy nhất.'}

def get(h,app,path,query):
    a=app.ACCOUNTS
    if path=='/api/plus/analytics': return stats(a,h.user_id,parse_qs(query))
    if path=='/api/plus/projects':
        u=h.user();initialize(a)
        with a.database() as db: rows=[dict(r) for r in db.execute('SELECT id,title,snapshot,created,shared FROM research_projects WHERE owner_id=? ORDER BY created DESC LIMIT 50',(u['id'],))]
        for r in rows:r['snapshot']=json.loads(r['snapshot'])
        return {'projects':rows}
    if path=='/api/plus/community':
        h.user();initialize(a)
        with a.database() as db:
            rows=[dict(r) for r in db.execute("SELECT p.alias,r.snapshot FROM research_projects r JOIN community_profiles p ON p.user_id=r.owner_id WHERE r.shared=1 AND NOT EXISTS(SELECT 1 FROM access_blocks b WHERE b.kind='user' AND b.target=CAST(r.owner_id AS TEXT)) LIMIT 100")]
        return {'reports':[{'alias':r['alias'],'snapshot':json.loads(r['snapshot'])} for r in rows]}
    if path=='/api/plus/health':
        h.admin()
        with lock: recent=list(requests); failures=list(errors)
        lat=sorted(r[2] for r in recent); count=len(lat)
        with a.database() as db: visits=db.execute('SELECT COALESCE(SUM(page_views),0),COUNT(*) FROM visitors').fetchone()
        return {'pageViews':visits[0],'browsers':visits[1],'requestsSample':count,'p95ms':lat[math.ceil(count*.95)-1] if count else None,'errors5xx':sum(r[1]>=500 for r in recent),'uptimeSeconds':int(time.monotonic()-started),'alerts':failures,'storage':getattr(a,'backend','sqlite'),'scope':'Số lượt mở trang tới server, không phải người duy nhất. Mẫu HTTP tối đa 2000 yêu cầu kể từ khi process khởi động.'}
    raise app.ApiError(404,'Không tìm thấy API.')

def post(h,app,path,p):
    a=app.ACCOUNTS; uid=h.user()['id'];initialize(a)
    if path!='/api/plus/projects': raise app.ApiError(404,'Không tìm thấy API.')
    op=p.get('action'); pid=p.get('id')
    if op in ('delete','share') and (not isinstance(pid,str) or len(pid)!=32):raise AccountError('Mã dự án không hợp lệ.')
    with a.database() as db:
        if op=='save':
            title=clean_name(p.get('title'),'tên dự án',100); snap=p.get('snapshot')
            # Store only a constrained, synthetic scenario, no location, camera, free text or user IDs.
            if not isinstance(snap,dict) or set(snap)!={'demand','cross','cycle','green','weather'}:raise AccountError('Chọn cấu hình mô phỏng hợp lệ.')
            for k,low,high in [('demand',0,2400),('cross',0,2400),('cycle',30,150),('green',10,90)]:
                if type(snap[k]) not in (int,float) or not low<=snap[k]<=high:raise AccountError('Tham số ngoài phạm vi.')
            if snap['weather'] not in ('dry','rain','heavy'):raise AccountError('Điều kiện thời tiết không hợp lệ.')
            if db.execute('SELECT COUNT(*) FROM research_projects WHERE owner_id=?',(uid,)).fetchone()[0]>=50:raise AccountError('Tối đa 50 dự án. Xóa dự án cũ trước.')
            pid=secrets.token_hex(16);db.execute('INSERT INTO research_projects VALUES(?,?,?,?,?,0)',(pid,uid,title,json.dumps(snap),int(time.time())))
        elif op=='delete': db.execute('DELETE FROM research_projects WHERE id=? AND owner_id=?',(pid,uid))
        elif op=='share':
            enabled=p.get('enabled');
            if type(enabled) is not bool:raise AccountError('Quyền chia sẻ không hợp lệ.')
            if enabled and not db.execute('SELECT 1 FROM community_profiles WHERE user_id=?',(uid,)).fetchone():raise AccountError('Bật chia sẻ cộng đồng ở cài đặt tài khoản trước.')
            db.execute('UPDATE research_projects SET shared=? WHERE id=? AND owner_id=?',(int(enabled),pid,uid))
        else:raise AccountError('Thao tác không hợp lệ.')
    return {'saved':True,'id':pid}
