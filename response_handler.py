#!/usr/bin/env python3
"""
응답 핸들러 - 진실 모드 템플릿 응답 시스템
도구 비활성화 시 환각 방지 템플릿 구현
"""

import os
from truth_mode import TruthMode
from typing import Dict, Any, List, Optional
from context_builder import build_previous_context
from memory.memory_store import MemoryStore

class ResponseHandler:
    """진실 모드 응답 처리 핸들러"""
    
    def __init__(self, memory_store: MemoryStore = None):
        self.truth = TruthMode()
        self.response_history = []
        self.memory_store = memory_store
    
    def handle_query(self, query: str, tools_enabled: bool = True, 
                    tool_results: Optional[List[Dict[str, Any]]] = None) -> str:
        """
        질문 처리 및 적절한 응답 생성
        
        Args:
            query: 사용자 질문
            tools_enabled: 도구 사용 가능 여부
            tool_results: 도구 실행 결과 (있는 경우)
            
        Returns:
            str: 최종 응답
        """
        # 1. 라우팅 분석
        routing = self.truth.route_query(query, tools_enabled)
        
        # 2. 응답 생성
        if routing["action"] == "refuse_with_template":
            response = self.truth.generate_no_tools_response(query)
            
        elif routing["action"] == "use_tools":
            if tool_results:
                # 도구 결과가 있는 경우 - 정상 응답 + 근거 블록
                response = self._generate_tools_response(query, tool_results)
            else:
                # 도구 결과가 없는 경우 - 도구 실행 필요 알림
                response = f"질문: '{query}'\n\n이 질문은 파일시스템 접근이 필요합니다. 적절한 도구(Read, Glob, Bash 등)를 실행한 후 결과를 제공해주세요."
                
        else:  # answer_directly
            response = "이 질문은 파일시스템 접근이 불필요한 일반적인 질문입니다. 직접 답변 가능합니다."
        
        # 3. 응답 이력 저장
        self.response_history.append({
            "query": query,
            "tools_enabled": tools_enabled,
            "routing": routing,
            "response_length": len(response),
            "has_evidence": "근거" in response
        })
        
        return response
    
    def _generate_tools_response(self, query: str, tool_results: List[Dict[str, Any]]) -> str:
        """도구 실행 결과를 포함한 응답 생성"""
        
        # 메인 응답 (실제로는 LM Studio가 생성)
        main_response = f"질문 '{query}'에 대한 응답:\n\n[여기에 LM Studio가 생성한 실제 응답이 들어갑니다]"
        
        # 근거 블록 추가
        evidence_block = self.truth.format_evidence_block(tool_results)
        
        return main_response + evidence_block
    
    def build_conversation_context(self, query: str) -> str:
        """대화 컨텍스트 구성 (메모리 기반)"""
        if not self.memory_store:
            return ""
        
        try:
            # 컨텍스트 빌더를 사용한 이전 맥락 구성
            context = build_previous_context(self.memory_store, token_limit=600)
            
            if context:
                return f"[이전 맥락]\n{context}\n\n[현재 질문]\n{query}"
            else:
                return query
                
        except Exception as e:
            print(f"[ResponseHandler] 컨텍스트 구성 실패: {e}")
            return query

def make_evidence_block(paths: Dict[str, str]) -> str:
    """EVIDENCE 블록 생성 헬퍼"""
    if not paths:
        return ""
    
    lines = ["[EVIDENCE]"]
    for key, path in paths.items():
        if path and os.path.exists(path):
            lines.append(f"- {key}: {path}")
        elif path:
            lines.append(f"- {key}: {path} [MISSING]")
    
    return "\n".join(lines) if len(lines) > 1 else ""
    
    def validate_last_response(self, expected_tools_enabled: bool = True) -> Dict[str, Any]:
        """마지막 응답 검증"""
        if not self.response_history:
            return {"valid": False, "reason": "No response history"}
        
        last_entry = self.response_history[-1]
        query = last_entry["query"]
        tools_enabled = last_entry["tools_enabled"]
        
        # 실제 응답은 없으므로 시뮬레이션
        simulated_response = "확인할 수 없습니다" if not tools_enabled else "근거: 실행결과"
        
        return self.truth.validate_response(simulated_response, query, tools_enabled)
    
    def get_stats(self) -> Dict[str, Any]:
        """응답 통계"""
        if not self.response_history:
            return {"total": 0}
        
        total = len(self.response_history)
        fs_required = sum(1 for h in self.response_history if h["routing"]["fs_required"])
        template_used = sum(1 for h in self.response_history if h["routing"]["action"] == "refuse_with_template")
        tools_used = sum(1 for h in self.response_history if h["routing"]["action"] == "use_tools")
        
        return {
            "total": total,
            "fs_required": fs_required,
            "template_used": template_used,
            "tools_used": tools_used,
            "fs_ratio": fs_required / total * 100,
            "template_ratio": template_used / total * 100 if total > 0 else 0
        }

def demo_response_handling():
    """응답 처리 데모"""
    handler = ResponseHandler()
    
    print("=== 응답 처리 데모 ===")
    
    # 1. 도구 비활성화 + FS 필요한 질문
    print("\n1. 도구 OFF + FS 질문")
    response1 = handler.handle_query("현재 디렉토리 목록을 보여주세요", tools_enabled=False)
    print("응답:", response1[:150] + "...")
    
    # 2. 도구 활성화 + FS 필요한 질문 (도구 결과 있음)
    print("\n2. 도구 ON + FS 질문 + 결과")
    mock_results = [
        {"tool": "list_dir", "output": "workspace/\nextensions/\ntest_files/\nagent_runner.py"}
    ]
    response2 = handler.handle_query("현재 디렉토리 목록을 보여주세요", 
                                   tools_enabled=True, tool_results=mock_results)
    print("응답:", response2[:150] + "...")
    
    # 3. 일반 질문
    print("\n3. 일반 질문")
    response3 = handler.handle_query("Python의 장점은 무엇인가요?", tools_enabled=True)
    print("응답:", response3)
    
    # 4. 통계
    print("\n=== 통계 ===")
    stats = handler.get_stats()
    for key, value in stats.items():
        print(f"{key}: {value}")

if __name__ == "__main__":
    demo_response_handling()