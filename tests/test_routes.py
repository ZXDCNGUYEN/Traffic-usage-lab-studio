import os, unittest
from unittest.mock import patch
import route_service as r

A=[16.061,108.227]; B=[16.072,108.226]
P={'start':A,'end':B,'consent':True,'mode':'driving-car'}
G={'type':'LineString','coordinates':[[108.227,16.061],[108.226,16.072]]}

class RoutingTests(unittest.TestCase):
    @patch.dict(os.environ, {'ORS_API_KEY':'','TRAFFIC_ROUTE_DEMO':'1'})
    def test_ordering_and_real_geometry_contract(self):
        with patch.object(r,'fetch_json',return_value={'routes':[{'distance':1000,'duration':200,'geometry':G},{'distance':1500,'duration':120,'geometry':G} ]}) as fetch:
            fastest=r.route(dict(P,preference='fastest')); shortest=r.route(dict(P,preference='shortest'))
            self.assertEqual(fastest['routes'][0]['duration'],120)
            self.assertEqual(shortest['routes'][0]['distance'],1000)
            self.assertEqual(fastest['routes'][0]['line'],[A,B]);self.assertFalse(fastest['liveTraffic'])
            self.assertIn('108.227,16.061;108.226,16.072',fetch.call_args.args[0])
    @patch.dict(os.environ, {'ORS_API_KEY':'example-test-key'})
    def test_ors_preference_and_mode(self):
        with patch.object(r,'fetch_json',return_value={'features':[{'geometry':G,'properties':{'summary':{'distance':1000,'duration':600}}}]}) as f:
            res=r.route(dict(P,mode='foot-walking',preference='shortest'))
            self.assertEqual(res['scope'],'requested-preference')
            self.assertIn('/foot-walking/',f.call_args.args[0]);self.assertEqual(f.call_args.args[2]['preference'],'shortest')
    @patch.dict(os.environ, {'ORS_API_KEY':'','TRAFFIC_ROUTE_DEMO':'1'})
    def test_validation_no_external_call(self):
        with patch.object(r,'fetch_json') as f:
            for payload in [dict(P,consent=False),dict(P,start=[91,0]),dict(P,end=A),dict(P,mode='bad'),dict(P,start=[True,0]),dict(P,start=[float('nan'),0])]:
                with self.assertRaises(r.RouteError):r.route(payload)
            f.assert_not_called()
    @patch.dict(os.environ, {'ORS_API_KEY':'','TRAFFIC_ROUTE_DEMO':'0'})
    def test_online_disabled(self):
        with self.assertRaises(r.RouteError):r.route(P,online=True)
    @patch.dict(os.environ, {'ORS_API_KEY':'','TRAFFIC_ROUTE_DEMO':'1'})
    def test_empty_provider_result(self):
        with patch.object(r,'fetch_json',return_value={'routes':[]}):
            with self.assertRaises(r.RouteError):r.route(P)
    @patch.dict(os.environ, {'ORS_API_KEY':'example-test-key'})
    def test_address_results(self):
        with patch.object(r,'fetch_json',return_value={'features':[{'geometry':{'coordinates':[108.227,16.061]},'properties':{'label':'Test address'}}]}):
            self.assertEqual(r.search({'query':'Test','consent':True})['results'][0]['point'],A)

if __name__=='__main__':unittest.main()
