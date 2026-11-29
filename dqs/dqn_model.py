import torch
from torch import nn
class QNetwork(nn.Module):
    """One-hidden-layer 50-neuron Q network (paper Section 5.2.1)."""
    def __init__(self,state_size,num_actions,hidden=50):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(state_size,hidden),nn.ReLU(),nn.Linear(hidden,num_actions))
    def forward(self,x): return self.net(x)
