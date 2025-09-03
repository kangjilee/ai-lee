#!/usr/bin/env python3
"""
RECALL 주입, 라우팅, 재시작 일관성 테스트
"""

import sys
import os
import pytest
import json
from unittest.mock import Mock, patch, MagicMock

# 프로젝트 루트 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

def test_recall_injection_prepares_correctly():
    """RECALL 주입 준비가 정상적으로 동작하는지 테스트"""
    from agent_runner import prepare_recall_injection, _recall_injection_pending, _recalled_facts
    
    # 초기 상태 확인
    prepare_recall_injection([])
    assert not _recall_injection_pending
    assert _recalled_facts == {}
    
    # RECALL 데이터로 준비
    test_recalled = [("user.son.hobby", "코딩"), ("user.name", "테스트")]
    prepare_recall_injection(test_recalled)
    
    assert _recall_injection_pending == True
    assert _recalled_facts == {"user.son.hobby": "코딩", "user.name": "테스트"}

def test_recall_injection_enhances_messages():
    """RECALL 주입이 메시지를 올바르게 강화하는지 테스트"""
    from agent_runner import inject_recalled_facts, prepare_recall_injection
    
    # RECALL 준비
    test_recalled = [("user.son.hobby", "코딩")]
    prepare_recall_injection(test_recalled)
    
    # 테스트 메시지
    messages = [
        {"role": "system", "content": "당신은 AI 어시스턴트입니다."},
        {"role": "user", "content": "아들 취미가 뭐야?"}
    ]
    
    # 주입 적용
    enhanced_messages = inject_recalled_facts(messages)
    
    # 검증
    system_message = enhanced_messages[0]
    assert "[메모리-사실] user.son.hobby=코딩" in system_message["content"]
    assert "아래 사실과 모순되는 답변 금지" in system_message["content"]
    
    # 한 턴 한정 확인 (주입 후 상태 초기화)
    enhanced_again = inject_recalled_facts(messages)
    assert enhanced_again == messages  # 두 번째는 변화 없음

def test_routing_priority_prevents_enter_simple():
    """라우팅 우선순위가 ENTER_SIMPLE을 방지하는지 테스트"""
    from agent_runner import smart_memory_handler
    
    # HYBRID_MEMORY_AVAILABLE = False로 설정하여 폴백 시나리오 테스트
    with patch('agent_runner.HYBRID_MEMORY_AVAILABLE', False):
        result = smart_memory_handler("아들 취미 기억하니?")
        
        # ENTER_SIMPLE 대신 needs_chat로 전환되어야 함
        assert isinstance(result, dict)
        assert result["meta"]["needs_chat"] == True
        assert result["meta"]["chat_only"] == True
        assert result["meta"].get("forced_chat") == True

def test_session_prewarming_applies():
    """세션 프리워밍이 적용되는지 테스트"""
    from agent_runner import create_session_prewarming, ALLOWED_KEYS
    
    # Mock global_memory
    mock_memory = Mock()
    mock_memory.recall.side_effect = lambda key: {
        "user.name": "테스트유저",
        "user.son.hobby": "코딩"
    }.get(key)
    
    with patch('agent_runner.HYBRID_MEMORY_AVAILABLE', True), \
         patch('agent_runner.global_memory', mock_memory):
        
        # 환경변수 확인
        assert os.environ.get("AI_LEE_SSOT") == "unified"
        
        prewarming = create_session_prewarming()
        
        # 프리워밍 문자열에 핵심 키가 포함되어 있는지 확인
        assert "user.name=테스트유저" in prewarming
        assert "user.son.hobby=코딩" in prewarming
        assert "[세션 프리워밍]" in prewarming

def test_ev_path_bug_fixed():
    """EV_PATH 버그가 수정되었는지 테스트"""
    from memory.memory_store import MemoryStore
    
    # 테스트 설정
    settings = {"memory": {"personal_enabled": True}}
    
    # MemoryStore 인스턴스 생성 및 통계 호출
    # EV_PATH 에러가 발생하지 않아야 함
    mem = MemoryStore(settings)
    stats = mem.get_stats()
    
    # 통계가 정상적으로 반환되어야 함
    assert isinstance(stats, dict)
    assert "events_count" in stats
    assert isinstance(stats["events_count"], int)

def test_allowed_keys_consistency():
    """ALLOWED_KEYS 일관성 테스트"""
    from agent_runner import ALLOWED_KEYS
    from hybrid_memory_handler import ALLOWED_KEYS as HANDLER_ALLOWED_KEYS
    
    # 두 모듈의 ALLOWED_KEYS가 동일한지 확인
    assert ALLOWED_KEYS == HANDLER_ALLOWED_KEYS

@pytest.mark.integration
def test_full_recall_flow():
    """전체 RECALL 흐름 통합 테스트"""
    from agent_runner import smart_memory_handler
    
    # Mock hybrid_memory_handler 응답
    mock_result = {
        "say": "### [RECALL] 조회 결과\n- user.son.hobby → 코딩",
        "evidence": {"kv": "memory/unified_kv.json"},
        "final": False,
        "needs_chat": True,
        "recalled": [("user.son.hobby", "코딩")],
        "chat_sys_hint": "사용자 정보 처리: 0개 저장, 0개 보류, 1개 조회, 0개 삭제"
    }
    
    with patch('agent_runner.HYBRID_MEMORY_AVAILABLE', True), \
         patch('agent_runner.global_memory', Mock()), \
         patch('agent_runner.hybrid_memory_handler', return_value=mock_result), \
         patch('agent_runner._build_previous_context', return_value=""):
        
        result = smart_memory_handler("아들 취미 기억하니?")
        
        # 메모리 처리 결과 확인
        assert result["meta"]["hybrid_memory"] == True
        assert result["meta"]["needs_chat"] == True
        assert result["meta"]["final"] == False
        
        # RECALL 주입이 준비되었는지 확인
        from agent_runner import _recall_injection_pending, _recalled_facts
        assert _recall_injection_pending == True
        assert "user.son.hobby" in _recalled_facts
        assert _recalled_facts["user.son.hobby"] == "코딩"

if __name__ == "__main__":
    pytest.main([__file__, "-v"])