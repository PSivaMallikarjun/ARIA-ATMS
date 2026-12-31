import sys,pathlib,tempfile,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'backend'))
import engine,network
class TestNetwork(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();engine.DB=pathlib.Path(self.tmp.name)/'network.sqlite';engine.init()
        engine.register_camera(dict(id='C1',region='test',corridor='road',label='Camera',lat=1,lon=2,limit=100,authorized=True))
        self.e=engine.create_incident(dict(cameraId='C1',type='Candidate',severity='high',vehicleBrand='Tata'))
        self.base=dict(name='Provider',kind='garage',region='test',lat=1.01,lon=2.01,brands=['Tata'],authorized=True,availability='available')
        self.p=engine.register_provider(self.base)
        self.pr=self.p['provider']
    def tearDown(self):self.tmp.cleanup()
    def job(self):
        engine.action(self.e['id'],'confirm');return engine.create_job(dict(incidentId=self.e['id'],providerId=self.pr['id']))
    def test_token_scope_and_status(self):
        self.assertEqual(engine.provider_auth(self.p['providerToken'])['id'],self.pr['id'])
        self.assertIsNone(engine.provider_auth('wrong'));self.assertNotIn('providerToken',str(engine.snapshot()))
        j=self.job();other=engine.register_provider(dict(self.base,name='Other'))['provider']
        self.assertEqual(engine.provider_jobs(other),[])
        with self.assertRaises(KeyError):engine.job_update(j['id'],dict(status='acknowledged'),other)
        with self.assertRaises(ValueError):engine.job_update(j['id'],dict(status='acknowledged'))
        with self.assertRaises(ValueError):engine.job_update(j['id'],dict(status='arrived'),self.pr)
        engine.job_update(j['id'],dict(status='acknowledged'),self.pr)
        j=engine.job_update(j['id'],dict(status='en_route',position=dict(lat=1.0,lon=2.0)),self.pr)
        self.assertEqual(j['position']['lat'],1.0)
    def test_approval_duplicate_and_training_gate(self):
        with self.assertRaises(ValueError):engine.create_job(dict(incidentId=self.e['id'],providerId=self.pr['id']))
        self.job()
        with self.assertRaises(ValueError):engine.create_job(dict(incidentId=self.e['id'],providerId=self.pr['id']))
        training=engine.register_provider(dict(self.base,simulation=True))['provider']
        with self.assertRaises(ValueError):engine.create_job(dict(incidentId=self.e['id'],providerId=training['id']))
        demo=engine.create_incident(dict(cameraId='C1',type='Training',source='simulation'));engine.action(demo['id'],'confirm')
        with self.assertRaises(ValueError):engine.create_job(dict(incidentId=demo['id'],providerId=self.pr['id']))
        self.assertEqual(engine.create_job(dict(incidentId=demo['id'],providerId=training['id']))['source'],'training queue')
    def test_distance_and_availability(self):
        self.assertEqual(len(network.match_providers([self.pr],self.e,50)),1)
        self.assertTrue(network.match_providers([self.pr],self.e)[0]['brandMatch'])
        self.assertFalse(network.available(self.pr,self.pr['updatedAt']+900001))
        self.assertEqual(engine.heartbeat(self.pr,dict(availability='busy'))['availability'],'busy')
        self.assertTrue(engine.camera_heartbeat(dict(cameraId='C1'))['online'])
if __name__=='__main__':unittest.main()
