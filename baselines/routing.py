from dqs.reward_function import dqs_cost
def shortest_path(candidates):
    return min(range(len(candidates)),key=lambda i:candidates[i].metrics.hop_count)
def static_route(candidates): return 0
def qos_aware(candidates,cos_id):
    return min(range(len(candidates)),key=lambda i:dqs_cost({
        "bandwidth":candidates[i].metrics.available_bandwidth_mbps,
        "delay":candidates[i].metrics.delay_ms,
        "packet_loss":candidates[i].metrics.packet_loss_pct,
        "dropped_packets":candidates[i].metrics.dropped_packets_pct,
        "queue_rates":candidates[i].metrics.queue_rates_pct},cos_id)[0])
