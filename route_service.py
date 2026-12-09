"""Bounded, opt-in road routing. No trip history or AI-generated routes."""
import json
import math
import os
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

class RouteError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status

_lock = threading.Lock()
_slots = threading.BoundedSemaphore(2)
_last = 0.0


def config(online=False):
    if os.environ.get('ORS_API_KEY', '').strip():
        return {'provider': 'openrouteservice', 'addressSearch': True, 'enabled': True}
    enabled = os.environ.get('TRAFFIC_ROUTE_DEMO', '0' if online else '1') == '1'
    return {'provider': 'OSRM demo', 'addressSearch': False, 'enabled': enabled}


def point(value):
    if not isinstance(value, list) or len(value) != 2:
        raise RouteError(400, 'Chọn tọa độ hợp lệ trên bản đồ.')
    if any(isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) for n in value):
        raise RouteError(400, 'Tọa độ không hợp lệ.')
    lat, lon = value
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise RouteError(400, 'Tọa độ nằm ngoài phạm vi.')
    return [round(lon, 6), round(lat, 6)]


def fetch_json(url, key='', body=None):
    global _last
    if not _slots.acquire(blocking=False):
        raise RouteError(429, 'Dịch vụ tuyến đường đang bận. Thử lại sau.')
    try:
        with _lock:
            now = time.monotonic()
            if now - _last < 1.1:
                raise RouteError(429, 'Vui lòng gửi từng yêu cầu, cách nhau ít nhất 2 giây.')
            _last = now
        headers = {'User-Agent': 'TrafficUsageLab/3.2 (educational route planner)', 'Accept': 'application/json, application/geo+json'}
        if key:
            headers['Authorization'] = key
        if body is not None:
            headers['Content-Type'] = 'application/json'
        request = Request(url, data=json.dumps(body).encode() if body is not None else None, headers=headers)
        with urlopen(request, timeout=15) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise RouteError(502, 'Tuyến đường quá dài để hiển thị. Chọn hai điểm gần hơn.')
        return json.loads(raw)
    except HTTPError as e:
        if e.code == 429:
            raise RouteError(429, 'Nhà cung cấp đã giới hạn lượt gọi. Thử lại sau.') from None
        if e.code in (401, 403):
            raise RouteError(503, 'Nhà cung cấp từ chối cấu hình API. Liên hệ quản trị viên.') from None
        if e.code in (400, 404):
            raise RouteError(422, 'Không tìm thấy tuyến phù hợp. Kiểm tra điểm đi và điểm đến.') from None
        raise RouteError(502, 'Dịch vụ định tuyến chưa phản hồi thành công.') from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise RouteError(502, 'Không kết nối được dịch vụ định tuyến. Không có tuyến giả thay thế.') from None
    finally:
        _slots.release()


def normalize(distance, duration, geometry, steps):
    if not isinstance(geometry, dict) or geometry.get('type') != 'LineString':
        raise ValueError('geometry')
    coords = geometry.get('coordinates')
    if not isinstance(coords, list) or not 2 <= len(coords) <= 60000:
        raise ValueError('coordinates')
    if not all(isinstance(x,(int,float)) and math.isfinite(x) and x >= 0 for x in (distance,duration)):
        raise ValueError('metrics')
    line = []
    for c in coords:
        if not isinstance(c,list) or len(c)<2:
            raise ValueError('coordinate')
        line.append(point([c[1],c[0]])[::-1])
    return {'distance': distance, 'duration': duration, 'line': line, 'steps': steps[:150]}


def route(payload, online=False):
    cfg = config(online)
    if not cfg['enabled']:
        raise RouteError(503, 'Chưa cấu hình định tuyến trên máy chủ. Liên hệ quản trị viên.')
    if payload.get('consent') is not True:
        raise RouteError(400, 'Xác nhận gửi hai điểm cho nhà cung cấp định tuyến.')
    a,b = point(payload.get('start')),point(payload.get('end'))
    if a == b:
        raise RouteError(400, 'Điểm đi và điểm đến phải khác nhau.')
    mode = payload.get('mode', 'driving-car')
    if mode not in ('driving-car','foot-walking','cycling-regular'):
        raise RouteError(400, 'Phương thức di chuyển không hợp lệ.')
    preference = payload.get('preference','fastest')
    if preference not in ('fastest','shortest'):
        raise RouteError(400, 'Tiêu chí không hợp lệ.')
    key = os.environ.get('ORS_API_KEY','').strip()
    try:
        if key:
            data = fetch_json('https://api.openrouteservice.org/v2/directions/'+mode+'/geojson',key,
                {'coordinates':[a,b],'preference':preference,'instructions':True,'language':'en'})
            result=[]
            for f in data.get('features',[])[:3]:
                p=f['properties']; s=p['summary']
                steps=[{'name':str(x.get('instruction',''))[:300],'distance':x.get('distance',0)} for seg in p.get('segments',[]) for x in seg.get('steps',[])]
                result.append(normalize(s['distance'],s['duration'],f['geometry'],steps))
            scope = 'requested-preference'
        else:
            if mode != 'driving-car':
                raise RouteError(400,'Bản demo OSRM chỉ hỗ trợ ô tô. Đi bộ/xe đạp cần cấu hình ORS.')
            coords=';'.join(','.join(str(x) for x in c) for c in (a,b))
            data=fetch_json('https://router.project-osrm.org/route/v1/driving/'+coords+'?alternatives=true&steps=true&overview=full&geometries=geojson')
            result=[]
            for r in data.get('routes',[])[:3]:
                steps=[{'name':str(x.get('name',''))[:160], 'maneuver':str(x.get('maneuver',{}).get('type',''))[:40], 'modifier':str(x.get('maneuver',{}).get('modifier',''))[:40], 'distance':x.get('distance',0)} for leg in r.get('legs',[]) for x in leg.get('steps',[])]
                result.append(normalize(r['distance'],r['duration'],r['geometry'],steps))
            scope='returned-candidates'
    except (KeyError,TypeError,ValueError,AttributeError,IndexError):
        raise RouteError(502,'Dịch vụ trả dữ liệu tuyến không hợp lệ.') from None
    if not result:
        raise RouteError(422,'Không tìm thấy tuyến đường nối hai điểm.')
    result.sort(key=lambda r:(r['duration'],r['distance']) if preference=='fastest' else (r['distance'],r['duration']))
    return {'provider':cfg['provider'],'scope':scope,'routes':result,'liveTraffic':False}


def search(payload, online=False):
    key=os.environ.get('ORS_API_KEY','').strip()
    if not key:
        raise RouteError(503,'Tìm địa chỉ tự do cần ORS_API_KEY. Có thể chọn điểm trên bản đồ hoặc nhập tọa độ.')
    if payload.get('consent') is not True:
        raise RouteError(400,'Xác nhận gửi địa chỉ cho dịch vụ tìm kiếm.')
    q=payload.get('query','')
    if not isinstance(q,str) or not 2<=len(q.strip())<=160:
        raise RouteError(400,'Nhập tên địa điểm từ 2 đến 160 ký tự.')
    data=fetch_json('https://api.openrouteservice.org/geocode/search?'+urlencode({'text':q.strip(),'size':5,'boundary.country':'VN'}),key)
    results=[]
    for f in (data.get('features',[]) if isinstance(data,dict) and isinstance(data.get('features'),list) else [])[:5]:
        try:
            c=f['geometry']['coordinates']; p=point([c[1],c[0]])[::-1]
            results.append({'label':str(f['properties']['label'])[:250], 'point':p})
        except (KeyError,TypeError,ValueError,IndexError,RouteError):
            continue
    return {'results':results}
