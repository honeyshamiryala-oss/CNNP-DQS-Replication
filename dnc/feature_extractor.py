"""Paper-defined seven flow-statistic inputs and configurable mice/elephant tag."""
from common.schema import FEATURES

def extract_features(flow):
    """Extract canonical seven features from a mapping or object with attributes."""
    if isinstance(flow, dict):
        missing = [k for k in FEATURES if k not in flow]
        if missing:
            raise ValueError(f"Flow is missing required DNC features: {missing}")
        return {k: float(flow[k]) for k in FEATURES}
    missing = [k for k in FEATURES if not hasattr(flow, k)]
    if missing:
        raise ValueError(f"Flow object is missing required DNC features: {missing}")
    return {k: float(getattr(flow, k)) for k in FEATURES}

def classify_flow_size(src_bytes, dst_bytes, threshold_bytes=100_000):
    """Mice/elephant tag; threshold is a configurable engineering convention.

    The paper discusses mice/elephant flows but does not state a byte threshold
    in the inspected text. This helper therefore does not claim a paper-defined
    cutoff.
    """
    total = float(src_bytes) + float(dst_bytes)
    return "elephant" if total >= float(threshold_bytes) else "mice"
