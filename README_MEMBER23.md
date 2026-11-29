# CNNP_DQS — Offline-Executable SDN / QoS / DQN Project

## Project scope
This repository combines the paper-described Dynamic Network Classifier (DNC), QoS Network Monitor (QNM), DQS cost-minimizing Deep Q-Network, routing baselines, offline integration pipeline, and optional Ryu/OpenFlow/Mininet adapters.

**The offline demo runs without Ubuntu, Mininet, Open vSwitch, Ryu, a GPU, or a physical network.** Its generated traffic and QNM observations are synthetic. They are for software validation and reproducibility, not evidence of paper-level performance.

## Research alignment and known source limitations
The supplied 2024 paper describes:
- DNC inputs: `protocol, src_port, des_port, src_packets, src_bytes, des_packets, des_bytes`.
- Ten CoS IDs `phi_0..phi_9`; see `common/schema.py` for names and queue mapping.
- DT, RF, KNN, and a DNN meta-classifier called PAA. The paper describes training base classifiers, constructing a meta-dataset from their predictions, and training a DNN. This project implements leakage-resistant out-of-fold probability stacking followed by an MLP meta-classifier. This is a faithful interpretation of the described three steps, but the paper does not disclose every PAA implementation detail.
- RF max depth 10 / random state 15 and KNN k=3. C4.5 is not available in scikit-learn; entropy-based decision tree is used as a documented approximation.
- QNM path state: available bandwidth, delay, packet loss, dropped packets, and ten per-CoS queue speed-rate values.
- DQS Eq. (24): `w_BW*(1/BW_free) + w_D*D + w_PL*PL + w_DP*DP + w_r*r_phi`.
- Eq. (25) min-max normalization to [0,100], with constant-valued features mapped to the midpoint.
- DQN uses online/target Q networks, replay memory, epsilon exploration, and minimum-Q action selection (cost minimization).
- Ten OVS queues / WRR weights based on the bandwidth values in Table 4.

Paper Table 3 reference accuracies are DT 95.80%, RF 96.69%, KNN 97.14%, and PAA 99.29%. These are author-reported results, not results from this synthetic demo.\n\nThe source paper does **not** provide the selected numerical reward weights, exact normalization bounds for each metric, the complete raw DNC dataset, every DQN hyperparameter, or a precise byte threshold for mice/elephant flows. These are configurable assumptions and are identified in `PROJECT_STATUS.md` and `config/project_config.json`.

## Architecture
`traffic features -> DNC -> CoS ID -> QNM candidate path metrics -> DQS state/action -> controller adapter -> route/queue action`

Offline mode uses `QNMSimulator` and `SimulatedController`. Live mode uses `RyuCollector`, `RyuRESTController`, and the optional Ryu app. The simulation and live sources are kept explicitly separate.

## Requirements
- Python 3.10–3.12 recommended
- CPU is sufficient; 8 GB RAM is adequate for the small demo
- Dependencies in `requirements.txt`

## Install (Windows PowerShell)
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install torch --index-url https://download.pytorch.org/whl/cpu
py -m pip install -r requirements.txt
```

## Install (Ubuntu / WSL)
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
```

## Run the complete offline demo
From the repository root:
```bash
python run_demo.py
```
The quick demo uses the included DQS checkpoint (or trains a short 25×35 smoke model if no checkpoint exists). To run the paper's Table 6 training schedule (250×250), use `python -m dqs.train` after installation.\n\nUse `python run_demo.py --retrain-dqs` to explicitly retrain the short demo model.\n\nThis creates:
- `datasets/synthetic_dnc_flows.csv`
- DNC model files under `models/dnc/`
- DNC reports and confusion matrices under `results/dnc/`
- DQS checkpoint `models/dqs/dqs_agent.pt`
- DQS training history and curves under `results/dqs/`
- baseline comparisons and metric graphs under `results/evaluation/`
- DNC→QNM→DQS→simulated-controller decisions under `results/integration/`

## Run modules separately
```bash
python -m dnc.train --generate-synthetic
python -m dnc.evaluate --data datasets/synthetic_holdout_test.csv --model models/dnc/paa_dnn_meta.joblib
python -m dqs.train --episodes 250 --steps 250
python -m dqs.evaluate --model models/dqs/dqs_agent.pt --episodes 5 --steps 250
```

## Run tests
```bash
python -m unittest discover -s tests -v
```
The tests exercise dataset loading, DNC training/prediction, QNM metric calculations, Eq. 24 queue-class selection, DQN optimizer updates, checkpoint save/load, baseline selection, and the complete offline pipeline.

## Use a real DNC dataset
Place a CSV in `datasets/` containing all seven feature columns and integer `cos_id` labels 0–9. Set the path/target in `config/project_config.json`, then run:
```bash
python -m dnc.train --data datasets/your_real_dataset.csv
```
Do not use the synthetic fixture to claim replication accuracy. The original paper's 500,000+ flow dataset is not included in the supplied materials.

## DNC and CoS mapping
`common/schema.py` is the canonical contract:
- IDs 0–9 are the ten CoS classes in paper Table 4, including application examples, PHB, DSCP and bandwidth metadata. `scheduler/` converts CoS IDs to queue actions.
- Queue ID equals CoS ID.
- Seven features have a fixed order.
- `dnc.feature_extractor.classify_flow_size` labels mice/elephant using a configurable 100 KB default. This is an engineering default; the paper text available here does not define a threshold.

## QNM interface
Simulation:
```python
from qnm.simulator import QNMSimulator
candidates = QNMSimulator(seed=42, num_paths=4).sample_candidates(cos_id=1)
```
Live:
```python
from qnm.ryu_collector import RyuCollector
collector = RyuCollector("http://127.0.0.1:8080")
switches = collector.switches()
port_samples = collector.poll_port_metrics(dpid=1, capacity_mbps=10)
```

Poll multiple switches and save real counter deltas (requires the live Ryu REST API):
```bash
python -m qnm.live_poll --url http://127.0.0.1:8080 --interval 10 --count 10 --capacity-mbps 10
```

The paper's Section 4.2 states 5/10/8 ms intervals, while Table 5 lists 5/10/8 seconds; this project uses the Table 5 seconds as a practical default and records the discrepancy in config. Ryu REST port/flow/queue statistics are counters. `qnm.live_adapter.build_live_candidate` converts verified per-link metrics (including separately measured delay and loss) into the same path contract as simulation. Delay requires an active probe or calibrated topology/measurement source; this project does not fabricate delay from counters. Counter-derived loss/drop estimates require a verified port-counter interpretation. Queue stats are switch/vendor dependent.

The live poller defaults to the Table 5 monitoring interval of 10 seconds. The paper's Section 4.2 gives 5/10/8 milliseconds, while Table 5 gives 5/10/8 seconds; see `config/project_config.json` and confirm which version the supervisor expects.\n\n## DQS interfaces
- Candidate path row: `[available_bandwidth_mbps, delay_ms, packet_loss_pct, dropped_packets_pct, q0_rate_pct, ..., q9_rate_pct]`.
- One candidate corresponds to one action index; candidate ordering must remain stable for each observation.
- State is a flattened, padded candidate matrix plus a ten-element one-hot CoS context; the action mask marks available paths.
- Reward uses `r_phi`, the queue-rate feature for the flow's own CoS, not the mean of all queues.
- The Eq. 24 positive `r_phi` term is retained exactly; do not invert it without a separately labelled modified experiment.

## Live SDN integration (Member 1's Ubuntu/WSL network)
1. Install Mininet, Open vSwitch, Ryu, and `ofctl_rest` / topology support on Ubuntu/WSL.
2. Start the controller: `ryu-manager --observe-links ryu.app.ofctl_rest infrastructure/ryu/dqs_controller.py`.
3. Start the prepared topology: `sudo python3 infrastructure/mininet/cnnp_topology.py`.
4. Query `GET http://127.0.0.1:8080/dqs/topology` and verify DPIDs, link directions, and port numbers.
5. Enable/poll OpenFlow port, flow, and queue stats. Configure link capacities and measurement intervals from the real topology.
6. Supply delay probes (e.g. LLDP-derived link latency or controlled active probes) and verify packet-loss/drop formulas.
7. Agree metric units, candidate path enumeration, queue-rate semantics, CoS queue policy, and route match keys, source ingress handling, and destination host-facing output port with Member 1.
8. Send the live path candidates to `pack_candidates` / DQS agent; then call the controller adapter with a fully grounded route path.
9. Verify OpenFlow flow entries and queue actions with `ovs-ofctl -O OpenFlow13 dump-flows` and queue statistics.
10. Run repeated live experiments and save raw measurements separately from simulation outputs.

**Important:** The provided Ryu app and Mininet topology are prepared integration scaffolding, not live-tested here. The `RyuRESTController` requires `ipv4_src`, `ipv4_dst`, and destination switch `final_out_port` in each decision's `match` dictionary and converts Mininet labels such as `s1` to decimal DPID 1. It installs per-flow rules only when an explicit IP match is supplied. Validate DPID mapping, match fields, queue IDs and discovered directed links on Member 1's topology before enabling traffic forwarding.

## Model and result locations
- `models/dnc/*.joblib`: DT, RF, KNN and PAA-DNN bundle
- `models/dqs/dqs_agent.pt`: DQN checkpoint
- `results/dnc/`: reports, confusion matrices, comparison CSV
- `results/dqs/`: training CSV and curves
- `results/evaluation/`: per-step CSV, summary CSV, QoS comparison graphs
- `results/integration/`: end-to-end decisions and summary JSON

## Reproducibility
Use fixed seeds and retain `config/project_config.json`. Synthetic environment values are generated deterministically for a given seed. Training may vary slightly across PyTorch/sklearn versions.
