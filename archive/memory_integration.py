#!/usr/bin/env python3
"""
메모리 통합 시스템
기존 agent_runner.py + 새로운 지능형 메모리 + 진실 모드 통합
"""

import sys
import time
import json
from pathlib import Path
from typing import Dict, List, Any, Optional

# 기존 모듈들 import
sys.path.append(str(Path(__file__).parent))
from intelligent_memory_system import IntelligentMemorySystem
from truth_mode import TruthMode
from enhanced_llm_bridge import enhanced_lm_chat

class IntegratedMemoryAgent:
    """통합 메모리 에이전트"""
    
    def __init__(self):
        self.memory = IntelligentMemorySystem()
        self.truth = TruthMode()
        self.conversation_history = []
        
        # 진실 모드 설정
        self.tools_enabled = True  # 기본적으로 도구 활성화
        
        print("=== 통합 메모리 에이전트 초기화 ===")
        print(f"메모리 시스템: {self.memory.get_stats()}")
    
    def process_user_input(self, user_input: str) -> Dict[str, Any]:
        """
        사용자 입력 종합 처리
        1. 진실 모드로 라우팅 분석
        2. 메모리에서 관련 컨텍스트 검색
        3. LM Studio 호출
        4. 응답에 근거 블록 추가
        5. 자동 메모리 저장
        """
        
        start_time = time.time()
        
        print(f"\n{'='*60}")
        print(f"사용자 입력: {user_input}")
        print(f"{'='*60}")
        
        # 1. 진실 모드 라우팅
        routing = self.truth.route_query(user_input, self.tools_enabled)
        print(f"라우팅 결과: {routing['action']}")
        
        # 2. 도구 비활성화 시 처리
        if routing["action"] == "refuse_with_template":
            response = self.truth.generate_no_tools_response(user_input)
            return {
                "response": response,
                "routing": routing,
                "processing_time": time.time() - start_time,
                "memory_used": False
            }
        
        # 3. 메모리에서 관련 컨텍스트 검색
        print("메모리에서 관련 컨텍스트 검색 중...")
        context = self.memory.get_context_for_llm(user_input)
        print(f"컨텍스트 로드: 사실 {len(context['facts'])}개, 메모리 {len(context['relevant_memories'])}개")
        
        # 4. LLM용 메시지 구성
        messages = self._build_llm_messages(user_input, context)
        
        # 5. LM Studio 호출
        print("LM Studio 응답 생성 중...")
        try:
            llm_response = enhanced_lm_chat(
                messages=messages,
                is_chat=False,
                use_streaming=True,
                timeout=120
            )
            
            # 6. 근거 블록 추가
            evidence_block = self.memory.generate_evidence_block(context)
            full_response = llm_response + evidence_block
            
            # 7. 자동 메모리 저장
            print("메모리 자동 저장 중...")
            storage_result = self.memory.auto_store(user_input, llm_response)
            print(f"저장 결과: {storage_result}")
            
            # 8. 대화 이력 업데이트
            self.conversation_history.append({
                "user": user_input,
                "assistant": llm_response,
                "timestamp": time.time(),
                "context_used": len(context['relevant_memories']),
                "storage_actions": storage_result['storage_actions']
            })
            
            processing_time = time.time() - start_time
            print(f"총 처리 시간: {processing_time:.2f}초")
            
            return {
                "response": full_response,
                "llm_response": llm_response,
                "evidence_block": evidence_block,
                "routing": routing,
                "context": context,
                "storage_result": storage_result,
                "processing_time": processing_time,
                "memory_used": True
            }
            
        except Exception as e:
            print(f"LLM 호출 오류: {e}")
            return {
                "response": f"처리 중 오류가 발생했습니다: {str(e)}",
                "error": str(e),
                "routing": routing,
                "processing_time": time.time() - start_time,
                "memory_used": False
            }
    
    def _build_llm_messages(self, user_input: str, context: Dict[str, Any]) -> List[Dict[str, str]]:
        """LLM용 메시지 구성"""
        
        # 시스템 프롬프트에 메모리 컨텍스트 포함
        system_prompt = """당신은 지능형 메모리 시스템을 갖춘 AI 어시스턴트입니다.

다음 정보를 참고하여 답변해주세요:

"""
        
        # 저장된 사실 정보 추가
        if context.get("facts"):
            system_prompt += "**저장된 사실:**\n"
            for key, value in context["facts"].items():
                system_prompt += f"- {key}: {value}\n"
            system_prompt += "\n"
        
        # 관련 기억 추가
        if context.get("relevant_memories"):
            system_prompt += "**관련 기억:**\n"
            for memory in context["relevant_memories"][:5]:  # 최대 5개
                category = memory["category"]
                content = memory["content"][:200]
                system_prompt += f"- [{category}] {content}\n"
            system_prompt += "\n"
        
        system_prompt += """
답변할 때:
1. 저장된 정보를 최대한 활용해주세요
2. 구체적이고 도움이 되는 답변을 해주세요
3. 필요시 추가 질문을 해주세요
4. 한국어로 자연스럽게 답변해주세요
"""
        
        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        # 최근 대화 이력 추가 (컨텍스트)
        for conv in context.get("recent_conversations", [])[-3:]:  # 최근 3턴
            messages.append({"role": "user", "content": conv["user"]})
            messages.append({"role": "assistant", "content": conv["assistant"]})
        
        # 현재 사용자 입력
        messages.append({"role": "user", "content": user_input})
        
        return messages
    
    def toggle_tools(self, enabled: bool = None):
        """도구 활성화/비활성화 토글"""
        if enabled is None:
            self.tools_enabled = not self.tools_enabled
        else:
            self.tools_enabled = enabled
        
        print(f"도구 상태: {'활성화' if self.tools_enabled else '비활성화'}")
        return self.tools_enabled
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """메모리 시스템 통계"""
        return self.memory.get_stats()
    
    def search_memory(self, query: str, limit: int = 5):
        """메모리 직접 검색"""
        results = self.memory.search_memories(query, limit)
        
        print(f"검색어: {query}")
        print(f"결과: {len(results)}개")
        
        for i, result in enumerate(results, 1):
            print(f"\n{i}. [{result.category}] (중요도: {result.importance})")
            print(f"   내용: {result.content[:100]}...")
            print(f"   시간: {time.strftime('%m-%d %H:%M', time.localtime(result.timestamp))}")
        
        return results
    
    def manual_memory_save(self, content: str, category: str = "manual", 
                          importance: float = 0.5):
        """수동 메모리 저장"""
        memory_id = self.memory.store_memory(content, category, importance)
        print(f"메모리 저장 완료: {memory_id}")
        return memory_id
    
    def cleanup_memory(self, days: int = 60):
        """메모리 정리"""
        print(f"{days}일 이상 된 메모리 정리 중...")
        self.memory.cleanup_old_memories(days)
        print("메모리 정리 완료")
        
        return self.memory.get_stats()
    
    def interactive_mode(self):
        """대화형 모드"""
        print("\n🤖 통합 메모리 에이전트 시작")
        print("- 'exit' 또는 'quit': 종료")
        print("- '!tools': 도구 토글")
        print("- '!search <검색어>': 메모리 검색")
        print("- '!save <내용>': 수동 저장")
        print("- '!stats': 통계 조회")
        print("- '!cleanup': 메모리 정리")
        
        while True:
            try:
                user_input = input("\n> ").strip()
                
                if not user_input:
                    continue
                
                if user_input.lower() in ['exit', 'quit']:
                    print("👋 종료합니다")
                    break
                
                # 명령어 처리
                if user_input.startswith('!'):
                    self._handle_command(user_input)
                    continue
                
                # 일반 대화 처리
                result = self.process_user_input(user_input)
                print(f"\n💭 {result['response']}")
                
                if result.get("storage_result"):
                    storage_actions = result["storage_result"]["storage_actions"]
                    if storage_actions:
                        print(f"\n📝 자동 저장: {', '.join(storage_actions)}")
                
            except KeyboardInterrupt:
                print("\n\n👋 중단됨")
                break
            except Exception as e:
                print(f"\n❌ 오류: {e}")
    
    def _handle_command(self, command: str):
        """명령어 처리"""
        parts = command[1:].split(' ', 1)
        cmd = parts[0].lower()
        
        if cmd == 'tools':
            status = self.toggle_tools()
            print(f"🔧 도구: {'ON' if status else 'OFF'}")
        
        elif cmd == 'search' and len(parts) > 1:
            query = parts[1]
            self.search_memory(query)
        
        elif cmd == 'save' and len(parts) > 1:
            content = parts[1]
            self.manual_memory_save(content)
        
        elif cmd == 'stats':
            stats = self.get_memory_stats()
            print("📊 메모리 통계:")
            for key, value in stats.items():
                print(f"  {key}: {value}")
        
        elif cmd == 'cleanup':
            stats = self.cleanup_memory()
            print(f"정리 후 통계: {stats}")
        
        else:
            print("❓ 알 수 없는 명령어")
            print("사용 가능: !tools, !search <검색어>, !save <내용>, !stats, !cleanup")

def test_integration():
    """통합 시스템 테스트"""
    
    agent = IntegratedMemoryAgent()
    
    # 테스트 시나리오
    test_scenarios = [
        "안녕하세요, 제 이름은 이철수입니다",
        "AI-LEE 프로젝트를 진행하고 있어요",
        "내 이름이 뭐였죠?",
        "현재 진행중인 프로젝트가 뭐가 있나요?",
        "agent_runner.py 파일에 대해 설명해주세요"
    ]
    
    print("=== 통합 시스템 테스트 ===")
    
    for i, scenario in enumerate(test_scenarios, 1):
        print(f"\n[시나리오 {i}]")
        result = agent.process_user_input(scenario)
        
        print(f"질문: {scenario}")
        print(f"응답: {result['response'][:200]}...")
        print(f"메모리 사용: {result.get('memory_used', False)}")
        print(f"처리 시간: {result.get('processing_time', 0):.2f}초")
        
        time.sleep(2)  # 테스트 간 간격

if __name__ == "__main__":
    # 테스트 또는 대화형 모드 선택
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_integration()
    else:
        agent = IntegratedMemoryAgent()
        agent.interactive_mode()