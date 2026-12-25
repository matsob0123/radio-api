import sys, tempfile, threading, unittest, urllib.request, urllib.error, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'radio_api'))
from server import Catalog, make_server

class DebugTest(unittest.TestCase):
    def test_authenticated_events(self):
        with tempfile.TemporaryDirectory() as d:
            srv=make_server('127.0.0.1',0,Catalog(Path(d)/'stations.json'),admin_token='test-token')
            t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
            base='http://127.0.0.1:'+str(srv.server_port)
            try:
                with urllib.request.urlopen(urllib.request.Request(base+'/health?secret=hidden',headers={'User-Agent':'TestRadio'})) as r: self.assertEqual(r.status,200)
                with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(base+'/api/debug')
                self.assertEqual(e.exception.code,401)
                with urllib.request.urlopen(urllib.request.Request(base+'/api/debug',headers={'Authorization':'Bearer test-token'})) as r: data=json.load(r)
                self.assertTrue(any(x['event']=='TCP' for x in data['events']))
                self.assertTrue(any(x.get('agent')=='TestRadio' and x.get('status')==200 for x in data['events']))
                self.assertNotIn('hidden',json.dumps(data));self.assertNotIn('test-token',json.dumps(data))
            finally: srv.shutdown();srv.server_close();t.join()
