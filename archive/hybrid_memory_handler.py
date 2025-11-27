#!/usr/bin/env python3
"""
하이브리드 메모리 핸들러
확신도 기반 자동/수동 저장 + 사용자 확인 흐름
"""

import os
import re
import json
import time
from typing import Dict, Any, List, Optional, Tuple
from memory.memory_store import MemoryStore
from memory.normalize import normalize_value, can_auto_save_relaxed
from llm_analysis_bridge import analyze_conversation_llm, summarize_transcript

# 설정
CONFIDENCE_THRESHOLD = 0.8  # 확신도 임계값
ALLOWED_KEYS = {
    "user.name", "user.hometown", "user.age", "user.hobby", 
    "user.games.favorite", "user.joint_activities",
    "user.son.name", "user.son.hobby", "user.son.age",
    "user.son.joint_activities", "user.son.games.favorite",
    "user.preferences.topics",
    "project.name", "project.status", "environment.type"
}

# 메모리 저장소 인스턴스 (전역)
_memory_store = None

# 기본 Low 민감도 키 (자동 저장 허용)
DEFAULT_LOW_KEYS = {
    "user.name", "user.hometown", "user.hobby", 
    "user.son.name", "user.son.hobby", 
    "user.joint_activities", "user.son.joint_activities"
}

def get_memory_store(settings: Dict = None) -> MemoryStore:
    """메모리 저장소 싱글톤 인스턴스 반환 (격리 지원)"""
    import os
    global _memory_store
    if _memory_store is None:
        # 테스트 격리 지원
        if os.environ.get('AI_LEE_MEMORY_ROOT'):
            settings = settings or {}
            settings['memory_root'] = os.environ.get('AI_LEE_MEMORY_ROOT')
        _memory_store = MemoryStore(settings or {})
    return _memory_store

def hybrid_memory_handler(user_text: str, previous_context: str = "", mem: MemoryStore = None, settings: Dict = None) -> Optional[str]:
    """
    하이브리드 메모리 핸들러
    
    Args:
        user_text: 사용자 입력
        previous_context: 이전 대화 맥락
        mem: 메모리 저장소 인스턴스
        settings: 설정
    
    Returns:
        str: 응답 메시지 (None이면 처리 안함)
    """
    
    if not user_text or not user_text.strip():
        return None
        
    # 메모리 저장소 초기화
    if mem is None:
        mem = get_memory_store(settings)
    
    try:
        # 1. LLM을 통한 대화 분석
        analysis = analyze_conversation_llm(user_text, previous_context)
        
        intents = set(analysis.get("intents", []))
        facts = analysis.get("facts", [])
        recalls = analysis.get("recall_keys", [])
        deletes = analysis.get("delete_keys", [])
        notes = analysis.get("notes", "")
        
        # 결과 저장용
        stored = []
        pending = []
        recalled = []
        deleted = []
        summary_path = None
        
        # 2. 저장 처리 (확신도 기반)
        for fact in facts:
            key = fact.get("key", "")
            value = fact.get("value", "")
            confidence = float(fact.get("confidence", 0.0))
            sensitivity = fact.get("sensitivity", "low")
            consent = bool(fact.get("consent", False))
            
            # 허용된 키 필터링
            if key not in ALLOWED_KEYS or not value:
                continue
            
            # 값 정규화 적용 (verified_save 호출 전 항상 적용)
            value = normalize_value(value)
            
            # 민감도 완화 정책: 기본 low 키는 high로 과도하게 설정된 경우 low로 다운그레이드
            if key in DEFAULT_LOW_KEYS and sensitivity == "high":
                sensitivity = "low"
                mem.log_event("sensitivity_downgrade", f"key={key} high->low")
            
            # 저장 결정 로직 (완화된 정책)
            can_auto_save = can_auto_save_relaxed(confidence, sensitivity, consent, key)
            
            if can_auto_save:
                # 자동 저장 (verified_save만 사용)
                result = mem.verified_save(key, value)
                if result["ok"]:
                    stored.append((key, value, result["path"], confidence))
                    mem.log_event("auto_save", f"CALL_VERIFIED_SAVE key={key} value={value} conf={confidence:.2f}")
                else:
                    # 저장 실패시 보류로 이동
                    mem.log_event("failure", f"MEMORY_WRITE_FAIL key={key}")
                    pending.append({
                        "key": key, 
                        "value": value, 
                        "confidence": confidence,
                        "sensitivity": sensitivity,
                        "reason": "저장 실패"
                    })
            else:
                # 확인 필요 (보류)
                reason = _get_pending_reason(confidence, sensitivity, consent)
                mem.log_event("pending", f"PENDING key={key} value={value} conf={confidence:.2f} sens={sensitivity}")
                pending.append({
                    "key": key,
                    "value": value, 
                    "confidence": confidence,
                    "sensitivity": sensitivity,
                    "consent": consent,
                    "reason": reason
                })
        
        # 3. 조회 처리
        for key in recalls:
            if key in ALLOWED_KEYS:
                value = mem.recall(key)
                if value is not None:
                    recalled.append((key, value))
        
        # 4. 삭제 처리 강화 (evidence 누적/병합 + 이벤트 기록)
        delete_evidence = []
        for key in deletes:
            if key in ALLOWED_KEYS:
                result = mem.verified_delete(key)
                if result["ok"]:
                    deleted.append((key, result["key_existed"], result["path"]))
                    delete_evidence.append(f"[DELETE] kv: {key} (existed={result['key_existed']})")
                    mem.log_event("auto_delete", f"CALL_VERIFIED_DELETE key={key} existed={result['key_existed']}")
                    
                    # events에도 delete 이벤트 기록 (강화된 파이프라인)
                    mem.append_event({
                        "role": "delete",
                        "key": key,
                        "ts": time.time(),
                        "text": f"delete {key}",
                        "existed": result["key_existed"],
                        "evidence_path": result["path"]
                    })
                else:
                    delete_evidence.append(f"[DELETE] failed: {key} (reason: {result.get('error', 'unknown')})")
                    mem.log_event("failure", f"MEMORY_DELETE_FAIL key={key} error={result.get('error', 'unknown')}")
        
        # 5. 요약 처리
        if "summarize" in intents:
            try:
                transcript = mem.read_last_events(60)
                summary_text = summarize_transcript(transcript, max_tokens=700)
                summary_path = mem.save_summary_text("session_auto", summary_text)
                lines_count = len(transcript.split('\n'))
                mem.log_event("summary", f"SUMMARY path={summary_path} lines={lines_count}")
            except Exception as e:
                mem.log_event("failure", f"SUMMARY_FAIL: {e}")
                summary_path = f"요약 생성 실패: {e}"
        
        # 5. 응답 생성 (표준화된 딕트 형식)
        response_parts = []
        needs_chat = False
        
        # 저장 완료
        if stored:
            response_parts.append("### [SAVE] 저장 완료 (검증됨)")
            for key, value, path, conf in stored:
                response_parts.append(f"- {key} ← '{value}' (확신도: {conf:.2f})")
        
        # 확인 필요한 항목들
        if pending:
            response_parts.append("### [PENDING] 확인 필요한 항목")
            for item in pending:
                response_parts.append(
                    f"- {item['key']} ← '{item['value']}' "
                    f"(확신도: {item['confidence']:.2f}, {item['sensitivity']}, {item['reason']})"
                )
            response_parts.append("\n**'확인 [키이름]' 명령으로 저장 확정할 수 있습니다.**")
            
            # 보류 항목들을 임시 저장 (나중에 처리하기 위해)
            mem.log_event("pending", json.dumps({"pending_items": pending}, ensure_ascii=False))
        
        # 조회 결과
        if recalled:
            response_parts.append("### [RECALL] 조회 결과")
            for key, value in recalled:
                response_parts.append(f"- {key} → {value}")
            needs_chat = True  # 조회 후 대화 이어가기
        
        # 삭제 결과 (증거 통합)
        if deleted:
            response_parts.append("### [DELETE] 삭제 완료 (검증됨)")
            for key, existed, path in deleted:
                status = "삭제됨" if existed else "이미 없었음"
                response_parts.append(f"- {key} ← {status}")
            
            # 삭제 증거 블록 추가 (delete_evidence 병합)
            if delete_evidence:
                response_parts.append("\n[DELETE_EVIDENCE]")
                for evidence in delete_evidence:
                    response_parts.append(f"- {evidence}")
        
        # 요약 결과
        if summary_path:
            response_parts.append("### [SUMMARY] 요약")
            response_parts.append(f"- 저장된 경로: {summary_path}")
        
        # 응답이 있을 경우 표준화된 딕트 반환
        if response_parts:
            # 증거 블록 구성 (동적 경로 사용) - 모든 응답에 강제 포함
            evidence = {
                "kv": str(mem.kv_file_path()),
                "events": str(mem.events_file_path())
            }
            if summary_path and isinstance(summary_path, str) and not summary_path.startswith("요약 생성 실패"):
                evidence["summary"] = summary_path
            
            # EVIDENCE 블록을 응답 텍스트에도 추가 (강제)
            evidence_text = "\n\n[EVIDENCE]"
            for key, path in evidence.items():
                if os.path.exists(path):
                    evidence_text += f"\n- {key}: {path}"
                else:
                    evidence_text += f"\n- {key}: {path} [MISSING]"
            
            response_parts.append(evidence_text)
            
            # 메모리 처리 결과 + 대화 필요 여부 결정
            final_response = not needs_chat  # 조회가 있으면 대화 이어가기
            
            return {
                "say": "\n".join(response_parts),
                "evidence": evidence,
                "final": final_response,
                "needs_chat": needs_chat,
                "recalled": recalled,  # RECALL 주입을 위해 추가
                "chat_sys_hint": f"사용자 정보 처리: {len(stored)}개 저장, {len(pending)}개 보류, {len(recalled)}개 조회, {len(deleted)}개 삭제" if (stored or pending or recalled or deleted) else None
            }
        
        return None
        
    except Exception as e:
        print(f"[HybridMemoryHandler] 오류: {e}")
        return f"메모리 처리 중 오류가 발생했습니다: {str(e)}"

def _can_auto_save(confidence: float, sensitivity: str, consent: bool) -> bool:
    """자동 저장 가능 여부 판단 (기존 로직)"""
    # 민감정보는 반드시 명시적 동의 필요
    if sensitivity == "high":
        return consent
    
    # 비민감 정보는 확신도 기준
    return confidence >= CONFIDENCE_THRESHOLD

def _can_auto_save_relaxed(confidence: float, sensitivity: str, consent: bool, key: str) -> bool:
    """완화된 자동 저장 가능 여부 판단"""
    # 기본 low 키는 확신도>=0.8이고 sensitivity가 None 또는 low이면 자동 저장
    if key in DEFAULT_LOW_KEYS:
        if confidence >= 0.8 and sensitivity in {None, 'low'}:
            return True
    
    # 기존 로직 유지 (호환성)
    return _can_auto_save(confidence, sensitivity, consent)

def _get_pending_reason(confidence: float, sensitivity: str, consent: bool) -> str:
    """보류 이유 반환"""
    if sensitivity == "high" and not consent:
        return "민감정보-동의필요"
    elif confidence < CONFIDENCE_THRESHOLD:
        return f"확신도부족({confidence:.2f}<{CONFIDENCE_THRESHOLD})"
    else:
        return "기타"

def handle_confirmation_command(user_input: str, mem: MemoryStore = None) -> Optional[str]:
    """
    사용자 확인 명령 처리 ('확인 키이름' 형식)
    
    Args:
        user_input: 사용자 입력
        mem: 메모리 저장소
    
    Returns:
        str: 처리 결과 메시지
    """
    
    # 확인 명령 패턴 매칭
    confirm_match = re.search(r"확인\s+([a-zA-Z0-9\._]+)", user_input.strip())
    if not confirm_match:
        return None
    
    target_key = confirm_match.group(1)
    
    if mem is None:
        mem = get_memory_store()
    
    try:
        # 최근 pending 항목들에서 해당 키 찾기
        recent_events = mem.get_recent_events(5)
        pending_items = []
        
        for event in recent_events:
            if event.get("role") == "pending":
                try:
                    event_data = json.loads(event.get("text", "{}"))
                    if "pending_items" in event_data:
                        pending_items.extend(event_data["pending_items"])
                except json.JSONDecodeError:
                    continue
        
        # 해당 키의 아이템 찾기
        target_item = None
        for item in pending_items:
            if item.get("key") == target_key:
                target_item = item
                break
        
        if not target_item:
            return f"'{target_key}' 키에 대한 보류 항목을 찾을 수 없습니다."
        
        # 강제 저장 (confirmed=True) - 항상 verified_save만 사용
        result = mem.verified_save(target_key, target_item["value"])
        
        if result["ok"]:
            mem.log_event("confirmed_save", f"CALL_VERIFIED_SAVE key={target_key} value={target_item['value']} confirmed=true")
            return {
                "say": f"[OK] 확인 완료: {target_key} ← '{target_item['value']}' 저장했습니다.",
                "evidence": {
                    "kv": result['path'],
                    "events": str(mem.events_file_path())
                },
                "final": True,
                "needs_chat": False
            }
        else:
            mem.log_event("failure", f"MEMORY_WRITE_FAIL key={target_key} confirmed=true")
            return {
                "say": f"[ERROR] 저장 실패(검증 실패): {target_key} 저장 중 오류가 발생했습니다.",
                "evidence": None,
                "final": True,
                "needs_chat": False
            }
            
    except Exception as e:
        return f"확인 처리 중 오류: {str(e)}"

def get_pending_items_summary(mem: MemoryStore = None) -> str:
    """보류 중인 항목들의 요약 반환"""
    
    if mem is None:
        mem = get_memory_store()
    
    try:
        recent_events = mem.get_recent_events(10)
        pending_count = 0
        latest_pending = []
        
        for event in recent_events:
            if event.get("role") == "pending":
                try:
                    event_data = json.loads(event.get("text", "{}"))
                    if "pending_items" in event_data:
                        items = event_data["pending_items"]
                        pending_count += len(items)
                        latest_pending.extend(items[-3:])  # 최근 3개만
                except json.JSONDecodeError:
                    continue
        
        if pending_count == 0:
            return "보류 중인 항목이 없습니다."
        
        summary_parts = [f"보류 중인 항목 {pending_count}개"]
        for item in latest_pending[:5]:  # 최대 5개만 표시
            summary_parts.append(f"- {item['key']}: {item['value']} ({item['reason']})")
        
        if pending_count > 5:
            summary_parts.append(f"... 외 {pending_count - 5}개 더")
        
        return "\n".join(summary_parts)
        
    except Exception as e:
        return f"보류 항목 조회 실패: {e}"

# 테스트 함수
def test_hybrid_handler():
    """하이브리드 핸들러 테스트"""
    print("=== 하이브리드 메모리 핸들러 테스트 ===")
    
    # 테스트 설정
    test_settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": list(ALLOWED_KEYS),
            "scope": "local-only"
        }
    }
    
    mem = get_memory_store(test_settings)
    
    test_cases = [
        "내 이름은 김철수야",  # 고확신 자동저장
        "우리 아들은 완도에서 태어났을 거야",  # 저확신 확인필요
        "내 취미는 독서인 것 같아",  # 저확신
        "내 이름 뭐야?",  # 조회
        "대화를 요약해줘"  # 요약
    ]
    
    for i, test_input in enumerate(test_cases, 1):
        print(f"\n{i}. 테스트: {test_input}")
        try:
            result = hybrid_memory_handler(test_input, "", mem, test_settings)
            if result:
                print("결과:")
                print(result)
            else:
                print("처리되지 않음")
        except Exception as e:
            print(f"오류: {e}")
    
    # 확인 명령 테스트
    print(f"\n6. 확인 명령 테스트: 확인 user.son.name")
    confirm_result = handle_confirmation_command("확인 user.son.name", mem)
    if confirm_result:
        print("확인 결과:")
        print(confirm_result)
    
    # 보류 항목 요약
    print(f"\n7. 보류 항목 요약:")
    pending_summary = get_pending_items_summary(mem)
    print(pending_summary)

if __name__ == "__main__":
    test_hybrid_handler()