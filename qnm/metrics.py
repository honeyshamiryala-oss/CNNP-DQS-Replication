"""QNM metric derivations following DQS paper Equations 8–19."""
from dataclasses import dataclass
from math import prod
from typing import Sequence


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
    packet_loss_pct: float
    dropped_packets_pct: float
    dropped_packets: int


def rate_mbps(byte_delta, interval_s):
    if interval_s <= 0:
        raise ValueError("interval_s must be positive")
    return max(0.0, float(byte_delta)) * 8.0 / interval_s / 1_000_000.0


def port_delta(previous: PortCounters, current: PortCounters,
               capacity_mbps: float) -> PortMetrics:
    dt = current.timestamp - previous.timestamp
    if dt <= 0:
        raise ValueError("Counter timestamps must increase")

    tx = rate_mbps(current.tx_bytes - previous.tx_bytes, dt)
    rx = rate_mbps(current.rx_bytes - previous.rx_bytes, dt)
    current_capacity = max(tx, rx)
    capacity = max(float(capacity_mbps), 1e-12)
    available = max(0.0, float(capacity_mbps) - current_capacity)
    util = min(100.0, 100.0 * current_capacity / capacity)

    tx_packets = max(0, current.tx_packets - previous.tx_packets)
    rx_packets = max(0, current.rx_packets - previous.rx_packets)
    tx_drop = max(0, current.tx_dropped - previous.tx_dropped)
    rx_drop = max(0, current.rx_dropped - previous.rx_dropped)

    # Eq. 13: packet loss from transmitted vs received packet counts.
    packet_loss = min(
        100.0,
        100.0 * max(0, tx_packets - rx_packets) / max(tx_packets, 1)
    )

    # Eq. 15: dropped packets are a separate counter-derived metric.
    dropped_pct = min(
        100.0,
        100.0 * (tx_drop + rx_drop) / max(tx_packets, 1)
    )

    return PortMetrics(
        tx, rx, current_capacity, available, util,
        packet_loss, dropped_pct, tx_drop + rx_drop
    )


def link_dropped_packet_pct(source_port_drop_pct, destination_port_drop_pct):
    return max(float(source_port_drop_pct), float(destination_port_drop_pct))


def combine_path_metrics(edges: Sequence[dict],
                         queue_rates_by_cos: Sequence[Sequence[float]]):
    if not edges:
        raise ValueError("A path must contain at least one edge")

    free = min(float(e["available_bandwidth_mbps"]) for e in edges)
    delay = sum(float(e["delay_ms"]) for e in edges)
    loss = 100.0 * (
        1.0 - prod(1.0 - float(e["packet_loss_pct"]) / 100.0 for e in edges)
    )
    drops = 100.0 * (
        1.0 - prod(1.0 - float(e["dropped_packets_pct"]) / 100.0
                   for e in edges)
    )

    if len(queue_rates_by_cos) != 10:
        raise ValueError("Expected ten per-CoS queue rate series")

    qpath = tuple(
        min(float(v) for v in queue_rates_by_cos[c])
        for c in range(10)
    )
    throughput = min(float(e.get("throughput_mbps", 0.0)) for e in edges)
    util = max(float(e.get("utilization_pct", 0.0)) for e in edges)

    return {
        "available_bandwidth_mbps": free,
        "delay_ms": delay,
        "packet_loss_pct": loss,
        "dropped_packets_pct": drops,
        "queue_rates_pct": qpath,
        "throughput_mbps": throughput,
        "utilization_pct": util,
    }


def normalize_metric(value, bounds, target_range=(0.0, 100.0)):
    lo, hi = map(float, bounds)
    nlo, nhi = map(float, target_range)
    x = float(value)
    if hi < lo or nhi < nlo:
        raise ValueError("Invalid normalization bounds")
    if hi == lo:
        return (nlo + nhi) / 2.0
    return (nhi - nlo) * (x - lo) / (hi - lo) + nlo
