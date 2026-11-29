from collections import deque
import random
import numpy as np
class ReplayMemory:
    def __init__(self, capacity): self.memory=deque(maxlen=int(capacity))
    def push(self,state,action,cost,next_state,done,next_mask):
        self.memory.append((np.asarray(state,dtype=np.float32),int(action),float(cost),
            np.asarray(next_state,dtype=np.float32),bool(done),np.asarray(next_mask,dtype=np.bool_)))
    def sample(self,n):
        batch=random.sample(self.memory,n)
        s,a,c,ns,d,m=zip(*batch)
        return np.stack(s),np.asarray(a),np.asarray(c,dtype=np.float32),np.stack(ns),np.asarray(d,dtype=np.float32),np.stack(m)
    def __len__(self): return len(self.memory)
