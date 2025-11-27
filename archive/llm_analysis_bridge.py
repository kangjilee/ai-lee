#!/usr/bin/env python3
"""
확신도 기반 LLM 대화 분석 브리지
기존 llm_bridge.py를 확장하여 대화 분석 및 확신도 판정 기능 추가
"""

import json
import re
from typing import List, Dict, Any, Optional
from llm_bridge import lm_chat

# 허용된 저장 키 목록 (보안)
ALLOWED_KEYS = {
    "user.name", "user.hometown", "user.age", "user.hobby", 
    "user.games.favorite", "user.joint_activities",
    "user.son.name", "user.son.hobby", "user.son.age",
    "user.son.joint_activities", "user.son.games.favorite",
    "user.preferences.topics",
    "project.name", "project.status", "environment.type"
}

# 분석용 시스템 프롬프트 (prompts/analysis_system.txt 로드)
def _load_analysis_prompt() -> str:
    """분석 시스템 프롬프트 로드"""
    try:
        with open("prompts/analysis_system.txt", "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        # 폴백 프롬프트
        return """당신은 대화를 분석하여 저장할 정보를 추출하는 전문가입니다.

규칙:
1. 사용자 대화에서 개인정보나 중요 정보를 추출하여 JSON으로 반환
2. facts 배열의 각 항목에는 반드시 "confidence" (0.0~1.0)를 포함
3. confidence는 추출 판단에 대한 확신도 (1.0=매우 확신, 0.0=불확실)
4. sensitivity는 "low" 또는 "high" (개인정보 민감도)
5. consent는 명시적 동의 여부 (true/false)
6. 문맥 추론 허용: 직전/이전 대화에 '고향'이 있고 이번 턴이 "완도"면 user.hometown=완도 제안
7. 민감정보(high): 동의 없으면 consent=false로만 제안(자동 저장 금지)
8. 비민감정보(low): 모델 확신도(confidence) 제공

허용된 키: user.name, user.hometown, user.age, user.hobby, user.games.favorite, user.joint_activities, user.son.name, user.son.hobby, user.son.age, user.son.joint_activities, user.son.games.favorite, user.preferences.topics, project.name, project.status, environment.type

응답 형식 (반드시 JSON만 출력, 다른 텍스트 금지):
{
  "intents": ["store", "recall", "summarize"],
  "facts": [
    {
      "key": "user.name",
      "value": "홍길동", 
      "confidence": 0.95,
      "sensitivity": "high",
      "consent": false
    }
  ],
  "recall_keys": ["user.name", "user.age"],
  "notes": "분석 노트"
}"""

ANALYSIS_SYSTEM_PROMPT = _load_analysis_prompt()

def analyze_conversation_llm(user_input: str, previous_context: str = "") -> Dict[str, Any]:
    """
    LLM을 통한 고도화된 대화 분석
    
    Args:
        user_input: 사용자 입력
        previous_context: 이전 대화 맥락
    
    Returns:
        Dict: 분석 결과 (intents, facts with confidence, recall_keys, notes)
    """
    
    # 입력 검증
    if not user_input or not user_input.strip():
        return {"intents": [], "facts": [], "recall_keys": [], "notes": ""}
    
    # 분석 프롬프트 구성
    messages = [
        {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
        {"role": "user", "content": f"""
다음 대화를 분석해주세요:

사용자 입력: "{user_input}"

이전 맥락: {previous_context[:500] if previous_context else "없음"}

위 대화에서 저장할 정보, 조회할 정보, 의도를 분석하여 JSON으로 응답해주세요.
"""}
    ]
    
    try:
        # LLM 호출
        response = lm_chat(messages, temperature=0.2, max_tokens=1024, is_chat=False)
        
        # JSON 추출 및 파싱
        analysis = _extract_and_parse_json(response)
        
        # 보안 검증
        analysis = _validate_analysis(analysis)
        
        return analysis
        
    except Exception as e:
        print(f"[AnalysisLLM] 분석 실패: {e}")
        return {
            "intents": [],
            "facts": [],
            "recall_keys": [],
            "notes": f"분석 오류: {str(e)}"
        }

def _extract_and_parse_json(response: str) -> Dict[str, Any]:
    """LLM 응답에서 JSON 추출 및 파싱"""
    
    # JSON 블록 추출 시도
    json_match = re.search(r'```json\s*(\{.*?\})\s*```', response, re.DOTALL)
    if json_match:
        json_str = json_match.group(1)
    else:
        # 첫 번째 { 부터 마지막 } 까지 추출
        start = response.find('{')
        end = response.rfind('}')
        if start != -1 and end != -1 and end > start:
            json_str = response[start:end+1]
        else:
            raise ValueError("JSON 형식을 찾을 수 없음")
    
    # JSON 파싱
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 파싱 실패: {e}")

def _validate_analysis(analysis: Dict[str, Any]) -> Dict[str, Any]:
    """분석 결과 검증 및 보안 필터링 (delete_keys 절대 drop 방지)"""
    
    # 허용된 필드 화이트리스트 (delete_keys 포함)
    ALLOWED = {"intents", "facts", "delete_keys", "sensitivity", "confidence", "notes", "recall_keys"}
    
    # 기본 구조 보장 - delete_keys 절대 누락 방지
    validated = {}
    for k, v in analysis.items():
        if k in ALLOWED:
            validated[k] = v
    
    # 필수 필드 기본값 설정
    validated.setdefault("intents", [])
    validated.setdefault("facts", [])
    validated.setdefault("recall_keys", [])
    validated.setdefault("delete_keys", [])  # 절대 drop 되지 않도록 보장
    validated.setdefault("notes", "")
    
    # facts 검증
    validated_facts = []
    for fact in validated.get("facts", []):
        if not isinstance(fact, dict):
            continue
            
        key = fact.get("key", "")
        value = fact.get("value", "")
        
        # 허용된 키만 통과
        if key in ALLOWED_KEYS and value:
            validated_fact = {
                "key": key,
                "value": str(value),
                "confidence": float(fact.get("confidence", 0.0)),
                "sensitivity": fact.get("sensitivity", "low"),
                "consent": bool(fact.get("consent", False))
            }
            
            # confidence 범위 검증
            if not (0.0 <= validated_fact["confidence"] <= 1.0):
                validated_fact["confidence"] = 0.5
                
            # sensitivity 검증
            if validated_fact["sensitivity"] not in ["low", "high"]:
                validated_fact["sensitivity"] = "low"
                
            validated_facts.append(validated_fact)
    
    validated["facts"] = validated_facts
    
    # recall_keys 필터링 (허용된 키만)
    validated["recall_keys"] = [k for k in validated.get("recall_keys", []) if k in ALLOWED_KEYS]
    
    # delete_keys 필터링 (허용된 키만, 절대 drop 안함)
    validated["delete_keys"] = [k for k in validated.get("delete_keys", []) if k in ALLOWED_KEYS]
    
    return validated

def extract_confidence_stats(analysis: Dict[str, Any]) -> Dict[str, Any]:
    """분석 결과에서 확신도 통계 추출"""
    
    facts = analysis.get("facts", [])
    if not facts:
        return {"count": 0, "avg_confidence": 0.0, "high_confidence": 0, "low_confidence": 0}
    
    confidences = [f["confidence"] for f in facts]
    avg_confidence = sum(confidences) / len(confidences)
    high_confidence = sum(1 for c in confidences if c >= 0.8)
    low_confidence = sum(1 for c in confidences if c < 0.5)
    
    return {
        "count": len(facts),
        "avg_confidence": round(avg_confidence, 2),
        "high_confidence": high_confidence,
        "low_confidence": low_confidence,
        "threshold_080_count": high_confidence
    }

def summarize_transcript(transcript: str, max_tokens: int = 700) -> str:
    """대화 기록 요약 생성 - 핵심 불릿5·사실5·다음 액션3 형식"""
    
    if not transcript or not transcript.strip():
        return "요약할 내용이 없습니다."
    
    messages = [
        {"role": "system", "content": """
당신은 대화 기록을 구조화된 형식으로 요약하는 전문가입니다.

요약 형식:
## 핵심 내용 (5개 이하)
- 핵심 포인트 1
- 핵심 포인트 2
...

## 확인된 사실 (5개 이하) 
- 사실 1
- 사실 2
...

## 다음 액션 (3개 이하)
- 액션 1
- 액션 2
...

규칙:
- 한국어로 자연스럽게 작성
- 불필요한 인사말이나 부연설명 제거
- 중요한 정보는 누락하지 않음
- 간결하고 구체적으로 작성
"""},
        {"role": "user", "content": f"다음 대화 기록을 위 형식으로 요약해주세요:\n\n{transcript[:2000]}"}
    ]
    
    try:
        summary = lm_chat(messages, temperature=0.3, max_tokens=max_tokens, is_chat=False)
        return summary.strip()
    except Exception as e:
        return f"요약 생성 실패: {str(e)}"

# 테스트 함수
def test_analysis_system():
    """분석 시스템 테스트"""
    print("=== 확신도 기반 분석 시스템 테스트 ===")
    
    test_cases = [
        "내 이름은 김철수야",
        "우리 아들 완도에서 태어났어", 
        "내 취미는 독서인 것 같아",
        "내 이름 뭐야?",
        "대화를 요약해줘"
    ]
    
    for i, test_input in enumerate(test_cases, 1):
        print(f"\n{i}. 테스트: {test_input}")
        try:
            result = analyze_conversation_llm(test_input)
            print(f"   의도: {result['intents']}")
            
            if result['facts']:
                for fact in result['facts']:
                    print(f"   추출: {fact['key']} = {fact['value']} (확신도: {fact['confidence']}, 민감도: {fact['sensitivity']})")
            
            if result['recall_keys']:
                print(f"   조회: {result['recall_keys']}")
                
            stats = extract_confidence_stats(result)
            print(f"   통계: 총 {stats['count']}개, 평균 확신도 {stats['avg_confidence']}, 고확신 {stats['high_confidence']}개")
                
        except Exception as e:
            print(f"   오류: {e}")

if __name__ == "__main__":
    test_analysis_system()