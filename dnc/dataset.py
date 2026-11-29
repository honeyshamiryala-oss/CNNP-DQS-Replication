from pathlib import Path
import pandas as pd
from common.schema import FEATURES, COS_NAMES

def load_dataset(path, target_column="cos_id"):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"DNC dataset not found: {p}")
    df = pd.read_csv(p)
    required = list(FEATURES) + [target_column]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset missing columns {missing}; found {list(df.columns)}")
    if df.empty:
        raise ValueError("DNC dataset is empty")
    return df

def validate_dataset(df, target_column="cos_id"):
    required = list(FEATURES) + [target_column]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset missing columns: {missing}")
    if df[target_column].isna().any():
        raise ValueError("Target column contains missing labels")
    numeric = df[list(FEATURES)].apply(pd.to_numeric, errors="coerce")
    if numeric.isna().all(axis=None):
        raise ValueError("All feature values are missing/non-numeric")
    return True

def generate_synthetic_dataset(path="datasets/synthetic_dnc_flows.csv", rows_per_class=120, seed=42):
    """Create labelled synthetic flows for software testing, never paper data."""
    import numpy as np
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    # Representative service/application port/protocol patterns; distributions
    # are illustrative and are not the unavailable SJTU production dataset.
    protocol = [1,17,6,17,6,6,6,6,17,0]
    ports = [123,5060,443,53,3478,22,443,25,6881,0]
    rows = []
    for cid in range(10):
        for _ in range(rows_per_class):
            src_port = int(np.clip(rng.normal(ports[cid], max(2, ports[cid]*0.05)), 0, 65535))
            dst_port = int(np.clip(rng.normal(ports[cid], max(2, ports[cid]*0.05)), 0, 65535))
            sp = int(max(1, rng.lognormal(2.4 + cid*0.12, 0.55)))
            dp = int(max(1, sp*rng.uniform(0.35, 1.2)))
            sb = int(max(sp*64, sp*rng.uniform(90, 1100)))
            db = int(max(dp*64, dp*rng.uniform(90, 1100)))
            # Add overlap/noise so this is not a trivially separable label table.
            rows.append([protocol[cid], src_port, dst_port, sp, sb, dp, db, cid])
    df = pd.DataFrame(rows, columns=list(FEATURES)+["cos_id"])
    df = df.sample(frac=1, random_state=seed).reset_index(drop=True)
    df["flow_type"] = df.apply(lambda r: "elephant" if r.src_bytes+r.des_bytes >= 100000 else "mice", axis=1)
    df.to_csv(p, index=False)
    return df
