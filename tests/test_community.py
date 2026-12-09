import json, tempfile, threading, unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from accounts import Accounts
from lab_data import LabData
from web_capacity import BoundedHTTPServer
import server

class CommunityTests(unittest.TestCase):
    def test_guest_and_community_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Accounts(Path(tmp)/'db.sqlite3');a.initialize();lab=LabData(a);lab.initialize();server.v3.initialize(a)
            alice=a.register('Example Alice','alice@example.invalid','alice-password-1234'); bob=a.register('Example Bob','bob@example.invalid','bob-password-1234')
            camera=a.add_camera(alice,'Test camera');lab.add_observations(alice['id'],camera['code'],'camera','dn-rong',[{'metric':'flow_vehicles_per_min','value':42}]);lab.add_reference({'kind':'background','location':'dn-rong','title':'Public example','metric':'flow_vehicles_per_min','value':12})
            at=a.create_session(alice['id']); bt=a.create_session(bob['id'])
            with patch.multiple(server,ACCOUNTS=a,LAB=lab,OFFLINE=False),patch.object(server.ai,'ask_glm') as external:
                with BoundedHTTPServer(('127.0.0.1',0),server.Handler) as h:
                    t=threading.Thread(target=h.serve_forever,daemon=True);t.start()
                    def req(path,p=None,token=None,origin=True):
                        c=HTTPConnection('127.0.0.1',h.server_port,timeout=10);headers={'Content-Type':'application/json'}
                        if origin:headers['Origin']=f'http://127.0.0.1:{h.server_port}'
                        if token:headers['Cookie']='traffic_lab_session='+token
                        try:
                            c.request('POST' if p is not None else 'GET',path,json.dumps(p) if p is not None else None,headers);r=c.getresponse();return r.status,json.loads(r.read())
                        finally:c.close()
                    try:
                        self.assertIsNone(req('/api/account')[1]['user'])
                        self.assertEqual([r['value'] for r in req('/api/library?location=dn-rong')[1]['entries']],[12])
                        self.assertEqual([r['value'] for r in req('/api/library?location=dn-rong',token=at)[1]['entries']],[12,42])
                        self.assertEqual([r['value'] for r in req('/api/library?location=dn-rong',token=bt)[1]['entries']],[12])
                        self.assertNotIn('observed',req('/api/traffic/statistics?location=dn-rong')[1]['rows'][0]);self.assertIn('observed',req('/api/traffic/statistics?location=dn-rong',token=at)[1]['rows'][0])
                        self.assertEqual(req('/api/assistant',{'question':'Hello'})[1]['model'],'Demo cục bộ');external.assert_not_called()
                        self.assertEqual(req('/api/cameras')[0],401);self.assertEqual(req('/api/camera/observations',{'camera':'LOCAL-DEMO','location':'dn-rong','readings':[]})[0],401)
                        self.assertEqual(req('/api/community/feed')[0],401);self.assertEqual(req('/api/community/profile',{'enabled':True})[0],401)
                        self.assertFalse(req('/api/community/profile',token=at)[1]['enabled']);self.assertEqual(req('/api/community/milestone',{'milestone':'map','enabled':True},at)[0],403)
                        self.assertEqual(req('/api/community/profile',{'enabled':True},at,False)[0],403)
                        alias=req('/api/community/profile',{'enabled':True},at)[1]['alias'];self.assertTrue(alias.startswith('Explorer-'))
                        self.assertEqual(req('/api/community/milestone',{'milestone':'map','enabled':True,'user_id':bob['id']},at)[0],200)
                        self.assertEqual(req('/api/community/milestone',{'milestone':'secret email','enabled':True},at)[0],400)
                        self.assertEqual(req('/api/community/feed',token=bt)[1]['items'],[{'alias':alias,'milestone':'map'}]);self.assertFalse(req('/api/community/profile',token=bt)[1]['enabled'])
                        self.assertEqual(req('/api/community/name',{'fullName':'New private name','user_id':bob['id']},at)[0],200);self.assertEqual(req('/api/account',token=at)[1]['user']['fullName'],'New private name');self.assertEqual(req('/api/account',token=bt)[1]['user']['fullName'],'Example Bob')
                        self.assertEqual(req('/api/community/profile',{'enabled':False},at)[0],200);self.assertEqual(req('/api/community/feed',token=bt)[1]['items'],[])
                        self.assertEqual(req('/api/community/password',{'currentPassword':'incorrect-password','newPassword':'new-test-password-1234'},at)[0],401)
                        self.assertEqual(req('/api/community/password',{'currentPassword':'alice-password-1234','newPassword':'new-test-password-1234'},at)[0],200);self.assertIsNone(req('/api/account',token=at)[1]['user']);self.assertEqual(a.authenticate(alice['email'],'new-test-password-1234')['id'],alice['id'])
                    finally:h.shutdown();t.join()
