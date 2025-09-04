# memory/normalize.py
"""
정규화 및 카테고리 매핑 모듈
"""
import re
from typing import Dict, Tuple, Optional

# 게임 정규화 맵
GAME_NORMALIZATION = {
    # 협동 슈터
    "헬다이버2": "Helldivers 2",
    "헬다이버 2": "Helldivers 2", 
    "helldivers2": "Helldivers 2",
    "helldivers 2": "Helldivers 2",
    "헬다이버스2": "Helldivers 2",
    "helldiver": "Helldivers 2",
    "helldivers": "Helldivers 2",
    "헬다이버": "Helldivers 2",
    "헬다이버Ⅱ": "Helldivers 2",
    "helldiverⅱ": "Helldivers 2",
    "helldiver2": "Helldivers 2",
    "레프트4데드2": "Left 4 Dead 2",
    "left4dead2": "Left 4 Dead 2",
    "l4d2": "Left 4 Dead 2",
    
    # 팀 슈터
    "오버워치2": "Overwatch 2", 
    "overwatch2": "Overwatch 2",
    "발로란트": "Valorant",
    "valorant": "Valorant",
    
    # RPG
    "엘든링": "Elden Ring",
    "elden ring": "Elden Ring",
    "디아블로4": "Diablo 4",
    "diablo4": "Diablo 4",
    
    # 일반 변형
    "마인크래프트": "Minecraft",
    "minecraft": "Minecraft",
    "마크": "Minecraft"
}

# 기존 호환성
NORMALIZE_MAP = GAME_NORMALIZATION

# 카테고리 매핑
CATEGORY_MAP = {
    # 게임 장르
    "Helldivers 2": "협동 슈터",
    "Left 4 Dead 2": "협동 슈터",
    "Overwatch 2": "팀 슈터", 
    "Valorant": "팀 슈터",
    "Elden Ring": "액션 RPG",
    "Diablo 4": "액션 RPG",
    "Minecraft": "샌드박스",
    
    # 음식/취향
    "매운맛": "매운맛",
    "단맛": "단맛",
    "짠맛": "짠맛",
    "한식": "한식",
    "중식": "중식",
    "양식": "양식",
    
    # 활동
    "독서": "독서",
    "코딩": "코딩", 
    "프로그래밍": "코딩",
    "개발": "코딩",
    "운동": "운동",
    "축구": "운동",
    "농구": "운동"
}

# 민감도 분류
SENSITIVITY_MAP = {
    # 높음: 개인식별정보
    "name": "high",
    "전화번호": "high", 
    "phone": "high",
    "주소": "high",
    "address": "high",
    "생년월일": "high",
    "birthday": "high",
    
    # 중간: 위치/관계
    "hometown": "medium",
    "고향": "medium", 
    "직장": "medium",
    "company": "medium",
    "학교": "medium", 
    "school": "medium",
    
    # 낮음: 취향/활동
    "hobby": "low",
    "취미": "low",
    "좋아하는": "low",
    "favorite": "low",
    "활동": "low",
    "activity": "low"
}

def normalize_value(s: str, key: str = "") -> Tuple[str, Optional[str]]:
    """
    값 정규화 (기존 함수 호환 + 확장)
    
    Args:
        s: 원본 값
        key: 키 (컨텍스트)
        
    Returns:
        정규화된 값 (단일) 또는 (정규화된 값, 카테고리) 튜플
    """
    if not s:
        return (s, None) if key else s
    
    # 공백 정리
    raw = str(s).strip()
    norm_key = re.sub(r"[\s\-_]+", "", raw.lower())
    
    # 게임 정규화
    norm_value = GAME_NORMALIZATION.get(norm_key, raw)
    
    # 키가 제공되면 카테고리도 반환
    if key:
        category = CATEGORY_MAP.get(norm_value)
        
        # 키 기반 카테고리 추론
        if not category:
            if "hobby" in key.lower() or "취미" in key.lower():
                if any(game in norm_value for game in ["슈터", "게임", "FPS"]):
                    category = "게임"
                elif any(sport in norm_value for sport in ["축구", "농구", "운동"]):
                    category = "운동"
                elif any(activity in norm_value for activity in ["독서", "코딩", "프로그래밍"]):
                    category = norm_value
        
        return norm_value, category
    else:
        # 기존 호환성
        return norm_value

def get_sensitivity(key: str, value: str) -> str:
    """민감도 판정"""
    key_lower = key.lower()
    
    # 키 기반 민감도 (정확 매칭 우선)
    if "name" in key_lower or ".name" in key_lower:
        return "high"
    if "phone" in key_lower or "전화" in key_lower:
        return "high"
        
    # 일반 키워드 매칭
    for sensitive_word, level in SENSITIVITY_MAP.items():
        if sensitive_word in key_lower:
            return level
    
    # 값 기반 민감도 (개인식별 패턴)
    if re.match(r'^01\d-\d{4}-\d{4}$', value):  # 전화번호
        return "high"
    if re.match(r'^\d{4}-\d{2}-\d{2}$', value):  # 생년월일
        return "high"
    if len(value) > 20 and any(word in value for word in ["구", "동", "아파트"]):  # 주소
        return "high"
    
    # 기본값
    return "low"

def categorize_preference(norm_value: str, category: str = None) -> Dict[str, float]:
    """선호도 카테고리 점수 반환"""
    result = {}
    
    if category:
        result[category] = 1.0
    
    # 게임 장르 세분화
    if norm_value in ["Helldivers 2", "Left 4 Dead 2"]:
        result["협동 슈터"] = 1.0
    elif norm_value in ["Overwatch 2", "Valorant"]:
        result["팀 슈터"] = 1.0
    elif norm_value in ["Elden Ring", "Diablo 4"]:
        result["액션 RPG"] = 1.0
    
    return result

def extract_entity_from_key(key: str) -> str:
    """키에서 엔티티 추출"""
    if key.startswith("user.son."):
        return "user.son"
    elif key.startswith("user."):
        return "user"
    else:
        return "system"

def can_auto_save_relaxed(confidence: float, sensitivity: str, consent: bool, key: str) -> bool:
    """완화된 자동 저장 정책"""
    if consent is True:
        return True
    if sensitivity == "low" and confidence >= 0.60:
        return True
    if sensitivity == "medium" and confidence >= 0.75:
        return True
    return False