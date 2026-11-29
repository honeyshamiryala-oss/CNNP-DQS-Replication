import unittest, tempfile
from pathlib import Path
import numpy as np
from common.schema import FEATURES
from dnc.dataset import generate_synthetic_dataset, load_dataset
from dnc.classifier import train_dnc,predict_flow
from qnm.metrics import PortCounters,port_delta,combine_path_metrics,normalize_metric,link_dropped_packet_pct
from qnm.simulator import QNMSimulator
from dqs.reward_function import dqs_cost
from dqs.agent import DQSAgent
from dqs.environment import pack_candidates,RoutingEnvironment
from baselines.routing import shortest_path,static_route,qos_aware
from integration.pipeline import run_pipeline
from qnm.live_adapter import build_live_candidate
from integration.adapters import to_dpid
from integration.interfaces import RyuRESTController
from scheduler.qos_scheduler import build_queue_action

class TestProject(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); cls.base=Path(cls.tmp.name)
        cls.df=generate_synthetic_dataset(cls.base/"flows.csv",rows_per_class=30,seed=9)
        cls.scores,cls.bundle=train_dnc(cls.df,cls.base/"reports",cls.base/"models",meta_max_iter=40)
        cls.model=cls.base/"models"/"paa_dnn_meta.joblib"
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def test_dataset_load_and_features(self):
        self.assertEqual(len(load_dataset(self.base/"flows.csv")),300)
        self.assertEqual(len(FEATURES),7)
        from common.schema import COS_NAMES,QUEUE_BW_KBPS
        self.assertEqual(len(COS_NAMES),10); self.assertIsNone(QUEUE_BW_KBPS[9])
        self.assertEqual(build_queue_action(1)['dscp'],46); self.assertIsNone(build_queue_action(9)['minimum_bandwidth_kbps'])
    def test_dnc_models_and_prediction(self):
        self.assertEqual(set(self.scores.model),{"DecisionTree","RandomForest","KNN","PAA_DNN_meta"})
        row=self.df.iloc[0]; pred=predict_flow(self.model,{k:row[k] for k in FEATURES})
        self.assertIn(pred["cos_id"],range(10))
    def test_qnm_metrics(self):
        p=PortCounters("1",1,1,1000,2000,10,20,0,0)
        c=PortCounters("1",1,2,2000,4000,20,40,1,2)
        m=port_delta(p,c,10)
        self.assertGreater(m.tx_rate_mbps,0); self.assertGreaterEqual(m.available_bandwidth_mbps,0)
        sim=QNMSimulator(seed=1,num_paths=4); self.assertEqual(len(sim.sample_candidates(2)),4)
    def test_reward_eq24_shape_and_cos_queue(self):
        met={"bandwidth":5,"delay":10,"packet_loss":1,"dropped_packets":2,"queue_rates":[10]*10}
        a,_=dqs_cost(met,0); met["queue_rates"][0]=20
        b,_=dqs_cost(met,0); self.assertGreater(b,a)
    def test_agent_training_and_checkpoint(self):
        env=RoutingEnvironment(seed=1,max_steps=3); s,m,c=env.reset(2); agent=DQSAgent()
        for i in range(300):
            agent.remember(s,i%4,1.0,s,False,m)
        self.assertIsNotNone(agent.learn())
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"a.pt"; agent.save(str(f)); new=DQSAgent(); new.load(str(f))
            self.assertIn(new.select_action(s,m),range(4))
    def test_live_adapter_and_dpid(self):
        edge={"available_bandwidth_mbps":5.0,"delay_ms":2.0,"packet_loss_pct":1.0,
              "dropped_packets_pct":0.2,"queue_rates_pct":[float(i) for i in range(10)]}
        candidate=build_live_candidate("p1",[1,2],[edge])
        self.assertAlmostEqual(candidate.metrics.delay_ms,2.0)
        self.assertEqual(candidate.metrics.queue_rates_pct[4],4.0)
        self.assertEqual(to_dpid("s12"),12)
        from common.schema import RoutingDecision,PathMetrics
        pm=PathMetrics(1,1,0,0,(0,)*10)
        decision=RoutingDecision("f",0,"p",("s1","s2"),0,0,"DQS","live",pm.to_dict())
        with self.assertRaises(ValueError): RyuRESTController().install_route(decision)
    def test_baselines(self):
        env=RoutingEnvironment(seed=3); _,_,c=env.reset(1)
        self.assertIn(shortest_path(c),range(4)); self.assertEqual(static_route(c),0)
        self.assertIn(qos_aware(c,1),range(4))
    def test_full_offline_integration(self):
        rows=[{**{k:float(self.df.iloc[i][k]) for k in FEATURES},"flow_id":f"t{i}"} for i in range(5)]
        with tempfile.TemporaryDirectory() as d:
            # train a tiny DQS checkpoint for pipeline smoke
            env=RoutingEnvironment(seed=4,max_steps=2); s,m,c=env.reset()
            agent=DQSAgent(); agent.save(str(Path(d)/"agent.pt"))
            out=run_pipeline(rows,str(self.model),str(Path(d)/"agent.pt"),str(Path(d)/"out"))
            self.assertEqual(len(out),5); self.assertTrue((Path(d)/"out"/"decisions.csv").exists())

if __name__=="__main__": unittest.main(verbosity=2)
