#!/usr/bin/env python3
"""
Simple test runner without pytest
"""

import sys
import os
import json
from unittest.mock import Mock, patch

def test_recall_injection():
    """RECALL 주입 기능 테스트"""
    print("=== RECALL 주입 테스트 ===")
    
    try:
        from agent_runner import prepare_recall_injection, inject_recalled_facts
        import agent_runner
        
        # 1. 준비 테스트
        prepare_recall_injection([("user.son.hobby", "코딩")])
        assert agent_runner._recall_injection_pending == True
        assert agent_runner._recalled_facts == {"user.son.hobby": "코딩"}
        print("[OK] RECALL 준비 테스트 통과")
        
        # 2. 주입 테스트  
        messages = [{"role": "system", "content": "당신은 AI입니다."}]
        enhanced = inject_recalled_facts(messages)
        assert "[메모리-사실] user.son.hobby=코딩" in enhanced[0]["content"]
        assert "아래 사실과 모순되는 답변 금지" in enhanced[0]["content"]
        print("[OK] RECALL 주입 테스트 통과")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] RECALL 주입 테스트 실패: {e}")
        return False

def test_routing_priority():
    """라우팅 우선순위 테스트"""
    print("\n=== 라우팅 우선순위 테스트 ===")
    
    try:
        from agent_runner import smart_memory_handler
        
        # HYBRID_MEMORY_AVAILABLE = False로 설정
        with patch('agent_runner.HYBRID_MEMORY_AVAILABLE', False):
            result = smart_memory_handler("테스트 질문")
            
            assert isinstance(result, dict)
            assert result["meta"]["needs_chat"] == True
            assert result["meta"]["chat_only"] == True
            print("[OK] 라우팅 우선순위 테스트 통과")
            
        return True
        
    except Exception as e:
        print(f"[ERROR] 라우팅 우선순위 테스트 실패: {e}")
        return False

def test_session_prewarming():
    """세션 프리워밍 테스트"""
    print("\n=== 세션 프리워밍 테스트 ===")
    
    try:
        from agent_runner import create_session_prewarming
        
        # Mock global_memory
        mock_memory = Mock()
        mock_memory.recall.side_effect = lambda key: {
            "user.name": "테스트유저",
            "user.son.hobby": "코딩"
        }.get(key)
        
        with patch('agent_runner.HYBRID_MEMORY_AVAILABLE', True), \
             patch('agent_runner.global_memory', mock_memory):
            
            prewarming = create_session_prewarming()
            assert "[세션 프리워밍]" in prewarming
            assert "user.name=테스트유저" in prewarming
            print("[OK] 세션 프리워밍 테스트 통과")
            
        return True
        
    except Exception as e:
        print(f"[ERROR] 세션 프리워밍 테스트 실패: {e}")
        return False

def test_ev_path_fix():
    """EV_PATH 버그 수정 테스트"""
    print("\n=== EV_PATH 버그 수정 테스트 ===")
    
    try:
        from memory.memory_store import MemoryStore
        
        settings = {"memory": {"personal_enabled": True}}
        mem = MemoryStore(settings)
        stats = mem.get_stats()
        
        assert isinstance(stats, dict)
        assert "events_count" in stats
        print("[OK] EV_PATH 버그 수정 테스트 통과")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] EV_PATH 버그 수정 테스트 실패: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_allowed_keys_consistency():
    """ALLOWED_KEYS 일관성 테스트"""
    print("\n=== ALLOWED_KEYS 일관성 테스트 ===")
    
    try:
        from agent_runner import ALLOWED_KEYS
        from hybrid_memory_handler import ALLOWED_KEYS as HANDLER_ALLOWED_KEYS
        
        assert ALLOWED_KEYS == HANDLER_ALLOWED_KEYS
        print("[OK] ALLOWED_KEYS 일관성 테스트 통과")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] ALLOWED_KEYS 일관성 테스트 실패: {e}")
        return False

def main():
    """메인 테스트 실행"""
    print("4가지 패치 검증 테스트 시작")
    print("=" * 50)
    
    tests = [
        ("RECALL 주입", test_recall_injection),
        ("라우팅 우선순위", test_routing_priority),
        ("세션 프리워밍", test_session_prewarming),
        ("EV_PATH 버그 수정", test_ev_path_fix),
        ("ALLOWED_KEYS 일관성", test_allowed_keys_consistency)
    ]
    
    passed = 0
    total = len(tests)
    
    for name, test_func in tests:
        if test_func():
            passed += 1
    
    print("\n" + "=" * 50)
    print(f"테스트 결과: {passed}/{total} 통과")
    
    if passed == total:
        print("[SUCCESS] 모든 패치가 성공적으로 적용되었습니다!")
        return True
    else:
        print("[WARNING] 일부 패치에 문제가 있습니다.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)