import json, tempfile, threading, unittest, sqlite3
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from accounts import Accounts
from lab_data import LabData
from web_capacity import BoundedHTTPServer
import ultimate as v3
import server

class UltimateTests(unittest.TestCase):
    def test_apis_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Accounts(Path(tmp)/'db.sqlite3');a.initialize();lab=LabData(a);lab.initialize();v3.initialize(a)
            admin=a.register('Test Admin','admin@example.invalid','test-admin-passphrase');user=a.register('Test User','user@example.invalid','test-user-passphrase');lab.grant_admin(admin['email'])
            at=a.create_session(admin['id']);ut=a.create_session(user['id'])
            with patch.multiple(server,ACCOUNTS=a,LAB=lab,OFFLINE=True):
                with BoundedHTTPServer(('127.0.0.1',0),server.Handler) as h:
                    t=threading.Thread(target=h.serve_forever,daemon=True);t.start()
                    def req(path,body=None,token=None,origin=True):
                        c=HTTPConnection('127.0.0.1',h.server_port,timeout=5);headers={'Content-Type':'application/json'}
                        if origin:headers['Origin']=f'http://127.0.0.1:{h.server_port}'
                        if token:headers['Cookie']='traffic_lab_session='+token
                        try:
                            c.request('POST' if body is not None else 'GET',path,json.dumps(body) if body is not None else None,headers);r=c.getresponse();return r.status,json.loads(r.read())
                        finally:c.close()
                    try:
                        self.assertEqual(req('/api/v3/open')[0],200);self.assertEqual(req('/api/v3/status')[1]['role'],'guest')
                        self.assertEqual(req('/api/v3/replay?place=dn-rong')[0],401);self.assertEqual(req('/api/v3/heatmap')[0],401)
                        self.assertEqual(req('/api/v3/admin',token=ut)[0],403);self.assertEqual(req('/api/v3/traffic',token=ut)[0],403)
                        self.assertEqual(req('/api/v3/admin/role',{'email':user['email'],'role':'traffic'},ut)[0],403)
                        self.assertEqual(req('/api/v3/admin/role',{'email':user['email'],'role':'traffic'},at,False)[0],403)
                        self.assertEqual(req('/api/v3/admin/role',{'email':user['email'],'role':'traffic'},at)[0],200)
                        self.assertEqual(req('/api/v3/status',token=ut)[1]['role'],'traffic');self.assertEqual(req('/api/v3/traffic',token=ut)[1]['rows'],[])
                        self.assertEqual(req('/api/v3/feedback',{'text':'Test feedback'},ut)[0],200);self.assertEqual(req('/api/v3/feedback',{'text':'Test feedback'},ut)[0],400)
                        self.assertEqual(req('/api/v3/admin',token=at)[1]['feedback'][0]['text'],'Test feedback')
                        self.assertEqual(req('/api/v3/admin/settings',{'maintenance':True,'notice':'Test maintenance'},at)[0],200)
                        self.assertTrue(req('/api/v3/status')[1]['maintenance']);self.assertEqual(req('/api/v3/feedback',{'text':'Test feedback'},ut)[0],503)
                        self.assertEqual(req('/api/v3/admin/settings',{'maintenance':False},at)[0],200)
                        self.assertFalse(req('/api/v3/status')[1]['maintenance'])
                    finally:h.shutdown();t.join()
            dest=v3.backup(a,Path(tmp)/'backup.sqlite3')
            with sqlite3.connect(dest) as db:
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok');self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0],2)
            with self.assertRaises(ValueError):v3.backup(a,dest)
