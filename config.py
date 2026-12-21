import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8-sig"))
DISPLAY_TZ = CFG["display_timezone"]
MACHINES = CFG["machines"]
STAGES = {m: int(v["stage"]) for m, v in MACHINES.items()}
ACTIVE_STATES = set(CFG["active_states"])
RUNNING_STATES = set(CFG["running_states"])
DISRUPTION_STATES = set(CFG["disruption_states"])
WAIT_STATES = set(CFG["wait_states"])
