import sys, tempfile, threading, os, re, json
from pathlib import Path
from http.client import HTTPConnection
from urllib.parse import urlsplit
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from accounts import Accounts
from lab_data import LabData
from web_capacity import BoundedHTTPServer
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
WEB=server.WEB
with tempfile.TemporaryDirectory() as tmp:
 a=Accounts(Path(tmp)/'db.sqlite3');a.initialize();lab=LabData(a);lab.initialize();server.v3.initialize(a);server.community.initialize(a);server.plus.initialize(a)
 with patch.multiple(server,ACCOUNTS=a,LAB=lab,OFFLINE=True),BoundedHTTPServer(('127.0.0.1',0),server.Handler) as h:
  th=threading.Thread(target=h.serve_forever,daemon=True);th.start()
  def request(path,method,body,headers):
   path=urlsplit(path);c=HTTPConnection('127.0.0.1',h.server_port,timeout=10);headers=dict(headers or {});headers['Origin']=f'http://127.0.0.1:{h.server_port}'
   try:c.request(method,path.path+('?' + path.query if path.query else ''),body=body,headers=headers);r=c.getresponse();return {'status':r.status,'text':r.read().decode('utf-8','replace')}
   finally:c.close()
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':900});page.expose_function('backendRequest',request);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   def load(name):
    page.goto('about:blank');soup=BeautifulSoup((WEB/name).read_text(),'html.parser');scripts=[]
    for tag in soup.find_all('script'):
     src=tag.get('src');
     if src and src.startswith('./'):
      scripts.append((WEB/src.split('?')[0][2:]).read_text());tag.decompose()
     elif src:tag.decompose()
     elif tag.string:scripts.append(str(tag.string));tag.decompose()
    for tag in soup.find_all('link',rel='stylesheet'):
     href=tag.get('href','');
     if href.startswith('./'):
      css=soup.new_tag('style');css.string=(WEB/href.split('?')[0][2:]).read_text();tag.replace_with(css)
     else:tag.decompose()
    for tag in soup.find_all('img',src=True):
     if tag['src'].startswith('./'):
      import base64,mimetypes
      path=WEB/tag['src'][2:];
      if path.exists():tag['src']='data:'+str(mimetypes.guess_type(str(path))[0])+';base64,'+base64.b64encode(path.read_bytes()).decode()
    init='''window.__ls={};Object.defineProperty(window,'localStorage',{value:{getItem:k=>window.__ls[k]??null,setItem:(k,v)=>window.__ls[k]=String(v),removeItem:k=>delete window.__ls[k]}});window.fetch=async(u,o={})=>{let p=new URL(u,'http://test/');let r=await window.backendRequest(p.pathname+p.search,o.method||'GET',o.body||null,o.headers||{});return new Response(r.text,{status:r.status,headers:{'Content-Type':'application/json'}})};'''
    tag=soup.new_tag('script');tag.string=init;soup.head.insert(0,tag)
    for js in scripts:
     tag=soup.new_tag('script');tag.string=js;soup.body.append(tag)
    page.set_content(str(soup),wait_until='domcontentloaded')
   load('analytics.html');page.wait_for_function("document.getElementById('insight-status').textContent.includes('Chỉ dữ liệu')",timeout=10000);page.locator('#insight-demo').click();page.locator('#insight-composition svg').wait_for();page.locator('#insight-pie').select_option('pie');page.locator('#insight-type').select_option('area');assert page.locator('#insight-series polygon').count()==1;page.locator('#pair-values').fill('10,12\n20,17');page.locator('#pair-confirm').check();page.locator('#pair-run').click();assert 'MAE' in page.locator('#pair-result').inner_text();page.locator('.insight-banner button').click();page.locator('dialog.insight-dialog').get_by_role('button',name='Tiếp theo',exact=True).click();assert '2/3' in page.locator('dialog.insight-dialog').inner_text();page.keyboard.press('Escape');page.evaluate("document.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true,cancelable:true}))");page.locator('dialog input[type=search]').fill('workspace');assert page.locator('dialog').get_by_role('link',name='Workspace cá nhân').is_visible();page.keyboard.press('Escape');None
   load('workspace.html');page.wait_for_function("document.getElementById('project-status').textContent.includes('Chưa có')",timeout=10000);page.locator('#project-optimize').click();assert '117' in page.locator('#project-opt-result').inner_text();page.locator('#project-save').click();page.get_by_role('heading',name='Kịch bản giao lộ').wait_for(timeout=5000);page.locator('#favorite-place').select_option(index=0);page.locator('#favorite-add').click();assert page.locator('#favorite-list a').count()==1;None;load('help.html');assert page.locator('#help-cards article').count()>=15;page.locator('#help-cards button').first.click();assert page.locator('dialog.insight-dialog').is_visible();None;page.keyboard.press('Escape');page.set_viewport_size({'width':390,'height':844});load('analytics.html');page.wait_for_function("document.getElementById('insight-status').textContent.includes('Chỉ dữ liệu')",timeout=10000);page.locator('#insight-demo').click();print('mobile width',page.evaluate('document.documentElement.scrollWidth'),page.evaluate('innerWidth'));print('errors',errors);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2');print('PASS inline chromium + real HTTP backend, synthetic charts, pairs, tutorial, search, guest projects, favorites, help, mobile');b.close()
  h.shutdown();th.join()
