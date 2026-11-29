"""Offline DNC -> QNM -> DQS -> controller pipeline."""
import csv, json, uuid
from pathlib import Path
import numpy as np
from common.schema import FEATURES
from dnc.classifier import predict_flow
from dnc.feature_extractor import classify_flow_size
from qnm.simulator import QNMSimulator
from dqs.agent import DQSAgent
from dqs.environment import pack_candidates
from integration.interfaces import SimulatedController
from integration.adapters import make_decision

def run_pipeline(flow_rows,model_path="models/dnc/paa_dnn_meta.joblib",
                 dqs_model="models/dqs/dqs_agent.pt",out="results/integration"):
    Path(out).mkdir(parents=True,exist_ok=True)
    qnm=QNMSimulator(seed=321,num_paths=4); agent=DQSAgent(); agent.load(dqs_model)
    controller=SimulatedController(); records=[]
    for row in flow_rows:
        features={k:float(row[k]) for k in FEATURES}
        prediction=predict_flow(model_path,features); cos=int(prediction["cos_id"])
        flow_id=str(row.get("flow_id") or uuid.uuid4().hex[:12])
        candidates=qnm.sample_candidates(cos)
        state,mask=pack_candidates(candidates,cos)
        action=agent.select_action(state,mask,training=False)
        match={k:row[k] for k in ("ipv4_src","ipv4_dst","ip_proto","tcp_src","tcp_dst","udp_src","udp_dst") if k in row}
        decision=make_decision(flow_id,cos,candidates[action],action,"DQS",match=match)
        controller_result=controller.install_route(decision)
        records.append({"flow_id":flow_id,"cos_id":cos,"cos_name":prediction["cos_name"],
            "confidence":prediction["confidence"],"flow_type":classify_flow_size(features["src_bytes"],features["des_bytes"]),
            "path_id":decision.path_id,"nodes":"->".join(decision.nodes),"action_index":action,
            "queue_id":decision.queue_id,"controller_mode":controller_result["mode"],
            **decision.metrics})
    path=Path(out)/"decisions.csv"
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0])); w.writeheader(); w.writerows(records)
    (Path(out)/"summary.json").write_text(json.dumps({"mode":"offline_simulation","flows":len(records),
        "controller_decisions":len(controller.installed),"warning":"All QNM values are synthetic; controller actions are simulated."},indent=2))
    return records
