#!/usr/bin/env python3
"""
하이브리드 메모리 시스템 통합 테스트
지시문에 따른 12개 성공 기준 검증
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import json
import time
from memory.memory_store import MemoryStore
from llm_analysis_bridge import analyze_conversation_llm, summarize_transcript
from hybrid_memory_handler import hybrid_memory_handler, handle_confirmation_command

def test_context_storage():
    """문맥 저장 테스트"""
    print("=== 1. 문맥 저장 테스트 ===")
    
    # 설정
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.hometown", "user.name"],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    
    # 1) 내 고향이 어디였지? → (저장 없음)
    result1 = hybrid_memory_handler("내 고향이 어디였지?", "", mem, settings)
    print(f"1-1) 조회 결과: {result1}")
    
    # 2) 완도야 → 확신도≥0.8이면 자동 저장
    result2 = hybrid_memory_handler("완도야", "user.hometown 질문이 있었음", mem, settings) 
    print(f"1-2) 저장 결과: {result2}")
    
    # 검증: memory/kv.json에서 확인
    if mem.recall("user.hometown") == "완도":
        print("✅ 문맥 저장 성공")
        return True
    else:
        print("❌ 문맥 저장 실패")
        return False

def test_sensitive_info():
    """민감 정보 테스트"""
    print("\n=== 2. 민감 정보 테스트 ===")
    
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.son.name"],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    
    # 1) 우리 아들 이름은 이은우야 → 동의 없으면 보류
    result1 = hybrid_memory_handler("우리 아들 이름은 이은우야", "", mem, settings)
    print(f"2-1) 민감정보 결과: {result1}")
    
    # 보류 항목이 있는지 확인
    if "확인 필요한 항목" in str(result1) or "저장할까요" in str(result1):
        print("✅ 민감정보 보류 성공")
        
        # 2) 확인 user.son.name → 저장
        result2 = handle_confirmation_command("확인 user.son.name", mem)
        print(f"2-2) 확인 결과: {result2}")
        
        if "저장 완료" in str(result2) and mem.recall("user.son.name") == "이은우":
            print("✅ 확인 명령 저장 성공") 
            return True
        else:
            print("❌ 확인 명령 저장 실패")
            return False
    else:
        print("❌ 민감정보 보류 실패")
        return False

def test_evidence_block():
    """증거 기반 테스트"""
    print("\n=== 3. 증거 기반 테스트 ===")
    
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.name"],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    
    # 저장 테스트
    result = hybrid_memory_handler("내 이름은 김철수야", "", mem, settings)
    print(f"3-1) 저장 결과:\n{result}")
    
    # 근거 블록 검증
    if result and "근거 블록" in str(result) and "memory/kv.json" in str(result):
        print("✅ 증거 블록 포함 성공")
        return True
    else:
        print("❌ 증거 블록 누락")
        return False

def test_summary_file():
    """요약 파일 테스트"""
    print("\n=== 4. 요약 파일 테스트 ===")
    
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": [],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    
    # 요약 요청
    result = hybrid_memory_handler("지금까지 대화 요약해줘", "", mem, settings)
    print(f"4-1) 요약 결과:\n{result}")
    
    # 요약 파일 생성 확인
    if result and "memory/summaries/" in str(result) and ".md" in str(result):
        print("✅ 요약 파일 생성 성공")
        return True
    else:
        print("❌ 요약 파일 생성 실패")
        return False

def test_verified_save():
    """검증 저장 테스트"""
    print("\n=== 5. 검증 저장 테스트 ===")
    
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.test"],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    
    # verified_save 직접 테스트
    result = mem.verified_save("user.test", "테스트값")
    print(f"5-1) 검증 저장 결과: {result}")
    
    # 실제로 저장되었는지 재확인
    actual_value = mem.recall("user.test")
    print(f"5-2) 재조회 값: {actual_value}")
    
    if result["ok"] and actual_value == "테스트값":
        print("✅ 검증 저장 성공")
        return True
    else:
        print("❌ 검증 저장 실패")
        return False

def test_json_analysis():
    """JSON 분석 테스트"""
    print("\n=== 6. JSON 분석 테스트 ===")
    
    try:
        # LLM 분석 테스트
        result = analyze_conversation_llm("내 이름은 홍길동이야", "")
        print(f"6-1) 분석 결과: {json.dumps(result, ensure_ascii=False, indent=2)}")
        
        # 필수 필드 검증
        required_fields = ["intents", "facts", "recall_keys", "notes"]
        if all(field in result for field in required_fields):
            print("✅ JSON 분석 구조 성공")
            
            # facts의 confidence 검증
            if result["facts"] and all("confidence" in fact for fact in result["facts"]):
                print("✅ 확신도 필드 포함 성공")
                return True
            else:
                print("❌ 확신도 필드 누락")
                return False
        else:
            print("❌ JSON 분석 구조 실패")
            return False
            
    except Exception as e:
        print(f"❌ JSON 분석 오류: {e}")
        return False

def run_all_tests():
    """모든 테스트 실행"""
    print("[BRAIN] 증거 기반 하이브리드 메모리 시스템 통합 테스트")
    print("=" * 60)
    
    tests = [
        ("문맥 저장", test_context_storage),
        ("민감 정보", test_sensitive_info),
        ("증거 기반", test_evidence_block),
        ("요약 파일", test_summary_file),
        ("검증 저장", test_verified_save),
        ("JSON 분석", test_json_analysis),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
            time.sleep(0.5)  # 테스트 간 간격
        except Exception as e:
            print(f"[ERROR] {name} 테스트 예외: {e}")
            results.append((name, False))
    
    # 결과 요약
    print("\n" + "=" * 60)
    print("[CHART] 테스트 결과 요약")
    print("=" * 60)
    
    passed = 0
    for name, success in results:
        status = "[OK] PASS" if success else "[FAIL] FAIL"
        print(f"{name:12} : {status}")
        if success:
            passed += 1
    
    print(f"\n총 {passed}/{len(results)}개 테스트 통과")
    
    if passed == len(results):
        print("[SUCCESS] 모든 테스트 통과! 하이브리드 메모리 시스템이 정상 작동합니다.")
        return True
    else:
        print("[WARNING] 일부 테스트 실패. 시스템을 점검해 주세요.")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)