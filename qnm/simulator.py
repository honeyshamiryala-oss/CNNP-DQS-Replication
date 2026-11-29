"""Seeded offline QNM simulator; outputs are synthetic, never live measurements."""
import numpy as np
from common.schema import PathCandidate, PathMetrics
from qnm.metrics import combine_path_metrics

class QNMSimulator:
    def __init__(self, seed=42, link_capacity_mbps=10.0, num_paths=4, num_edges=3):
        self.rng=np.random.default_rng(seed)
        self.capacity=float(link_capacity_mbps)
        self.num_paths=int(num_paths); self.num_edges=int(num_edges); self.tick=0
        if not 1<=self.num_paths<=8: raise ValueError("num_paths must be 1..8")
    def sample_candidates(self, cos_id=9):
        self.tick+=1; phase=self.tick/8.0
        candidates=[]
        for p in range(self.num_paths):
            edge_metrics=[]
            q_by_cos=[[] for _ in range(10)]
            for e in range(self.num_edges+(p%2)):
                load=np.clip(0.25+0.35*np.sin(phase+p*0.9+e*0.4)+self.rng.normal(0,.06),.03,.95)
                current=self.capacity*load
                free=max(0.05,self.capacity-current)
                delay=max(.2,2.0+12*load+self.rng.normal(0,.6))
                loss=float(np.clip(0.15+load*2.8+self.rng.normal(0,.12),0,15))
                drop=float(np.clip(0.05+load*1.2+self.rng.normal(0,.08),0,10))
                throughput=max(.01,current)
                edge_metrics.append({"available_bandwidth_mbps":free,"delay_ms":delay,
                    "packet_loss_pct":loss,"dropped_packets_pct":drop,
                    "throughput_mbps":throughput,"utilization_pct":100*load})
                for c in range(10):
                    # Queue rates are transmission rate percentages for each CoS.
                    q_by_cos[c].append(float(np.clip((0.05+0.08*c+load*.35+self.rng.normal(0,.025))*100,0,100)))
            agg=combine_path_metrics(edge_metrics,q_by_cos)
            metrics=PathMetrics(available_bandwidth_mbps=agg["available_bandwidth_mbps"],
                delay_ms=agg["delay_ms"],packet_loss_pct=agg["packet_loss_pct"],
                dropped_packets_pct=agg["dropped_packets_pct"],queue_rates_pct=agg["queue_rates_pct"],
                utilization_pct=agg["utilization_pct"],throughput_mbps=agg["throughput_mbps"],
                hop_count=len(edge_metrics))
            nodes=tuple([f"s{(p+e)%12+1}" for e in range(len(edge_metrics)+1)])
            candidates.append(PathCandidate(f"path_{p}",nodes,metrics))
        return candidates
