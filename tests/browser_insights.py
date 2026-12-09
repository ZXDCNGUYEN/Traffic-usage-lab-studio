"""Optional browser smoke test. pip install playwright; playwright install chromium.
Uses a temporary DB. External requests are blocked, never calls real API keys.
"""
import sys, tempfile, threading, os
from http.client import HTTPConnection
from urllib.parse import urlsplit
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from accounts import Accounts
from lab_data import LabData
from web_capacity import BoundedHTTPServer
from playwright.sync_api import sync_playwright

def run():
    with tempfile.TemporaryDirectory() as tmp:
        a=Accounts(Path(tmp)/'db.sqlite3');a.initialize();lab=LabData(a);lab.initialize();server.v3.initialize(a);server.community.initialize(a);server.plus.initialize(a)
        with patch.multiple(server,ACCOUNTS=a,LAB=lab,OFFLINE=True), BoundedHTTPServer(('127.0.0.1',0),server.Handler) as h:
            th=threading.Thread(target=h.serve_forever,daemon=True);th.start();backend=f'http://127.0.0.1:{h.server_port}';base='https://traffic.test' if os.environ.get('TRAFFIC_BROWSER_BRIDGE') else backend
            try:
                with sync_playwright() as p:
                    binary=os.environ.get('CHROMIUM_EXECUTABLE') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None)
                    b=p.chromium.launch(executable_path=binary,headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);ctx=b.new_context(viewport={'width':1280,'height':900},service_workers='block');page=ctx.new_page();errs=[];page.on('pageerror',lambda e:errs.append(str(e)));
                    def forward(r):
                        if not r.request.url.startswith(base+'/'):return r.abort()
                        if base==backend:return r.continue_()
                        req=r.request;path=urlsplit(req.url);headers=dict(req.headers);headers.pop('host',None);headers.pop('content-length',None);headers['Host']=f'127.0.0.1:{h.server_port}'
                        if 'origin' in headers:headers['origin']=backend
                        c=HTTPConnection('127.0.0.1',h.server_port,timeout=12)
                        try:
                            c.request(req.method,path.path+('?' + path.query if path.query else ''),body=req.post_data_buffer,headers=headers);resp=c.getresponse();data=resp.read();hs={k:v for k,v in resp.getheaders() if k.lower() not in ('content-length','connection','transfer-encoding')};r.fulfill(status=resp.status,headers=hs,body=data)
                        finally:c.close()
                    ctx.route('**/*',forward);page.goto(base+'/analytics.html',wait_until='domcontentloaded',timeout=20000);page.locator('#insight-status').get_by_text('Chỉ dữ liệu',exact=False).wait_for(timeout=8000)
                    page.locator('#insight-demo').click();page.locator('#insight-composition svg').wait_for();assert 'GIẢ LẬP' in page.locator('#insight-status').inner_text();page.locator('#insight-pie').select_option('pie');page.locator('#insight-type').select_option('area');assert page.locator('#insight-series polygon').count()==1;page.locator('#insight-explain').click();assert 'mẫu' in page.locator('#insight-explanation').inner_text();page.locator('#pair-values').fill('10,12\n20,17');page.locator('#pair-confirm').check();page.locator('#pair-run').click();assert 'MAE' in page.locator('#pair-result').inner_text();page.locator('.insight-banner button').click();assert page.locator('dialog.insight-dialog').is_visible();page.locator('dialog.insight-dialog').get_by_role('button',name='Tiếp theo',exact=True).click();assert '2/3' in page.locator('dialog.insight-dialog').inner_text();page.keyboard.press('Escape');page.keyboard.press('Control+k');page.locator('dialog input[type=search]').fill('workspace');assert page.locator('dialog').get_by_role('link',name='Workspace cá nhân').is_visible();page.keyboard.press('Escape');
                    out=os.environ.get('TRAFFIC_SCREENSHOT');
                    if out:page.screenshot(path=out,full_page=True)
                    page.goto(base+'/workspace.html',wait_until='domcontentloaded');page.locator('#project-optimize').click();assert '117' in page.locator('#project-opt-result').inner_text();page.locator('#project-save').click();page.get_by_role('heading',name='Kịch bản giao lộ').wait_for(timeout=8000);page.locator('#favorite-place').select_option(index=0);page.locator('#favorite-add').click();assert page.locator('#favorite-list a').count()==1;page.reload(wait_until='domcontentloaded');page.get_by_role('heading',name='Kịch bản giao lộ').wait_for(timeout=8000);page.goto(base+'/help.html',wait_until='domcontentloaded');assert page.locator('#help-cards article').count()>=15;page.set_viewport_size({'width':390,'height':844});page.goto(base+'/analytics.html',wait_until='domcontentloaded');page.locator('#insight-demo').click();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2');assert not errs,errs;b.close();print('Chromium guest analytics (HTTP bridge if configured), charts, tutorial, keyboard search, workspace persistence, favorites, help, mobile width: PASS')
            finally:h.shutdown();th.join()
if __name__=='__main__':run()
