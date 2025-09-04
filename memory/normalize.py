import re

NORMALIZE_MAP = {
    "helldiver": "Helldivers 2",
    "helldivers2": "Helldivers 2",
    "헬다이버": "Helldivers 2",
    "헬다이버2": "Helldivers 2",
    "헬다이버Ⅱ": "Helldivers 2",
    "helldiverⅱ": "Helldivers 2",
    "helldiver2": "Helldivers 2",
    "헬다이버스2": "Helldivers 2",
    "helldivers": "Helldivers 2"
}

def normalize_value(s: str) -> str:
    raw = str(s or "").strip()
    key = re.sub(r"[\s\-_]+", "", raw.lower())
    return NORMALIZE_MAP.get(key, raw)

def can_auto_save_relaxed(confidence: float, sensitivity: str, consent: bool, key: str) -> bool:
    """완화된 자동 저장 정책"""
    if consent is True:
        return True
    if sensitivity == "low" and confidence >= 0.60:
        return True
    if sensitivity == "medium" and confidence >= 0.75:
        return True
    return False