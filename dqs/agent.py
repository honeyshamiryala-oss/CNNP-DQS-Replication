import os, random
import numpy as np
import torch
from torch import nn, optim
from dqs.config import *
from dqs.dqn_model import QNetwork
from dqs.replay_memory import ReplayMemory

class DQSAgent:
    """Cost-minimizing DQN with online/target networks and masked path actions."""
    def __init__(self,state_size=STATE_SIZE,num_actions=NUM_ACTIONS,device="cpu"):
        self.device=torch.device(device)
        self.state_size=int(state_size); self.num_actions=int(num_actions)
        self.online=QNetwork(self.state_size,self.num_actions,HIDDEN).to(self.device)
        self.target=QNetwork(self.state_size,self.num_actions,HIDDEN).to(self.device)
        self.target.load_state_dict(self.online.state_dict()); self.target.eval()
        self.optimizer=optim.Adam(self.online.parameters(),lr=LEARNING_RATE)
        self.loss_fn=nn.MSELoss()
        self.memory=ReplayMemory(REPLAY_CAPACITY); self.steps=0; self.epsilon=EPSILON_MAX
    def _state(self,x):
        a=np.asarray(x,dtype=np.float32)
        if a.shape!=(self.state_size,) or not np.isfinite(a).all(): raise ValueError(f"state must be finite shape ({self.state_size},)")
        return a
    def _mask(self,x):
        m=np.asarray(x,dtype=bool)
        if m.shape!=(self.num_actions,) or not m.any(): raise ValueError("action mask invalid or empty")
        return m
    def select_action(self,state,mask,training=False):
        s=self._state(state); m=self._mask(mask); valid=np.flatnonzero(m)
        if training and random.random()<self.epsilon: return int(random.choice(valid.tolist()))
        with torch.no_grad():
            q=self.online(torch.tensor(s,dtype=torch.float32,device=self.device).unsqueeze(0))[0].cpu().numpy()
        q[~m]=np.inf
        return int(np.argmin(q))
    def remember(self,*transition):
        s,a,c,ns,d,m=transition
        if not self._mask(m)[int(a)]: raise ValueError("Cannot store an invalid action")
        self.memory.push(self._state(s),a,float(c),self._state(ns),d,self._mask(m))
    def learn(self):
        if len(self.memory)<max(REPLAY_WARMUP,BATCH_SIZE): return None
        states,actions,costs,next_states,dones,masks=self.memory.sample(BATCH_SIZE)
        states=torch.tensor(states,dtype=torch.float32,device=self.device)
        actions=torch.tensor(actions,dtype=torch.long,device=self.device)
        costs=torch.tensor(costs,dtype=torch.float32,device=self.device)
        ns=torch.tensor(next_states,dtype=torch.float32,device=self.device)
        dones=torch.tensor(dones,dtype=torch.float32,device=self.device)
        masks=torch.tensor(masks,dtype=torch.bool,device=self.device)
        pred=self.online(states).gather(1,actions[:,None]).squeeze(1)
        with torch.no_grad():
            nxt=self.target(ns).masked_fill(~masks,torch.inf)
            min_q=nxt.min(1).values
            min_q=torch.where(torch.isfinite(min_q),min_q,torch.zeros_like(min_q))
            target=costs+GAMMA*(1-dones)*min_q
        loss=self.loss_fn(pred,target)
        self.optimizer.zero_grad(set_to_none=True); loss.backward()
        torch.nn.utils.clip_grad_norm_(self.online.parameters(),5.0)
        self.optimizer.step(); self.steps+=1
        self.epsilon=max(EPSILON_MIN,EPSILON_MAX-self.steps*EPSILON_DECAY)
        if self.steps%TARGET_UPDATE==0: self.target.load_state_dict(self.online.state_dict())
        return float(loss.item())
    def save(self,path=MODEL_PATH):
        os.makedirs(os.path.dirname(path) or ".",exist_ok=True)
        torch.save({"online":self.online.state_dict(),"target":self.target.state_dict(),
            "steps":self.steps,"epsilon":self.epsilon,"state_size":self.state_size,
            "num_actions":self.num_actions},path)
    def load(self,path=MODEL_PATH):
        ckpt=torch.load(path,map_location=self.device,weights_only=False)
        if ckpt["state_size"]!=self.state_size or ckpt["num_actions"]!=self.num_actions:
            raise ValueError("Checkpoint dimensions mismatch")
        self.online.load_state_dict(ckpt["online"]); self.target.load_state_dict(ckpt["target"])
        self.steps=int(ckpt["steps"]); self.epsilon=float(ckpt["epsilon"])
