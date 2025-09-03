#!/usr/bin/env python3
"""
스모크 테스트 - 모든 패치 동작 확인
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

def test_smoke():
    """스모크 테스트 실행"""
    print("=== 스모크 테스트 시작 ===")
    
    try:
        # 1. agent_runner_hybrid_patch 임포트 테스트
        print("1. 모듈 임포트 테스트...")
        from agent_runner_hybrid_patch import AgentRunner
        from hybrid_memory_handler import normalize_value, ALLOWED_KEYS
        from llm_analysis_bridge import ALLOWED_KEYS as BRIDGE_ALLOWED_KEYS
        print("   [OK] 모든 모듈 임포트 성공")
        
        # 2. 확장된 키 세트 확인
        print("2. 확장된 키 세트 확인...")
        expected_keys = {
            "user.games.favorite", "user.joint_activities", 
            "user.son.joint_activities", "user.son.games.favorite",
            "user.preferences.topics"
        }
        
        assert expected_keys.issubset(ALLOWED_KEYS), f"hybrid_memory_handler 키 누락: {expected_keys - ALLOWED_KEYS}"
        assert expected_keys.issubset(BRIDGE_ALLOWED_KEYS), f"llm_analysis_bridge 키 누락: {expected_keys - BRIDGE_ALLOWED_KEYS}"
        assert ALLOWED_KEYS == BRIDGE_ALLOWED_KEYS, "키 세트 불일치"
        print(f"   [OK] 확장된 키 세트 확인: {len(ALLOWED_KEYS)}개 키")
        
        # 3. 정규화 헬퍼 테스트
        print("3. 값 정규화 헬퍼 테스트...")
        assert normalize_value("user.hobby", "Helldiver 2") == "Helldivers 2"
        assert normalize_value("user.hobby", "헬다이버2") == "Helldivers 2"
        assert normalize_value("user.games.favorite", "helldiver 2") == "Helldivers 2"
        assert normalize_value("user.name", "  테스트  유저  ") == "테스트 유저"
        print("   [OK] 정규화 헬퍼 동작 확인")
        
        # 4. AgentRunner 인스턴스 생성 테스트
        print("4. AgentRunner 인스턴스 생성 테스트...")
        runner = AgentRunner()
        assert hasattr(runner, 'run_turn')
        assert hasattr(runner, 'enforce_response_contract')
        assert hasattr(runner, 'print_to_user')
        print("   [OK] AgentRunner 인스턴스 생성 및 메서드 확인")
        
        # 5. 메모리 스토어 통합 경로 테스트
        print("5. 메모리 스토어 통합 경로 테스트...")
        from memory.memory_store import MemoryStore
        mem = MemoryStore({})
        
        kv_path = mem.kv_file_path()
        events_path = mem.events_file_path()
        
        # SSOT 환경변수 강제 적용 확인
        assert "unified" in str(kv_path).lower() or os.getenv("AI_LEE_SSOT") == "unified"
        print(f"   [OK] 통합 경로: KV={kv_path}, Events={events_path}")
        
        # 6. 응답 계약 강화 테스트
        print("6. 응답 계약 강화 테스트...")
        test_response = {"say": "테스트", "actions": []}
        enforced = runner.enforce_response_contract(test_response)
        
        required_fields = ["say", "evidence", "final", "needs_chat"]
        assert all(field in enforced for field in required_fields)
        print("   [OK] 응답 계약 필드 강화 확인")
        
        print("\n=== 스모크 테스트 완료 ===")
        print("[SUCCESS] 모든 패치가 정상 동작합니다!")
        return True
        
    except Exception as e:
        print(f"\n[ERROR] 스모크 테스트 실패: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_smoke()
    sys.exit(0 if success else 1)