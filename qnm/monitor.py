"""Unified QNM facade for simulation and live-stat snapshots."""
from qnm.simulator import QNMSimulator
class QNMMonitor:
    def __init__(self, mode="simulation", seed=42, **kwargs):
        if mode not in ("simulation","live"): raise ValueError("mode must be simulation or live")
        self.mode=mode
        self.simulator=QNMSimulator(seed=seed,**kwargs) if mode=="simulation" else None
    def candidate_paths(self, cos_id=9):
        if self.mode!="simulation": raise RuntimeError("Live mode obtains metrics from RyuCollector; use integration adapter.")
        return self.simulator.sample_candidates(cos_id)
