import os
from pathlib import Path

MEM_ROOT = Path(os.getenv("MEM_ROOT", "./memory")).resolve()
MEM_ROOT.mkdir(parents=True, exist_ok=True)

def p(*parts) -> str:
    return (MEM_ROOT / Path(*parts)).as_posix()

KV_PATH     = p("kv.json")        # SSOT: 여기로 고정
EVENTS_PATH = p("events.jsonl")
NOTES_PATH  = p("notes.jsonl")