from common.schema import RoutingDecision, QUEUE_ID_BY_COS

def make_decision(flow_id,cos_id,candidate,action_index,policy,source="simulation",match=None):
    return RoutingDecision(flow_id=str(flow_id),cos_id=int(cos_id),path_id=candidate.path_id,
        nodes=tuple(candidate.nodes),action_index=int(action_index),queue_id=QUEUE_ID_BY_COS[int(cos_id)],
        policy=policy,source=source,metrics=candidate.metrics.to_dict(),match=dict(match or {}))

def to_dpid(node):
    """Convert common Mininet labels (s1) or decimal DPID strings to integer DPID."""
    if isinstance(node,int): return node
    value=str(node).strip()
    if value.startswith("s") and value[1:].isdigit(): return int(value[1:])
    try: return int(value,0)
    except ValueError: return int(value,16)
