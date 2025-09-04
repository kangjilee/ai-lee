import os
from pathlib import Path

# Use the same env var that MemoryStore respects
MEM_ROOT = Path(os.getenv("AI_LEE_MEMORY_ROOT", "./memory")).resolve()
MEM_ROOT.mkdir(parents=True, exist_ok=True)

def p(*parts) -> str:
    return (MEM_ROOT / Path(*parts)).as_posix()

KV_PATH     = p("kv.json")        # SSOT: 여기로 고정
EVENTS_PATH = p("events.jsonl")
NOTES_PATH  = p("notes.jsonl")