from common.schema import COS_ID_TO_NAME,COS_NAME_TO_ID,COS_METADATA,QUEUE_ID_BY_COS

def queue_for_cos(cos_id):
    cid=int(cos_id)
    if cid not in QUEUE_ID_BY_COS: raise ValueError("CoS ID must be 0..9")
    return QUEUE_ID_BY_COS[cid]

def cos_metadata(cos_id):
    cid=int(cos_id)
    if cid not in COS_METADATA: raise ValueError("CoS ID must be 0..9")
    return dict(COS_METADATA[cid])
