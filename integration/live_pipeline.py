"""Live DNC -> QNM -> DQS -> Ryu integration."""

import argparse
import json
import time
import uuid
from pathlib import Path
from datetime import datetime

from common.schema import PathMetrics, PathCandidate
from dnc.classifier import predict_flow
from dqs.agent import DQSAgent
from dqs.environment import pack_candidates
from integration.adapters import make_decision
from integration.interfaces import RyuRESTController


QNM_FILE = Path("logs/qnm_openflow.json")


def load_qnm():
    with QNM_FILE.open() as f:
        return json.load(f)


def find_port(snapshot, sid, port):
    return next(
        p for p in snapshot["switches"][str(sid)]["ports"]
        if p["port"] == port
    )


def find_flow(snapshot, sid, src, dst):
    for flow in snapshot["switches"][str(sid)]["flows"]:
        match = str(flow.get("match", ""))
        if src in match and dst in match:
            return flow
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", required=True)
    parser.add_argument("--dst", required=True)
    parser.add_argument("--nodes", nargs="+", type=int, required=True)
    parser.add_argument("--final-port", type=int, required=True)
    parser.add_argument("--delay-ms", type=float, required=True)
    parser.add_argument("--loss-pct", type=float, default=0.0)
    parser.add_argument("--capacity-mbps", type=float, default=10.0)
    parser.add_argument("--interval", type=int, default=10)
    args = parser.parse_args()

    flow_id = "live-" + uuid.uuid4().hex[:10]

    print("\n========== CNNP LIVE PIPELINE ==========")

    # 1. Collect live QNM snapshots.
    print("\n[1/5] Collecting live QNM measurements...")
    first = load_qnm()
    time.sleep(args.interval)
    second = load_qnm()

    t1 = datetime.fromisoformat(first["timestamp"])
    t2 = datetime.fromisoformat(second["timestamp"])
    dt = (t2 - t1).total_seconds()

    if dt <= 0:
        raise RuntimeError("QNM snapshots did not advance.")

    # 2. Obtain flow statistics from OpenFlow.
    print("[2/5] Extracting flow features...")

    flow = None
    for sid in args.nodes:
        flow = find_flow(second, sid, args.src, args.dst)
        if flow:
            break

    if flow is None:
        raise RuntimeError(
            "Flow not found. Generate traffic between the selected hosts first."
        )

    features = {
        "protocol": 6,
        "src_port": 0,
        "des_port": 0,
        "src_packets": float(flow.get("packets", 0)),
        "src_bytes": float(flow.get("bytes", 0)),
        "des_packets": 0.0,
        "des_bytes": 0.0,
    }

    # 3. DNC classification.
    print("[3/5] Running DNC classification...")
    prediction = predict_flow(
        "models/dnc/paa_dnn_meta.joblib", features
    )
    cos = prediction["cos_id"]

    print("CoS:", cos)
    print("Class:", prediction["cos_name"])
    print("Confidence:", round(prediction["confidence"], 4))

    # 4. Build measured candidate metrics.
    print("[4/5] Building live QNM candidate...")

    # Directed route: sw2:1 -> sw1:2 -> sw3:2
    route_ports = [
        (args.nodes[0], 1),
        (args.nodes[1], 2),
        (args.nodes[2], args.final_port),
    ]

    edge_samples = []
    queue0_rates = []

    for sid, port in route_ports:
        old = find_port(first, sid, port)
        new = find_port(second, sid, port)

        tx = max(0, new["tx_bytes"] - old["tx_bytes"]) * 8 / dt / 1e6
        rx = max(0, new["rx_bytes"] - old["rx_bytes"]) * 8 / dt / 1e6

        current = max(tx, rx)
        capacity = args.capacity_mbps

        drops = (
            max(0, new["tx_dropped"] - old["tx_dropped"])
            + max(0, new["rx_dropped"] - old["rx_dropped"])
        )

        packets = max(
            1, new["tx_packets"] - old["tx_packets"]
        )

        loss = min(100.0, drops / packets * 100.0)

        edge_samples.append({
            "available_bandwidth_mbps": max(0.0, capacity-current),
            "delay_ms": args.delay_ms / len(route_ports),
            "packet_loss_pct": args.loss_pct / len(route_ports),
            "dropped_packets_pct": loss,
            "utilization_pct": min(100.0, current/capacity*100),
            "throughput_mbps": tx,
        })

        old_q = next(
            (q for q in first["switches"][str(sid)]["queues"]
             if q["port"] == port and q["queue_id"] == 0), None
        )
        new_q = next(
            (q for q in second["switches"][str(sid)]["queues"]
             if q["port"] == port and q["queue_id"] == 0), None
        )

        if old_q and new_q:
            qrate = max(
                0, new_q["tx_bytes"] - old_q["tx_bytes"]
            ) * 8 / dt / 1e6
            queue0_rates.append(
                min(100.0, qrate / max(tx, 0.000001) * 100)
            )

    # Only queue 0 is currently deployed.
    # Other nine inputs are neutral placeholders, NOT live measurements.
    q0 = sum(queue0_rates) / len(queue0_rates) if queue0_rates else 0.0
    queue_features = tuple([q0] + [0.0] * 9)

    metrics = PathMetrics(
        available_bandwidth_mbps=min(
            e["available_bandwidth_mbps"] for e in edge_samples
        ),
        delay_ms=args.delay_ms,
        packet_loss_pct=args.loss_pct,
        dropped_packets_pct=max(
            e["dropped_packets_pct"] for e in edge_samples
        ),
        queue_rates_pct=queue_features,
        utilization_pct=max(e["utilization_pct"] for e in edge_samples),
        throughput_mbps=min(e["throughput_mbps"] for e in edge_samples),
        hop_count=len(edge_samples),
    )

    candidate = PathCandidate(
        path_id="live-" + "-".join(map(str, args.nodes)),
        nodes=tuple(map(str, args.nodes)),
        metrics=metrics,
    )

    # 5. DQS inference and live Ryu installation.
    print("[5/5] Running DQS and contacting Ryu...")

    state, mask = pack_candidates([candidate], cos)

    agent = DQSAgent()
    agent.load("models/dqs/dqs_agent.pt")

    action = agent.select_action(state, mask, training=False)

    decision = make_decision(
        flow_id,
        cos,
        candidate,
        action,
        "DQS",
        source="live_qnm",
        match={
            "ipv4_src": args.src,
            "ipv4_dst": args.dst,
            "final_out_port": args.final_port,
        },
    )

    controller = RyuRESTController()
    result = controller.install_route(decision)

    report = {
        "flow_id": flow_id,
        "mode": "live_openflow",
        "dnc": prediction,
        "dqs_action": action,
        "path": list(candidate.nodes),
        "metrics": metrics.to_dict(),
        "controller_result": result,
        "measurement_provenance": {
            "bandwidth": "live OpenFlow port counter deltas",
            "drops": "live OpenFlow port counter deltas",
            "delay": "externally supplied active measurement",
            "packet_loss": "externally supplied active measurement",
            "queue_0": "live queue counters where available",
            "queues_1_to_9": "unavailable; zero-valued model placeholders",
            "candidate_count": 1,
            "alternative_path_optimization": False,
        },
    }

    Path("results/live").mkdir(parents=True, exist_ok=True)

    output = Path("results/live") / f"{flow_id}.json"
    output.write_text(json.dumps(report, indent=2))

    print("\n========== LIVE RESULT ==========")
    print(json.dumps(report, indent=2))
    print("\nSaved:", output)


if __name__ == "__main__":
    main()
