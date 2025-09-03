#!/usr/bin/env python3
"""
삭제 흐름 데이터 경로 추적 디버그 스크립트
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import json
from memory.memory_store import MemoryStore

def trace_delete_flow():
    """삭제 흐름 전체 추적"""
    print("=== 삭제 흐름 데이터 경로 추적 ===")
    
    # 1. 테스트 데이터 준비
    print("\n--- 1. 테스트 데이터 준비 ---")
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.hometown"],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    mem.verified_save("user.hometown", "완도")
    before_value = mem.recall("user.hometown")
    print(f"삭제 전 KV: user.hometown = {before_value}")
    
    # 2. LLM 분석 단계
    print("\n--- 2. LLM 분석 단계 ---")
    test_input = "내 고향 삭제해"
    previous_context = ""
    
    try:
        from llm_analysis_bridge import analyze_conversation_llm
        print(f"INPUT: {test_input}")
        print("LLM 분석 호출 중...")
        
        analysis = analyze_conversation_llm(test_input, previous_context)
        print(f"LLM OUTPUT: {json.dumps(analysis, ensure_ascii=False, indent=2)}")
        
        # 핵심 체크 포인트
        intents = analysis.get("intents", [])
        delete_keys = analysis.get("delete_keys", [])
        
        print(f"[OK] intents: {intents}")
        print(f"[OK] delete_keys: {delete_keys}")
        
        if "delete" not in intents:
            print("[FAIL] 분석 단계 실패: delete 의도 누락")
            return False
            
        if "user.hometown" not in delete_keys:
            print("[FAIL] 분석 단계 실패: user.hometown 키 누락")
            return False
            
        print("[SUCCESS] 분석 단계 성공: delete 의도 및 키 정상 추출")
        
    except Exception as e:
        print(f"[FAIL] LLM 분석 실패: {e}")
        print("LM Studio가 실행 중인지 확인하세요.")
        
        # LLM 없이 시뮬레이션
        print("\n--- LLM 분석 시뮬레이션 ---")
        analysis = {
            "intents": ["delete"],
            "facts": [],
            "recall_keys": [],
            "delete_keys": ["user.hometown"],
            "notes": "고향 삭제 요청"
        }
        print(f"SIMULATED OUTPUT: {json.dumps(analysis, ensure_ascii=False, indent=2)}")
    
    # 3. 하이브리드 핸들러 단계
    print("\n--- 3. 하이브리드 핸들러 단계 ---")
    try:
        from hybrid_memory_handler import hybrid_memory_handler
        
        print("하이브리드 핸들러 호출 중...")
        result = hybrid_memory_handler(test_input, previous_context, mem, settings)
        print(f"HANDLER OUTPUT: {result}")
        
        if result and isinstance(result, dict):
            say = result.get("say", "")
            if "삭제 완료" in say:
                print("[SUCCESS] 핸들러 단계 성공: 삭제 응답 생성")
            else:
                print(f"[FAIL] 핸들러 단계 의심: 삭제 응답 없음 - {say}")
        else:
            print("[FAIL] 핸들러 단계 실패: 응답 없음")
            
    except Exception as e:
        print(f"[FAIL] 하이브리드 핸들러 실패: {e}")
        return False
    
    # 4. KV 상태 확인
    print("\n--- 4. KV 상태 최종 확인 ---")
    after_value = mem.recall("user.hometown")
    print(f"삭제 후 KV: user.hometown = {after_value}")
    
    if after_value is None:
        print("[SUCCESS] 삭제 성공: KV에서 키 완전 제거됨")
        return True
    else:
        print("[FAIL] 삭제 실패: KV에 여전히 값 존재")
        return False

def main():
    """메인 실행"""
    print("[DEBUG] 삭제 흐름 데이터 경로 추적 시작")
    print("=" * 60)
    
    success = trace_delete_flow()
    
    print("\n" + "=" * 60)
    if success:
        print("[SUCCESS] 삭제 흐름 전체 정상 작동")
    else:
        print("[FAIL] 삭제 흐름에 문제 발견")
    
    print("=" * 60)

if __name__ == "__main__":
    main()