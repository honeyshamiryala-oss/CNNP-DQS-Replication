"""Convert verified live per-link measurements into canonical path candidates."""
from common.schema import PathCandidate,PathMetrics
from qnm.metrics import combine_path_metrics

REQUIRED_EDGE_FIELDS=("available_bandwidth_mbps","delay_ms","packet_loss_pct",
                      "dropped_packets_pct","queue_rates_pct")
def build_live_candidate(path_id,nodes,edge_samples):
    if not edge_samples: raise ValueError("edge_samples must not be empty")
    for i,e in enumerate(edge_samples):
        missing=[k for k in REQUIRED_EDGE_FIELDS if k not in e]
        if missing: raise ValueError(f"edge {i} missing live metrics: {missing}")
        if len(e["queue_rates_pct"])!=10: raise ValueError("each edge needs ten CoS queue-rate percentages")
    q_by_cos=[[edge["queue_rates_pct"][cid] for edge in edge_samples] for cid in range(10)]
    agg=combine_path_metrics(edge_samples,q_by_cos)
    metrics=PathMetrics(available_bandwidth_mbps=agg["available_bandwidth_mbps"],
        delay_ms=agg["delay_ms"],packet_loss_pct=agg["packet_loss_pct"],
        dropped_packets_pct=agg["dropped_packets_pct"],queue_rates_pct=agg["queue_rates_pct"],
        utilization_pct=agg["utilization_pct"],throughput_mbps=agg["throughput_mbps"],
        hop_count=len(edge_samples))
    return PathCandidate(str(path_id),tuple(nodes),metrics)
