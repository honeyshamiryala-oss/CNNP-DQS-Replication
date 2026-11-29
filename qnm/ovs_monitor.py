import subprocess
import json
import time
import re
import os
from datetime import datetime

SWITCHES = [f"sw{i}" for i in range(1, 13)]
INTERVAL = 5
previous_ports = {}


def run_ovs(args):
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=5
        )
        return result.stdout
    except Exception as e:
        print("OVS command error:", e)
        return ""


def collect_statistics():
    global previous_ports

    now = time.time()
    snapshot = {
        "timestamp": datetime.now().isoformat(),
        "switches": {}
    }

    for switch in SWITCHES:

        flow_text = run_ovs([
            "ovs-ofctl", "-O", "OpenFlow13", "dump-flows", switch
        ])

        port_text = run_ovs([
            "ovs-ofctl", "-O", "OpenFlow13", "dump-ports", switch
        ])

        queue_text = run_ovs([
            "ovs-ofctl", "-O", "OpenFlow13", "queue-stats", switch
        ])

        # FLOW STATISTICS
        flows = []

        for line in flow_text.splitlines():
            if "n_packets=" not in line:
                continue

            def value(pattern):
                match = re.search(pattern, line)
                return match.group(1) if match else None

            flows.append({
                "packets": int(value(r"n_packets=(\d+)") or 0),
                "bytes": int(value(r"n_bytes=(\d+)") or 0),
                "source": value(r"dl_src=([0-9a-fA-F:]+)"),
                "destination": value(r"dl_dst=([0-9a-fA-F:]+)"),
                "input_port": value(r"in_port=(\d+)"),
                "output_port": value(r"actions=output:(\d+)")
            })

        # PORT STATISTICS
        ports = []
        current_ports = {}

        blocks = re.split(r"\n\s*port\s+", port_text)

        for block in blocks[1:]:
            header = block.splitlines()[0]
            port_match = re.search(r'(\d+|LOCAL|"[^"]+")', header)

            if not port_match:
                continue

            port_id = port_match.group(1).strip('"')

            rx = re.search(
                r"rx pkts=(\d+), bytes=(\d+), drop=(\d+)", block
            )
            tx = re.search(
                r"tx pkts=(\d+), bytes=(\d+), drop=(\d+)", block
            )

            if not rx or not tx:
                continue

            stats = {
                "rx_packets": int(rx.group(1)),
                "rx_bytes": int(rx.group(2)),
                "rx_dropped": int(rx.group(3)),
                "tx_packets": int(tx.group(1)),
                "tx_bytes": int(tx.group(2)),
                "tx_dropped": int(tx.group(3))
            }

            key = f"{switch}:{port_id}"
            old = previous_ports.get(key)

            if old:
                elapsed = now - old["time"]
                delta_bytes = max(
                    0, stats["tx_bytes"] - old["tx_bytes"]
                )

                stats["throughput_kbps"] = round(
                    delta_bytes * 8 / elapsed / 1000, 3
                ) if elapsed > 0 else 0
            else:
                stats["throughput_kbps"] = None

            current_ports[key] = {
                "tx_bytes": stats["tx_bytes"],
                "time": now
            }

            ports.append({"port": port_id, **stats})

        previous_ports.update(current_ports)

        # QUEUE STATISTICS
        queues = []

        for line in queue_text.splitlines():
            match = re.search(
                r'port\s+"?([^"\s]+)"?\s+queue\s+(\d+):\s*'
                r'bytes=(\d+),\s*pkts=(\d+),\s*errors=(\d+)',
                line
            )

            if match:
                queues.append({
                    "port": match.group(1),
                    "queue_id": int(match.group(2)),
                    "tx_bytes": int(match.group(3)),
                    "tx_packets": int(match.group(4)),
                    "tx_errors": int(match.group(5))
                })

        snapshot["switches"][switch] = {
            "flows": flows,
            "ports": ports,
            "queues": queues
        }

    return snapshot


if __name__ == "__main__":
    print("CNNP Numerical QoS Network Monitor")
    print("Monitoring 12 switches every", INTERVAL, "seconds")

    os.makedirs("logs", exist_ok=True)

    try:
        while True:
            data = collect_statistics()

            with open("logs/qnm_latest.json", "w") as f:
                json.dump(data, f, indent=4)

            total_flows = sum(
                len(s["flows"]) for s in data["switches"].values()
            )
            total_ports = sum(
                len(s["ports"]) for s in data["switches"].values()
            )
            total_queues = sum(
                len(s["queues"]) for s in data["switches"].values()
            )

            print(
                data["timestamp"],
                "| switches:", len(data["switches"]),
                "| flows:", total_flows,
                "| ports:", total_ports,
                "| queues:", total_queues
            )

            time.sleep(INTERVAL)

    except KeyboardInterrupt:
        print("\nQNM stopped.")
