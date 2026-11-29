# Project Status and Reproduction Limits

## Implemented and locally tested
- Canonical feature schema: seven paper-listed traffic statistics.
- Ten CoS names and IDs from paper Table 4; queue ID equals CoS ID.
- Dataset loader/validator and deterministic synthetic dataset generator.
- DT, RF, KNN and DNN meta-classifier using out-of-fold base-model probability stacking.
- DNC model serialization, inference, classification reports, confusion matrices and comparison CSV.
- Mice/elephant tagging helper with a configurable threshold (not paper-defined).
- QNM simulator, port-counter delta rates, available bandwidth/utilization, path delay/loss/drop aggregation, per-CoS queue rate path minima, Eq. 25 normalization helper.
- Optional Ryu REST client and polling CLI for switch, port, flow and queue statistics; queue counter deltas can be converted to queue Mbps and percentage of port rate. Live path adapter consumes separately measured delay/loss.
- DQN online/target networks, replay memory, epsilon-greedy selection, action masking, optimizer, target sync, checkpoint save/load. State includes a CoS one-hot context so the class-specific r_phi reward is observable. Included checkpoint was trained for 25 episodes × 250 steps; the complete 250 × 250 schedule is configurable but was not run to completion in this build session.
- Eq. 24 cost structure and Eq. 25 normalization, with queue rate indexed by the classified flow's CoS.
- Shortest-path, static-route and non-learning QoS-aware baselines.
- Offline DNC→QNM→DQS→simulated-controller pipeline. Evaluation uses common per-step candidate snapshots for fair policy comparison; selected routes do not feed back into future synthetic link loads.
- Experiment CSVs, training curves and metric comparison plots.
- Optional Ryu OpenFlow 1.3 route-installation app, topology discovery handlers, stats event handlers, Mininet topology and OVS queue setup example.

## Not included / not claimed
- The original paper's production DNC dataset (>500,000 flows from 176 applications) was not provided. Synthetic dataset results are software-test results only.
- The offline path environment does not model route-choice feedback into subsequent link load; this is a controlled candidate-snapshot simulator, not a packet-level network simulator.
- The paper's exact reward weights are not specified in the accessible text. Default weights 0.2 each are configurable assumptions.
- Exact metric min/max bounds used by the paper are not published in the accessible text. Defaults in config are provisional.
- Reward weights and per-metric normalization bounds are not numerically selected in the paper text; their defaults are explicit configurable assumptions.
- The paper's exact PAA implementation details and DNN layer widths/optimizer are not fully specified. This implementation follows the stated three-stage stacking process, but cannot claim bit-for-bit PAA reproduction.
- The paper discusses mice and elephant flows but the inspected text does not state a numeric threshold; default 100 KB is configurable and illustrative.
- The paper's full deployment topology, controller version specifics, and exact flow match/install procedure require confirmation against Member 1's live network.
- The paper's reported delay/processing improvements are not reproduced or asserted by this offline simulator.

## Paper deviations / interpretations
- C4.5 is approximated by scikit-learn entropy DecisionTreeClassifier; the library does not implement C4.5 exactly.
- PAA uses out-of-fold probability stacking and sklearn MLPClassifier as the DNN meta-model to avoid training leakage.
- DQN uses the paper's selected one-hidden-layer, 50-neuron network and Table 6 hyperparameters.
- The paper's Eq. 24 is implemented literally as a cost minimized by min-Q action selection. Metric inputs are normalized to [0,100] according to Eq. 25. `1/BW_free` uses epsilon protection when normalized bandwidth is zero.
- Queue speed term is `r_phi` for the flow's own CoS and is added positively, exactly as Eq. 24 is typeset. This can seem counterintuitive if interpreted as service throughput; paper's notation/description is retained pending clarification rather than silently inverted.
- QNM path aggregation follows the paper's descriptions: available bandwidth = bottleneck/minimum remaining bandwidth; delay = sum; path loss/drop are composed over links; queue speed rate is minimum across path edges. Port counter interpretation must be verified against actual OVS stats.
- Live monitoring does not infer delay or end-to-end packet loss from port counters; delay/loss require LLDP/active probing. Paper interval discrepancy: Section 4.2 says 5/10/8 ms, Table 5 says 5/10/8 sec; config defaults to Table 5 seconds and leaves this for supervisor confirmation.
- Offline candidate path limit defaults to four, an integration-size assumption. Increase `max_candidate_paths` and model dimensions if the topology returns more candidate paths.

## Remaining live integration tasks (Member 1)
1. Confirm real switch DPIDs, directed link/port mappings, capacities, and candidate path enumeration.
2. Confirm exact QNM fields, units, sampling interval, drop counter interpretation, and queue-stat support on OVS.
3. Implement/validate active delay measurement and end-to-end packet-loss measurement.
4. Configure all ten OVS queues and verify actual WRR/HTB semantics and rate allocation.
5. Agree DNC model artifact, feature extraction source, CoS IDs and mice/elephant threshold.
6. Wire live QNM candidate-path metrics to DQS state packing, preserving candidate ordering.
7. Confirm controller route payload match fields (source/destination IP, protocol/ports), destination switch host-facing `final_out_port`, and ingress-port policy; validate install/update/delete rules safely.
8. Validate queue action IDs and output ports on every switch.
9. Run live traffic generation, baseline comparisons, repeated trials, and export raw data.
10. Compare live measurements against paper methodology; only then discuss any reproduction of reported gains.

## Test coverage and environment boundary
- Build verification: Python compileall passed; 8 automated unit/integration tests passed. See `TEST_RESULTS.md` for exact runs and synthetic-only sample results.
- DQS validation checkpoint: 25 episodes × 250 steps executed; full Table 6 250 × 250 schedule remains a local run task.
The offline tests exercise all software paths that do not require external SDN services. Ryu imports, OpenFlow switch replies, Mininet topology execution, OVS queue creation, and live packet measurements cannot be executed in this Windows/container build environment; these are explicitly reserved for Member 1's Ubuntu/WSL network.
