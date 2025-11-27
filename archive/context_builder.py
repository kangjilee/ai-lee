#!/usr/bin/env python3
"""
컨텍스트 빌더 - 유치원식 회상 탈출을 위한 고급 컨텍스트 구성
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from memory.memory_store import MemoryStore

try:
    from config.paths import KV_PATH, EVENTS_PATH
except ImportError:
    KV_PATH = "memory/kv.json"
    EVENTS_PATH = "memory/events.jsonl"

# 요약 및 스냅샷 파일 경로
ROLLING_SUMMARY_PATH = "memory/rolling_summary.json"
SNAPSHOT_PATH = "memory/profile_snapshot.json"

def _load_json(path):
    """JSON 파일 로드"""
    try:
        with open(path, "r", encoding="utf-8") as f: 
            return json.load(f)
    except: 
        return {}

def _load_events(n=50) -> List[dict]:
    """최근 이벤트 로드"""
    out = []
    try:
        with open(EVENTS_PATH, "r", encoding="utf-8") as f:
            for line in f.readlines()[-n:]:
                if line.strip():
                    out.append(json.loads(line))
    except: 
        pass
    return out

def _read_json(path: str) -> Optional[Dict]:
    """JSON 파일 안전 읽기 (기존 호환)"""
    try:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return None

def build_previous_context(store, token_limit: int = 600) -> str:
    """
    이전 맥락 구성 - 향상된 3-Layer 메모리 시스템 사용
    
    Args:
        store: 메모리 저장소 (MemoryStore 또는 EnhancedMemorySystem)
        token_limit: 토큰 제한 (대략적)
    
    Returns:
        str: 구성된 컨텍스트
    """
    try:
        # 향상된 메모리 시스템인지 확인
        if hasattr(store, 'get_enhanced_context'):
            return store.get_enhanced_context(token_limit)
        
        # 기존 로직 (호환성)
        kv = _load_json(KV_PATH)
        ev = _load_events(50)
        
        # KV에서 메타 정보 추출
        profile = kv.get("profile", {})
        summary = kv.get("summary", "")
        facts_top = kv.get("facts_top", [])[:10]
        
        # 3-Layer 형식 우선 확인
        preferences = kv.get("preferences", {})
        routines = kv.get("routines", {})
        
        # 일반 KV 항목에서 사실 추출 (user.* 우선)
        if not facts_top:
            facts_top = []
            for key, item in kv.items():
                if key.startswith("user.") and isinstance(item, dict):
                    value = item.get("value", "")
                    if value:
                        facts_top.append(f"{key} = {value}")
                if len(facts_top) >= 10:
                    break
        
        # 최근 이벤트 추출 (save, delete, note 타입만)
        recent = []
        for e in ev:
            if e.get("role") in ("save", "delete", "note", "auto_save", "confirmed_save"):
                msg = e.get("text", "")[:160]
                if msg:
                    recent.append(msg)
            if len(recent) >= 8:
                break
        
        # 블록 구성 (3-Layer 우선)
        blocks = []
        if summary: 
            blocks.append(f"[SUMMARY]\n{summary}")
        if profile: 
            blocks.append(f"[PROFILE]\n{json.dumps(profile, ensure_ascii=False)}")
        
        # 선호도 블록 (3-Layer) - 중첩 구조를 플랫하게 변환
        if preferences:
            flat_prefs = []
            for key, value in preferences.items():
                if isinstance(value, dict):
                    # 중첩 구조: {"게임/장르": {"협동 슈터": 0.78, ...}}
                    for tag, score in value.items():
                        try:
                            flat_prefs.append((f"{key}/{tag}", float(score)))
                        except (ValueError, TypeError):
                            continue
                elif isinstance(value, (int, float)):
                    # 플랫 구조: {"user/협동 슈터": 0.78}
                    try:
                        flat_prefs.append((key, float(value)))
                    except (ValueError, TypeError):
                        continue
            
            if flat_prefs:
                pref_lines = []
                for key, score in sorted(flat_prefs, key=lambda x: x[1], reverse=True)[:6]:
                    pref_lines.append(f"- {key}: {score:.2f}")
                blocks.append("[PREFERENCES]\n" + "\n".join(pref_lines))
        
        # 사실 블록
        if facts_top:   
            blocks.append(f"[FACTS]\n" + "\n".join(f"- {x}" for x in facts_top))
        
        # 루틴 블록 (3-Layer)
        if routines:
            routine_lines = []
            for entity, entity_routines in routines.items():
                routine_lines.append(f"{entity}: {', '.join(entity_routines)}")
            blocks.append("[ROUTINES]\n" + "\n".join(routine_lines))
        
        # 최근 이벤트
        if recent:  
            blocks.append(f"[RECENT]\n" + "\n".join(f"- {x}" for x in recent))

        text = "\n\n".join(blocks).strip()
        
        # 간단한 토큰 가늠: 길면 최근부터 자르기
        if len(text) > token_limit * 4:
            text = "\n\n".join(blocks[:-1])  # RECENT 제거
            
        return text
        
    except Exception as e:
        print(f"[ContextBuilder] 컨텍스트 구성 실패: {e}")
        return ""

# 기존 함수도 유지 (호환성)
def build_previous_context_legacy(mem: MemoryStore, token_limit: int = 600) -> str:
    """기존 형식 유지 (호환성)"""
    blocks = []
    
    try:
        # 1. 롤링 요약 읽기
        summary = _read_json(ROLLING_SUMMARY_PATH)
        if summary and summary.get('latest'):
            blocks.append(f"[SUMMARY]\n{summary['latest']}")
        
        # 2. 프로필 스냅샷 읽기
        snap = _read_json(SNAPSHOT_PATH)
        if snap and snap.get('profile'):
            blocks.append(f"[PROFILE]\n{snap['profile']}")
        
        # 3. 상위 사실들 (user.* 우선)
        facts = mem.topk_facts(limit=8)
        if facts:
            fact_lines = [f"- {k} = {v}" for k, v in facts]
            blocks.append("[FACTS]\n" + "\n".join(fact_lines))
        
        # 4. 최근 이벤트 (저장/확인/요약 관련만)
        recent = mem.recent_events(n=20, include=["save", "confirm", "summary"])
        if recent:
            event_lines = [f"- {e['t']} {e['k']}={e['v']}" for e in recent]
            blocks.append("[RECENT]\n" + "\n".join(event_lines))
        
        # 5. 문자열 합성 및 토큰 제한 적용
        context = "\n\n".join(blocks)
        
        # 대략적 토큰 컷 (한국어: 문자당 ~0.7토큰, 영어: ~0.25토큰)
        max_chars = token_limit * 4  # 보수적 추정
        if len(context) > max_chars:
            context = context[:max_chars] + "..."
        
        return context
        
    except Exception as e:
        print(f"[ContextBuilder] 컨텍스트 구성 실패: {e}")
        return ""

def update_rolling_summary(new_content: str, max_length: int = 500):
    """롤링 요약 업데이트"""
    try:
        # 기존 요약 읽기
        summary = _read_json(ROLLING_SUMMARY_PATH) or {}
        
        # 새 내용 추가 (길이 제한)
        if len(new_content) > max_length:
            new_content = new_content[:max_length] + "..."
        
        # 타임스탬프와 함께 저장
        summary['latest'] = new_content
        summary['updated'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 원자적 저장
        os.makedirs(os.path.dirname(ROLLING_SUMMARY_PATH), exist_ok=True)
        with open(ROLLING_SUMMARY_PATH, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
            
        print(f"[ContextBuilder] 롤링 요약 업데이트: {len(new_content)}자")
        
    except Exception as e:
        print(f"[ContextBuilder] 롤링 요약 업데이트 실패: {e}")

def update_profile_snapshot(facts: Dict[str, str]):
    """프로필 스냅샷 업데이트 (핵심 사실 기반)"""
    try:
        # 사용자 핵심 정보 추출
        profile_parts = []
        
        if facts.get("user.name"):
            profile_parts.append(f"이름: {facts['user.name']}")
        if facts.get("user.hometown"):
            profile_parts.append(f"고향: {facts['user.hometown']}")
        if facts.get("user.hobby"):
            profile_parts.append(f"취미: {facts['user.hobby']}")
        if facts.get("user.son.name"):
            profile_parts.append(f"아들: {facts['user.son.name']}")
        if facts.get("user.son.hobby"):
            profile_parts.append(f"아들 취미: {facts['user.son.hobby']}")
        if facts.get("user.joint_activities"):
            profile_parts.append(f"함께 하는 것: {facts['user.joint_activities']}")
        
        if profile_parts:
            profile_text = " | ".join(profile_parts)
            
            snapshot = {
                'profile': profile_text,
                'updated': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'fact_count': len(facts)
            }
            
            # 원자적 저장
            os.makedirs(os.path.dirname(SNAPSHOT_PATH), exist_ok=True)
            with open(SNAPSHOT_PATH, 'w', encoding='utf-8') as f:
                json.dump(snapshot, f, ensure_ascii=False, indent=2)
                
            print(f"[ContextBuilder] 프로필 스냅샷 업데이트: {len(profile_parts)}개 항목")
        
    except Exception as e:
        print(f"[ContextBuilder] 프로필 스냅샷 업데이트 실패: {e}")

def auto_maintain_context(store, turn: int):
    """자동 컨텍스트 유지 (단순 버전)"""
    try:
        # turn 주기적으로 summary/facts 업데이트 트리거 가능
        # 현재는 더미 구현
        if turn % 10 == 0:
            # 필요시 요약 롤업 등 자동 유지 훅
            pass
    except Exception as e:
        print(f"[ContextBuilder] 자동 유지보수 실패: {e}")

def auto_maintain_context_legacy(mem: MemoryStore, session_turn_count: int = 0):
    """자동 컨텍스트 유지보수 (N턴마다 실행) - 기존 형식"""
    try:
        # 5턴마다 프로필 스냅샷 갱신
        if session_turn_count % 5 == 0:
            all_facts = mem.get_all_facts()
            if all_facts:
                update_profile_snapshot(all_facts)
        
        # 10턴마다 롤링 요약 갱신 (최근 이벤트 기반)
        if session_turn_count % 10 == 0:
            recent_text = mem.read_last_events(30)
            if recent_text and len(recent_text) > 100:
                summary = f"최근 활동: {recent_text[:300]}..."
                update_rolling_summary(summary)
        
    except Exception as e:
        print(f"[ContextBuilder] 자동 유지보수 실패: {e}")

# 테스트 함수
def test_context_builder():
    """컨텍스트 빌더 테스트"""
    print("=== 컨텍스트 빌더 테스트 ===")
    
    from memory.memory_store import MemoryStore
    
    # 테스트용 메모리 저장소
    mem = MemoryStore({})
    
    # 테스트 데이터 저장
    mem.verified_save("user.name", "김철수")
    mem.verified_save("user.hometown", "부산")
    mem.verified_save("user.hobby", "독서")
    mem.verified_save("user.son.name", "김민수")
    
    # 컨텍스트 구성 테스트
    context = build_previous_context(mem, token_limit=400)
    print("구성된 컨텍스트:")
    print(context)
    print(f"\n길이: {len(context)}자")
    
    # 프로필 스냅샷 테스트
    facts = mem.get_all_facts()
    update_profile_snapshot(facts)
    
    # 롤링 요약 테스트
    update_rolling_summary("사용자가 취미와 가족에 대해 이야기했습니다.")
    
    print("\n=== 업데이트 후 컨텍스트 ===")
    context2 = build_previous_context(mem, token_limit=400)
    print(context2)

if __name__ == "__main__":
    test_context_builder()