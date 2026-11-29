"""Build the class-to-OVS queue and DSCP action contract."""
from scheduler.cos_mapping import queue_for_cos,cos_metadata

def build_queue_action(cos_id):
    meta=cos_metadata(cos_id)
    return {"cos_id":int(cos_id),"queue_id":queue_for_cos(cos_id),
            "dscp":meta["dscp"],"phb":meta["phb"],
            "minimum_bandwidth_kbps":meta["bandwidth_kbps"]}
