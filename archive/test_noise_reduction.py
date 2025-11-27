#!/usr/bin/env python3
"""
조회 로그 노이즈 감소 효과 테스트
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from memory.memory_store import MemoryStore

def test_recall_logs_before_after():
    """조회 로그 출력 비교 테스트"""
    print("=== 조회 로그 노이즈 감소 테스트 ===")
    
    settings = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.name", "user.hometown", "user.age"],
            "scope": "local-only"
        }
    }
    
    mem = MemoryStore(settings)
    
    # 테스트 데이터 준비
    mem.verified_save("user.name", "김철수")
    mem.verified_save("user.hometown", "완도")
    
    print("\n--- DEBUG_MEMORY=false (기본값, 로그 숨김) ---")
    os.environ["DEBUG_MEMORY"] = "false"
    
    # 새로운 인스턴스 생성 (환경변수 반영)
    mem_quiet = MemoryStore(settings)
    
    print("3회 조회 실행:")
    name = mem_quiet.recall("user.name")
    hometown = mem_quiet.recall("user.hometown") 
    age = mem_quiet.recall("user.age")  # 없는 값
    
    print(f"결과: name={name}, hometown={hometown}, age={age}")
    print("→ 조회 로그가 출력되지 않음 (노이즈 감소 효과)")
    
    print("\n--- DEBUG_MEMORY=true (디버그 모드, 로그 표시) ---")
    os.environ["DEBUG_MEMORY"] = "true"
    
    # 새로운 인스턴스 생성 (환경변수 반영)
    mem_debug = MemoryStore(settings)
    
    print("3회 조회 실행:")
    name = mem_debug.recall("user.name")
    hometown = mem_debug.recall("user.hometown")
    age = mem_debug.recall("user.age")  # 없는 값
    
    print(f"결과: name={name}, hometown={hometown}, age={age}")
    print("→ 조회 로그가 모두 출력됨 (디버그용)")
    
    # 환경변수 초기화
    os.environ.pop("DEBUG_MEMORY", None)
    
    return True

if __name__ == "__main__":
    test_recall_logs_before_after()