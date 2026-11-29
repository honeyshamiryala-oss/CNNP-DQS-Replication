"""Synthetic candidate-path environment for offline DQS training/evaluation."""
import numpy as np
from qnm.simulator import QNMSimulator
from dqs.config import MAX_PATHS,PATH_FEATURES,STATE_SIZE
from dqs.reward_function import dqs_cost
from qnm.metrics import normalize_metric
from dqs.config import DQS_CONFIG

BOUNDS=DQS_CONFIG["metric_bounds"]
def candidate_to_row(c):
    m=c.metrics
    return [m.available_bandwidth_mbps,m.delay_ms,m.packet_loss_pct,m.dropped_packets_pct,*m.queue_rates_pct]
def pack_candidates(candidates,cos_id=9):
    if not candidates or len(candidates)>MAX_PATHS: raise ValueError("Candidate count outside configured maximum")
    arr=np.zeros((MAX_PATHS,PATH_FEATURES),dtype=np.float32)
    for i,c in enumerate(candidates):
        row=candidate_to_row(c)
        bds=[BOUNDS["bandwidth_mbps"],BOUNDS["delay_ms"],BOUNDS["packet_loss_pct"],BOUNDS["dropped_packets"],*([BOUNDS["queue_rate_pct"]]*10)]
        arr[i]=[normalize_metric(v,bd) / 100.0 for v,bd in zip(row,bds)]
    mask=np.zeros(MAX_PATHS,dtype=bool); mask[:len(candidates)]=True
    cid=int(cos_id)
    if not 0<=cid<10: raise ValueError('cos_id must be 0..9')
    cos_onehot=np.zeros(10,dtype=np.float32); cos_onehot[cid]=1.0
    state=np.concatenate([arr.reshape(-1),cos_onehot]).astype(np.float32)
    return state,mask
class RoutingEnvironment:
    def __init__(self,seed=42,num_paths=MAX_PATHS,max_steps=40):
        self.seed=seed; self.rng=np.random.default_rng(seed)
        self.num_paths=int(num_paths); self.max_steps=int(max_steps); self.step_no=0
        self.qnm=QNMSimulator(seed=seed,num_paths=num_paths)
        self.cos_id=9
    def reset(self,cos_id=9):
        self.cos_id=int(cos_id); self.step_no=0
        self.candidates=self.qnm.sample_candidates(self.cos_id)
        s,m=pack_candidates(self.candidates,self.cos_id)
        return s,m,self.candidates
    def step(self,action):
        if not 0<=int(action)<len(self.candidates): raise ValueError("Invalid path action")
        selected=self.candidates[int(action)].metrics
        cost,parts=dqs_cost({"bandwidth":selected.available_bandwidth_mbps,
            "delay":selected.delay_ms,"packet_loss":selected.packet_loss_pct,
            "dropped_packets":selected.dropped_packets_pct,
            "queue_rates":selected.queue_rates_pct},self.cos_id)
        self.step_no+=1; done=self.step_no>=self.max_steps
        self.candidates=self.qnm.sample_candidates(self.cos_id)
        ns,nm=pack_candidates(self.candidates,self.cos_id)
        return ns,float(cost),done,nm,self.candidates,parts
