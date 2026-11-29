import argparse, csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from dqs.agent import DQSAgent
from dqs.environment import RoutingEnvironment
from dqs.reward_function import dqs_cost

def evaluate(model="models/dqs/dqs_agent.pt",episodes=5,steps=250,seed=100,out="results/evaluation"):
    Path(out).mkdir(parents=True,exist_ok=True)
    agent=DQSAgent(); agent.load(model)
    policies=("DQS","ShortestPath","Static","QoSAware")
    records=[]
    for ep in range(episodes):
        env=RoutingEnvironment(seed=seed+ep,max_steps=steps)
        s,mask,cands=env.reset(cos_id=ep%10)
        for t in range(steps):
            valid=np.flatnonzero(mask)
            actions={"DQS":agent.select_action(s,mask,training=False),
                "ShortestPath":int(np.argmin([c.metrics.hop_count for c in cands])),
                "Static":0,
                "QoSAware":int(np.argmin([dqs_cost({"bandwidth":c.metrics.available_bandwidth_mbps,
                    "delay":c.metrics.delay_ms,"packet_loss":c.metrics.packet_loss_pct,
                    "dropped_packets":c.metrics.dropped_packets_pct,
                    "queue_rates":c.metrics.queue_rates_pct},env.cos_id)[0] for c in cands]))}
            for policy,a in actions.items():
                c=cands[a]; m=c.metrics
                cost,_=dqs_cost({"bandwidth":m.available_bandwidth_mbps,"delay":m.delay_ms,
                    "packet_loss":m.packet_loss_pct,"dropped_packets":m.dropped_packets_pct,
                    "queue_rates":m.queue_rates_pct},env.cos_id)
                records.append({"episode":ep+1,"step":t+1,"policy":policy,"path_id":c.path_id,
                    "cost":cost,"delay_ms":m.delay_ms,"throughput_mbps":m.throughput_mbps,
                    "available_bandwidth_mbps":m.available_bandwidth_mbps,
                    "packet_loss_pct":m.packet_loss_pct,"dropped_packets_pct":m.dropped_packets_pct,
                    "utilization_pct":m.utilization_pct,"queue_rate_phi_pct":m.queue_rates_pct[env.cos_id]})
            ns,cost,done,nm,nc,_=env.step(actions["DQS"]); s,mask,cands=ns,nm,nc
            if done: break
    fields=list(records[0])
    with open(Path(out)/"evaluation_per_step.csv","w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(records)
    metrics=["cost","delay_ms","throughput_mbps","available_bandwidth_mbps","packet_loss_pct","dropped_packets_pct","utilization_pct","queue_rate_phi_pct"]
    summaries=[]
    for pol in policies:
        rows=[r for r in records if r["policy"]==pol]; item={"policy":pol,"samples":len(rows)}
        for k in metrics: item[f"mean_{k}"]=float(np.mean([r[k] for r in rows])); item[f"std_{k}"]=float(np.std([r[k] for r in rows]))
        summaries.append(item)
    with open(Path(out)/"evaluation_summary.csv","w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(summaries[0])); w.writeheader(); w.writerows(summaries)
    for k in metrics:
        plt.figure(figsize=(8,4)); plt.bar([x["policy"] for x in summaries],[x[f"mean_{k}"] for x in summaries])
        plt.ylabel(k); plt.title(f"{k} comparison (synthetic simulation)"); plt.grid(axis="y",alpha=.25)
        plt.tight_layout(); plt.savefig(Path(out)/f"{k}_comparison.png",dpi=140); plt.close()
    return summaries
def main():
    p=argparse.ArgumentParser(); p.add_argument("--model",default="models/dqs/dqs_agent.pt")
    p.add_argument("--episodes",type=int,default=5); p.add_argument("--steps",type=int,default=250)
    p.add_argument("--seed",type=int,default=100); p.add_argument("--out",default="results/evaluation")
    a=p.parse_args(); rows=evaluate(a.model,a.episodes,a.steps,a.seed,a.out)
    for x in rows: print(x["policy"],"mean_cost=",round(x["mean_cost"],3),"delay=",round(x["mean_delay_ms"],3))
if __name__=="__main__": main()
