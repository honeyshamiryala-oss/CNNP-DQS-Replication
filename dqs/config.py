"""DQS training defaults; tuneable assumptions are not all specified in the paper."""
import json
from pathlib import Path
with open(Path(__file__).resolve().parents[1]/"config"/"project_config.json",encoding="utf-8") as f:
    _cfg=json.load(f)["dqs"]
DQS_CONFIG=_cfg
MAX_PATHS=int(_cfg["max_candidate_paths"])
QUEUE_COUNT=int(_cfg["queue_count"])
PATH_FEATURES=4+QUEUE_COUNT
STATE_SIZE=MAX_PATHS*PATH_FEATURES+QUEUE_COUNT
NUM_ACTIONS=MAX_PATHS
GAMMA=float(_cfg["gamma"]); LEARNING_RATE=float(_cfg["learning_rate"])
EPSILON_MAX=float(_cfg["epsilon_max"]); EPSILON_MIN=float(_cfg["epsilon_min"])
EPSILON_DECAY=float(_cfg["epsilon_decay_per_update"])
REPLAY_CAPACITY=int(_cfg["replay_capacity"]); REPLAY_WARMUP=int(_cfg["replay_warmup"])
BATCH_SIZE=int(_cfg["batch_size"]); TARGET_UPDATE=int(_cfg["target_update_frequency"])
HIDDEN=int(_cfg["hidden_neurons"])
MODEL_PATH="models/dqs/dqs_agent.pt"
