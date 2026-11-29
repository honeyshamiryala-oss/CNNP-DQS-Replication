import subprocess
import json
import time
from datetime import datetime


SWITCHES = [f"sw{i}" for i in range(1, 13)]


def run_ovs_command(command):
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.stdout.strip()
    except Exception as error:
        return str(error)


def collect_statistics():
    snapshot = {
        "timestamp": datetime.now().isoformat(),
        "switches": {}
    }

    for switch in SWITCHES:

        flows = run_ovs_command([
            "ovs-ofctl", "-O", "OpenFlow13",
            "dump-flows", switch
        ])

        ports = run_ovs_command([
            "ovs-ofctl", "-O", "OpenFlow13",
            "dump-ports", switch
        ])

        snapshot["switches"][switch] = {
            "flows": flows,
            "ports": ports
        }

    return snapshot


if __name__ == "__main__":

    print("CNNP QoS Network Monitor")
    print("Collecting OVS flow and port statistics...")

    while True:

        data = collect_statistics()

        filename = "logs/qnm_latest.json"

        with open(filename, "w") as file:
            json.dump(data, file, indent=4)

        print(
            f"[{data['timestamp']}] "
            f"Collected statistics from "
            f"{len(data['switches'])} switches"
        )

        time.sleep(5)
