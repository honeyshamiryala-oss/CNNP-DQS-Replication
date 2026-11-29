"""QNM metric derivations. Units follow the paper's path metric definitions."""
from dataclasses import dataclass, asdict
from math import prod
from typing import Sequence
import time

@dataclass
class PortCounters:
    dpid: str
    port_no: int
    timestamp: float
    rx_bytes: int
    tx_bytes: int
    rx_packets: int
    tx_packets: int
    rx_dropped: int = 0
    tx_dropped: int = 0

@dataclass
class PortMetrics:
    tx_rate_mbps: float
    rx_rate_mbps: float
    current_capacity_mbps: float
    available_bandwidth_mbps: float
    utilization_pct: float
    dropped_packets_pct: float
    dropped_packets: int

def rate_mbps(byte_delta, interval_s):
    if interval_s <= 0: raise ValueError("interval_s must be positive")
    return max(0.0,float(byte_delta))*8.0/interval_s/1_000_000.0

def port_delta(previous: PortCounters, current: PortCounters, capacity_mbps: float) -> PortMetrics:
    dt=current.timestamp-previous.timestamp
    if dt<=0: raise ValueError("Counter timestamps must increase")
    tx=rate_mbps(current.tx_bytes-previous.tx_bytes,dt)
    rx=rate_mbps(current.rx_bytes-previous.rx_bytes,dt)
    # Current capacity is estimated from the larger observed direction rate.
    current_capacity=max(tx,rx)
    available=max(0.0,float(capacity_mbps)-current_capacity)
    util=min(100.0,100.0*current_capacity/max(float(capacity_mbps),1e-12))
    tx_drop=max(0,current.tx_dropped-previous.tx_dropped)
    rx_drop=max(0,current.rx_dropped-previous.rx_dropped)
    tx_pk=max(0,current.tx_packets-previous.tx_packets)
    loss=min(100.0,100.0*(tx_drop+rx_drop)/max(tx_pk,1))
    return PortMetrics(tx,rx,current_capacity,available,util,loss,tx_drop+rx_drop)

def link_dropped_packet_pct(source_port_drop_pct, destination_port_drop_pct):
    """Paper Section 4.2 defines per-link drop percentage as the max of endpoint ports."""
    return max(float(source_port_drop_pct),float(destination_port_drop_pct))

def combine_path_metrics(edges: Sequence[dict], queue_rates_by_cos: Sequence[Sequence[float]]):
    """Aggregate link metrics: min free bandwidth; sum delay; product-composed loss/drop;
    minimum per-CoS queue transmission rate along the path (paper Eq. 19).
    """
    if not edges: raise ValueError("A path must contain at least one edge")
    free=min(float(e["available_bandwidth_mbps"]) for e in edges)
    delay=sum(float(e["delay_ms"]) for e in edges)
    loss=100.0*(1.0-prod(1.0-float(e["packet_loss_pct"])/100.0 for e in edges))
    drops=100.0*(1.0-prod(1.0-float(e["dropped_packets_pct"])/100.0 for e in edges))
    qcount=len(queue_rates_by_cos)
    if qcount != 10: raise ValueError("Expected ten per-CoS queue rate series")
    # queue_rates_by_cos is [cos_id][edge_index], each rate is percent of port throughput.
    qpath=tuple(min(float(v) for v in queue_rates_by_cos[c]) for c in range(10))
    throughput=min(float(e.get("throughput_mbps",0.0)) for e in edges)
    util=max(float(e.get("utilization_pct",0.0)) for e in edges)
    return {"available_bandwidth_mbps":free,"delay_ms":delay,"packet_loss_pct":loss,
            "dropped_packets_pct":drops,"queue_rates_pct":qpath,
            "throughput_mbps":throughput,"utilization_pct":util}

def normalize_metric(value, bounds, target_range=(0.0,100.0)):
    lo,hi=map(float,bounds); nlo,nhi=map(float,target_range); x=float(value)
    if hi<lo or nhi< nlo: raise ValueError("Invalid normalization bounds")
    if hi==lo: return (nlo+nhi)/2.0
    return (nhi-nlo)*(x-lo)/(hi-lo)+nlo
