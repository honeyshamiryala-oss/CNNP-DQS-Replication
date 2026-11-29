"""Equation (24) cost objective and Equation (25) metric normalization.

Paper Eq. (24): w_BW*(1/BW_free) + w_D*D + w_PL*PL + w_DP*DP + w_r*r_phi.
The agent minimizes this objective (the paper selects minimum Q-values).
Each metric is min-max normalized to [0,100] per Eq. (25) before insertion.
The paper only constrains weights to [0,1]; it does not publish selected values
or normalization bounds. Defaults are explicitly configurable engineering
assumptions, not paper-reported hyperparameters.
"""
import numpy as np
from dqs.config import DQS_CONFIG

WEIGHTS=DQS_CONFIG["weights"]
BOUNDS=DQS_CONFIG["metric_bounds"]
def normalize_eq25(value,bounds,target=(0.0,100.0)):
    lo,hi=map(float,bounds); nlo,nhi=map(float,target); x=float(value)
    if not np.isfinite(x) or not np.isfinite(lo+hi) or hi<lo:
        raise ValueError("Invalid metric or bounds")
    if hi==lo: return (nlo+nhi)/2.0
    return float((nhi-nlo)*(x-lo)/(hi-lo)+nlo)

def dqs_cost(metrics,cos_id,weights=None,bounds=None):
    """Return exact Eq.24 structure using Eq.25-normalized inputs.

    queue term is r_phi for the flow's own CoS, not the average of all queues.
    The paper's positive queue-rate term is retained (no inversion).
    """
    w=dict(WEIGHTS if weights is None else weights)
    b=dict(BOUNDS if bounds is None else bounds)
    expected={"bandwidth","delay","packet_loss","dropped_packets","queue_rate"}
    if set(w)!=expected: raise ValueError(f"weights must be {sorted(expected)}")
    if any(not np.isfinite(float(v)) or not 0<=float(v)<=1 for v in w.values()):
        raise ValueError("Equation 24 weights must be in [0,1]")
    cid=int(cos_id)
    q=np.asarray(metrics["queue_rates"],dtype=float).reshape(-1)
    if not 0<=cid<10 or q.size!=10: raise ValueError("cos_id and queue_rates must identify one of ten queues")
    bw=normalize_eq25(metrics["bandwidth"],b["bandwidth_mbps"])
    delay=normalize_eq25(metrics["delay"],b["delay_ms"])
    loss=normalize_eq25(metrics["packet_loss"],b["packet_loss_pct"])
    drops=normalize_eq25(metrics["dropped_packets"],b["dropped_packets"])
    qphi=normalize_eq25(q[cid],b["queue_rate_pct"])
    inv_bw=1.0/max(bw,1e-6)
    parts={"bandwidth_inverse":inv_bw,"delay":delay,"packet_loss":loss,
           "dropped_packets":drops,"queue_rate_phi":qphi}
    total=(w["bandwidth"]*inv_bw+w["delay"]*delay+w["packet_loss"]*loss+
           w["dropped_packets"]*drops+w["queue_rate"]*qphi)
    return float(total),parts
