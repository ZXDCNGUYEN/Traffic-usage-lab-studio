import json, tempfile, threading, unittest, time
from pathlib import Path
from http.client import HTTPConnection
from unittest.mock import patch
from accounts import Accounts
from lab_data import LabData
from web_capacity import BoundedHTTPServer
import server, storage_tools, postgres_store

class InsightsTests(unittest.TestCase):
    def test_http_permissions_storage_and_analytics(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Accounts(Path(tmp)/'db.sqlite3');a.initialize();lab=LabData(a);lab.initialize();server.v3.initialize(a);server.community.initialize(a);server.plus.initialize(a)
            alice=a.register('Example Alice','a@example.invalid','example-a-pass-1234');bob=a.register('Example Bob','b@example.invalid','example-b-pass-1234');lab.grant_admin(alice['email']);at=a.create_session(alice['id']);bt=a.create_session(bob['id']);cam=a.add_camera(alice,'Test camera')
            lab.add_reference({'kind':'background','location':'dn-rong','title':'Reference test','metric':'flow_vehicles_per_min','value':10});lab.add_observations(alice['id'],cam['code'],'camera','dn-rong',[{'metric':'flow_vehicles_per_min','value':22},{'metric':'frame_car','value':3},{'metric':'frame_motorcycle','value':8}])
            with patch.multiple(server,ACCOUNTS=a,LAB=lab,OFFLINE=True),BoundedHTTPServer(('127.0.0.1',0),server.Handler) as h:
                t=threading.Thread(target=h.serve_forever,daemon=True);t.start()
                def req(path,p=None,token=None,origin=True):
                    c=HTTPConnection('127.0.0.1',h.server_port,timeout=10);headers={'Content-Type':'application/json'}
                    if origin:headers['Origin']=f'http://127.0.0.1:{h.server_port}'
                    if token:headers['Cookie']='traffic_lab_session='+token
                    try:c.request('POST' if p is not None else 'GET',path,json.dumps(p) if p is not None else None,headers);r=c.getresponse();return r.status,json.loads(r.read())
                    finally:c.close()
                try:
                    url='/api/plus/analytics?location=dn-rong';self.assertEqual([r['value'] for r in req(url)[1]['rows']],[10]);self.assertEqual([r['value'] for r in req(url,token=at)[1]['rows']],[10,22]);self.assertEqual(len(req(url,token=at)[1]['composition']),2);self.assertEqual(req(url,token=bt)[1]['composition'],[]);self.assertEqual(req('/api/plus/analytics?metric=wrong')[0],400)
                    p={'action':'save','title':'Private title','snapshot':{'demand':950,'cross':700,'cycle':80,'green':50,'weather':'dry'}};self.assertEqual(req('/api/plus/projects',p)[0],401);self.assertEqual(req('/api/plus/projects',p,at,False)[0],403);res=req('/api/plus/projects',p,at);self.assertEqual(res[0],200);pid=res[1]['id'];self.assertEqual(req('/api/plus/projects',token=bt)[1]['projects'],[])
                    self.assertEqual(req('/api/plus/projects',{'action':'delete','id':pid},bt)[0],200);self.assertEqual(len(req('/api/plus/projects',token=at)[1]['projects']),1);self.assertEqual(req('/api/plus/projects',{'action':'share','id':pid,'enabled':True},at)[0],400);req('/api/community/profile',{'enabled':True},at);self.assertEqual(req('/api/plus/projects',{'action':'share','id':pid,'enabled':True},at)[0],200);feed=req('/api/plus/community',token=bt)[1]['reports'];self.assertEqual(len(feed),1);self.assertNotIn('Private title',json.dumps(feed));req('/api/community/profile',{'enabled':False},at);req('/api/community/profile',{'enabled':True},at);self.assertEqual(req('/api/plus/community',token=bt)[1]['reports'],[])
                    self.assertEqual(req('/api/plus/health',token=bt)[0],403);self.assertEqual(req('/api/plus/health',token=at)[0],200);self.assertGreater(req('/api/plus/health',token=at)[1]['requestsSample'],0)
                finally:h.shutdown();t.join()
            snap=Path(tmp)/'snapshot.sqlite3';prev=Path(tmp)/'previous.sqlite3';server.v3.backup(a,snap);a.register('Third user','c@example.invalid','example-c-pass-1234');storage_tools.restore(snap,a.path,prev);self.assertIsNone(a.current_user(at));self.assertTrue(prev.exists());self.assertEqual(a.authenticate('a@example.invalid','example-a-pass-1234')['id'],alice['id'])
    def test_postgres_translation(self):
        q,ret=postgres_store.translate('INSERT INTO users(full_name,email,password_hash,salt) VALUES(?,?,?,?)');self.assertTrue(ret);self.assertIn('RETURNING id',q);self.assertEqual(q.count('%s'),4)
        q,_=postgres_store.translate('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, salt BLOB NOT NULL)');self.assertIn('IDENTITY',q);self.assertIn('BYTEA',q)
        q,_=postgres_store.translate('INSERT OR IGNORE INTO admins(user_id) VALUES(?)');self.assertIn('ON CONFLICT DO NOTHING',q)
        q,_=postgres_store.translate('SELECT full_name AS fullName FROM users WHERE (? IS NULL OR email=?)');self.assertIn('AS "fullName"',q);self.assertIn('CAST(%s AS TEXT) IS NULL',q)
