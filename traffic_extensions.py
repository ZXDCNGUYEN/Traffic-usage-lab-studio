"""Aggregate-only traffic extensions. No video, plate or face records."""
import json, time, base64, io
from pathlib import Path
from accounts import AccountError
from lab_data import METRICS, date_bounds, place_key

ROOT = Path(__file__).resolve().parent
CATALOG = json.loads((ROOT/'web'/'locations.json').read_text(encoding='utf-8'))
SOURCES = json.loads((ROOT/'web'/'published-traffic.json').read_text(encoding='utf-8'))

def statistics(lab, user_id, location='', start='', end=''):
    earliest, latest = date_bounds(start, end)
    key = place_key(location) if location else None
    with lab.accounts.database() as db:
        rows = db.execute('''SELECT place_key, MIN(location) AS location, metric,
            CASE WHEN owner_id IS NULL THEN 'reference' ELSE 'observed' END AS series,
            COUNT(*) AS samples, AVG(value) AS mean, MIN(observed_at) AS first, MAX(observed_at) AS last
            FROM library WHERE (owner_id IS NULL OR owner_id=?) AND metric IS NOT NULL
            AND (? IS NULL OR place_key=?) AND observed_at>=? AND (? IS NULL OR observed_at<?)
            GROUP BY place_key, metric, series ORDER BY place_key, metric''',
            (user_id,key,key,earliest,latest,latest)).fetchall()
    names = {p['id']:p['name'] for p in CATALOG['locations']}
    grouped = {}
    for r in rows:
        k = (r['place_key'],r['metric']); label,unit,*_ = METRICS[r['metric']]
        item = grouped.setdefault(k,{'location':r['location'],'name':names.get(r['location'],r['location']), 'metric':r['metric'],'label':label,'unit':unit})
        item[r['series']] = {'mean':round(r['mean'],5),'samples':r['samples'],'first':r['first'],'last':r['last']}
    for item in grouped.values():
        if 'reference' in item and 'observed' in item:
            item['difference'] = round(item['observed']['mean']-item['reference']['mean'],5)
    published = [s for s in SOURCES if not key or s['location'].casefold()==key]
    benchmarks = []
    for source in published:
        # Historical hourly data can be expressed in the same rate unit, but is not a matched study.
        # Daily totals and image counts are never treated as comparable hourly samples.
        item = grouped.get((source['location'].casefold(),'flow_vehicles_per_min'))
        if source['unit'] == 'xe/giờ' and item and 'observed' in item:
            base = source['value']/60
            observed = item['observed']['mean']
            benchmarks.append({'location':source['location'],'title':source['title'],'url':source['url'],
              'scope':source['scope'],'period':source['period'],'reference':round(base,5),
              'observed':observed,'samples':item['observed']['samples'],'difference':round(observed-base,5),
              'unit':'xe/phút','note':'Chênh lệch số học với mốc lịch sử quy đổi, chưa xác minh cùng hướng/làn/khung giờ. Không phải sai số camera.'})
    return {'rows':list(grouped.values()),'published':published,'benchmarks':benchmarks,'note':'Chênh lệch mô tả theo cùng mã đoạn và đơn vị; kiểm tra phạm vi, phương pháp và thời gian.'}

def published_answer(lab,user_id,location,start='',end=''):
    data = statistics(lab,user_id,location,start,end)
    if not data['published'] and not data['rows']: return None
    lines = ['Số liệu lưu trong thư viện – '+location]
    for s in data['published']:
        lines.append(f"Nguồn công bố: {s['value']:g} {s['unit']} | {s['period']} | {s['scope']} | {s['url']}")
    for r in data['rows']:
        parts = [f"{r['label']} ({r['unit']})"]
        for key,label in [('reference','tham chiếu'),('observed','quan sát của bạn')]:
            if key in r: parts.append(f"{label}: {r[key]['mean']:g} ({r[key]['samples']} mẫu)")
        if 'difference' in r: parts.append(f"chênh lệch: {r['difference']:+g}")
        lines.append(' · '.join(parts))
    for b in data['benchmarks']:
        lines.append(f"Mốc lịch sử quy đổi: {b['reference']:g} xe/phút; camera/IoT: {b['observed']:g} xe/phút ({b['samples']} mẫu); chênh lệch số học: {b['difference']:+g} xe/phút. {b['note']}")
    lines.append('Không trừ số xe/khung với lưu lượng hoặc tổng lượt/ngày. Các mốc lịch sử không phản ánh hiện tại; chỉ kết luận đối chiếu khi đã xác minh cùng phạm vi và thời gian.')
    return '\n'.join(lines)

def qr_data(accounts,user_id,code):
    if not any(c['code']==code for c in accounts.cameras(user_id)):
        raise AccountError('Không tìm thấy camera của bạn.')
    import qrcode
    out=io.BytesIO(); qrcode.make(code).save(out,format='PNG')
    return {'image':'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode('ascii')}

def ensure_share(db):
    db.execute('CREATE TABLE IF NOT EXISTS traffic_share (camera_code TEXT PRIMARY KEY REFERENCES cameras(code) ON DELETE CASCADE, since INTEGER NOT NULL)')

def share(accounts,user_id,code,enabled):
    if not isinstance(code,str) or type(enabled) is not bool: raise AccountError('Yêu cầu chia sẻ không hợp lệ.')
    with accounts.database() as db:
        ensure_share(db)
        if not db.execute('SELECT 1 FROM cameras WHERE code=? AND owner_id=?',(code,user_id)).fetchone():
            raise AccountError('Chỉ chủ camera được đổi quyền chia sẻ.')
        if enabled: db.execute('INSERT OR IGNORE INTO traffic_share VALUES (?,?)',(code,int(time.time())))
        else: db.execute('DELETE FROM traffic_share WHERE camera_code=?',(code,))
    return {'enabled':enabled}

def share_status(accounts,user_id):
    with accounts.database() as db:
        ensure_share(db)
        return {'codes':[r[0] for r in db.execute('SELECT s.camera_code FROM traffic_share s JOIN cameras c ON c.code=s.camera_code WHERE c.owner_id=?',(user_id,))]}

def overview(accounts):
    with accounts.database() as db:
        ensure_share(db)
        rows=db.execute('''SELECT l.location,l.metric,COUNT(DISTINCT l.camera_code) AS cameras,COUNT(*) AS samples,AVG(l.value) AS mean,MAX(l.observed_at) AS latest
          FROM library l JOIN traffic_share s ON l.camera_code=s.camera_code
          WHERE l.observed_at>=MAX(s.since,?) AND l.metric IN ('vehicle_count','flow_vehicles_per_min')
          GROUP BY l.location,l.metric ORDER BY l.location,l.metric LIMIT 200''',(int(time.time())-86400,)).fetchall()
    return {'rows':[dict(r) for r in rows],'windowHours':24}
