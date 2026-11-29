import argparse, csv, random
from pathlib import Path
import numpy as np, torch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from dqs.agent import DQSAgent
from dqs.environment import RoutingEnvironment
from dqs.config import DQS_CONFIG
def train(episodes=None,steps=None,seed=42,model="models/dqs/dqs_agent.pt",out="results/dqs"):
    episodes=int(DQS_CONFIG["episodes"] if episodes is None else episodes)
    steps=int(DQS_CONFIG["steps_per_episode"] if steps is None else steps)
    torch.set_num_threads(1)
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    Path(out).mkdir(parents=True,exist_ok=True)
    env=RoutingEnvironment(seed=seed,max_steps=steps); agent=DQSAgent()
    hist=[]
    for ep in range(episodes):
        s,m,cands=env.reset(cos_id=ep%10); total=0.; losses=[]; done=False
        while not done:
            a=agent.select_action(s,m,training=True)
            ns,cost,done,nm,nc,parts=env.step(a)
            agent.remember(s,a,cost,ns,done,nm); loss=agent.learn()
            if loss is not None: losses.append(loss)
            total+=cost; s,m,cands=ns,nm,nc
        hist.append({"episode":ep+1,"mean_cost":total/steps,
                     "mean_loss":float(np.mean(losses)) if losses else None,"epsilon":agent.epsilon})
    agent.save(model)
    with open(Path(out)/"training_history.csv","w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(hist[0])); w.writeheader(); w.writerows(hist)
    for key,title in [("mean_cost","DQS episode cost"),("mean_loss","DQN training loss"),("epsilon","Exploration epsilon")]:
        vals=[np.nan if x[key] is None else x[key] for x in hist]
        plt.figure(figsize=(8,4)); plt.plot(range(1,len(vals)+1),vals)
        plt.xlabel("Episode"); plt.ylabel(key); plt.title(title+" (synthetic simulation)")
        plt.grid(alpha=.25); plt.tight_layout(); plt.savefig(Path(out)/f"{key}.png",dpi=140); plt.close()
    return hist,agent
def main():
    p=argparse.ArgumentParser(); p.add_argument("--episodes",type=int,default=int(DQS_CONFIG["episodes"])); p.add_argument("--steps",type=int,default=int(DQS_CONFIG["steps_per_episode"]))
    p.add_argument("--seed",type=int,default=42); p.add_argument("--model",default="models/dqs/dqs_agent.pt"); p.add_argument("--out",default="results/dqs")
    a=p.parse_args(); h,_=train(a.episodes,a.steps,a.seed,a.model,a.out); print(f"Trained {len(h)} episodes; saved {a.model}")
if __name__=="__main__": main()
