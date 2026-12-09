import io
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from unittest.mock import patch
from urllib.error import HTTPError

import ai_runtime as ai
import server
from accounts import Accounts
from lab_data import LabData
from server_online import OnlineHandler
from web_capacity import BoundedHTTPServer


class Reply(io.BytesIO):
    pass


class TestAI(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'GLM_API_KEY': 'fake-test-key', 'GLM_MODEL': 'glm-4.7-flash', 'GEMINI_API_KEY': 'fake-test-gemini', 'TRAFFIC_GEMINI_FALLBACK': '0'})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.budget = patch.object(ai, 'BUDGET', ai.RequestBudget())
        self.budget.start()
        self.addCleanup(self.budget.stop)

    def test_payload(self):
        def fake(request, timeout):
            self.assertEqual(request.full_url, 'https://api.z.ai/api/paas/v4/chat/completions')
            self.assertEqual(request.get_header('Authorization'), 'Bearer fake-test-key')
            body = json.loads(request.data)
            self.assertEqual(body['model'], 'glm-4.7-flash')
            self.assertEqual(body['messages'][1]['role'], 'assistant')
            return Reply(b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}')
        with patch.object(ai, 'urlopen', fake):
            self.assertEqual(ai.ask_glm('system','question',{},[{'role':'model','parts':[{'text':'old'}]}]), 'OK')
        self.assertEqual(ai.providers(), ['GLM'])
        with patch.dict(os.environ, {'TRAFFIC_GEMINI_FALLBACK':'1'}):
            self.assertEqual(ai.providers(), ['GLM','Gemini'])

    def test_cooldown_fallback(self):
        def fail():
            raise ai.ProviderUnavailable('quota', 120)
        local = lambda: {'answer':'local'}
        self.assertEqual(ai.route(1,[('GLM',fail),('Gemini',lambda:{'answer':'gemini'})],local)['answer'],'gemini')
        self.assertEqual(ai.route(2,[('GLM',lambda:self.fail('cooldown bypass'))],local)['answer'],'local')

    def test_http429(self):
        with patch.object(ai,'urlopen',side_effect=HTTPError('https://api.z.ai',429,'limit',{'Retry-After':'180'},None)):
            with self.assertRaises(ai.ProviderUnavailable) as e:
                ai.ask_glm('system','question',{},[])
            self.assertEqual(e.exception.cooldown,180)

    def test_no_refusal_fallback(self):
        def refuse():
            raise ai.ProviderDeclined('refused')
        self.assertEqual(ai.route(1,[('GLM',refuse),('Gemini',lambda:self.fail('unexpected fallback'))],lambda:{})['answer'],'refused')

    def test_budget(self):
        t=[100.0]
        b=ai.RequestBudget(2,3,1,lambda:t[0])
        self.assertTrue(b.take(1,'GLM')[0]); self.assertTrue(b.take(1,'GLM')[0])
        self.assertFalse(b.take(1,'GLM')[0]); self.assertTrue(b.take(2,'GLM')[0])
        self.assertFalse(b.take(3,'GLM')[0]); t[0]+=60
        self.assertTrue(b.take(1,'GLM')[0])

    def test_online_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            accounts=Accounts(Path(tmp)/'test.sqlite3'); accounts.initialize()
            lab=LabData(accounts); lab.initialize(); server.v3.initialize(accounts)
            user=accounts.register('Test User','test@example.invalid','test-password-12345')
            token=accounts.create_session(user['id'])
            with patch.multiple(server,ACCOUNTS=accounts,LAB=lab,OFFLINE=False), patch.object(ai,'ask_glm',return_value='Test GLM response'):
                with BoundedHTTPServer(('127.0.0.1',0),OnlineHandler) as httpd:
                    httpd.public_host='example.invalid'; t=threading.Thread(target=httpd.serve_forever,daemon=True);t.start()
                    def req(path,body=None,auth=False):
                        h={'Host':'example.invalid','Origin':'https://example.invalid','Content-Type':'application/json'}
                        if auth: h['Cookie']='traffic_lab_session='+token
                        c=HTTPConnection('127.0.0.1',httpd.server_port,timeout=5)
                        try:
                            c.request('POST' if body is not None else 'GET',path, None if body is None else json.dumps(body),h)
                            r=c.getresponse();return r.status,json.loads(r.read())
                        finally:c.close()
                    try:
                        self.assertEqual(req('/healthz')[0],200)
                        self.assertEqual(req('/api/status')[1]['providers'],['GLM'])
                        status, guest=req('/api/assistant',{'question':'Hello'})
                        self.assertEqual(status,200);self.assertEqual(guest['model'],'Demo cục bộ')
                        status,answer=req('/api/assistant',{'question':'Hello'},True)
                        self.assertEqual(status,200);self.assertEqual(answer['answer'],'Test GLM response')
                        with ThreadPoolExecutor(max_workers=8) as pool:
                            results=list(pool.map(lambda _:req('/api/status')[0],range(32)))
                        self.assertTrue(all(r==200 for r in results))
                        # Simulate a fully occupied request pool; overload should return 503.
                        acquired=0
                        while httpd.slots.acquire(blocking=False): acquired+=1
                        try:self.assertEqual(req('/healthz')[0],503)
                        finally:
                            for _ in range(acquired):httpd.slots.release()
                    finally:httpd.shutdown();t.join()

if __name__ == '__main__': unittest.main()
