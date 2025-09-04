#!/usr/bin/env python3
"""
빠른 수동 테스트 - LLM 없이 핵심 기능 검증
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from memory.memory_store import MemoryStore
from hybrid_memory_handler import get_pending_items_summary, handle_confirmation_command

def test_memory_store():
    """메모리 저장소 기본 기능 테스트"""
    print("=== 메모리 저장소 테스트 ===")
    
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.name", "user.hometown"],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    
    # verified_save 테스트
    result = mem.verified_save("user.name", "김철수")
    print(f"verified_save 결과: {result}")
    
    if result["ok"]:
        print("[OK] verified_save 성공")
        # 재조회 테스트
        value = mem.recall("user.name")
        if value == "김철수":
            print("[OK] 재조회 성공")
            return True
        else:
            print("[FAIL] 재조회 실패")
            return False
    else:
        print("[FAIL] verified_save 실패")
        return False

def test_confirmation():
    """확인 명령 테스트 (메모리 없이)"""
    print("\n=== 확인 명령 테스트 ===") 
    
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.test"],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    
    # pending 항목 생성 (수동으로)
    mem.log_event("pending", '{"pending_items": [{"key": "user.test", "value": "테스트값", "confidence": 0.7}]}')
    
    # 확인 명령 실행
    result = handle_confirmation_command("확인 user.test", mem)
    print(f"확인 명령 결과: {result}")
    
    if "확인 완료" in str(result):
        print("[OK] 확인 명령 성공")
        return True
    else:
        print("[FAIL] 확인 명령 실패")
        return False

def test_file_paths():
    """파일 경로 확인 테스트"""
    print("\n=== 파일 경로 테스트 ===")
    
    # 필수 파일들 확인
    files_to_check = [
        "memory/kv.json",
        "memory/events.jsonl", 
        "memory/summaries/",
        "prompts/analysis_system.txt"
    ]
    
    all_ok = True
    for file_path in files_to_check:
        if os.path.exists(file_path):
            print(f"[OK] {file_path} 존재")
        else:
            print(f"[FAIL] {file_path} 없음")
            all_ok = False
    
    return all_ok

def main():
    """빠른 테스트 실행"""
    print("[BRAIN] 빠른 수동 테스트 시작")
    print("=" * 50)
    
    tests = [
        ("메모리 저장소", test_memory_store),
        ("확인 명령", test_confirmation),
        ("파일 경로", test_file_paths)
    ]
    
    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
        except Exception as e:
            print(f"[ERROR] {name} 테스트 예외: {e}")
            results.append((name, False))
    
    # 결과 요약
    print("\n" + "=" * 50)
    print("[CHART] 테스트 결과")
    print("=" * 50)
    
    passed = 0
    for name, success in results:
        status = "[OK] PASS" if success else "[FAIL] FAIL"
        print(f"{name:12} : {status}")
        if success:
            passed += 1
    
    print(f"\n총 {passed}/{len(results)}개 테스트 통과")
    
    if passed == len(results):
        print("[SUCCESS] 핵심 기능이 정상 작동합니다!")
        print("\n다음 명령으로 전체 시스템 테스트:")
        print("python agent_runner.py")
        return True
    else:
        print("[WARNING] 일부 테스트 실패")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)