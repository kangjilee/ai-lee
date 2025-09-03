#!/usr/bin/env python3
"""
Claude Code 진실 모드 통합 모듈
기존 agent_runner.py와 완벽 연동되는 증거 출력 시스템
"""

import json
import time
from typing import List, Dict, Any, Optional, Tuple
from truth_mode import TruthMode
from response_handler import ResponseHandler

class ClaudeTruthIntegration:
    """Claude Code와 진실 모드의 통합 클래스"""
    
    def __init__(self, agent_runner=None):
        self.truth = TruthMode()
        self.handler = ResponseHandler()
        self.agent_runner = agent_runner
        self.execution_log = []
    
    def process_user_query(self, query: str, enable_tools: bool = True) -> Dict[str, Any]:
        """
        사용자 질문을 진실 모드로 처리
        
        Args:
            query: 사용자 질문
            enable_tools: 도구 사용 허용 여부
            
        Returns:
            Dict: 처리 결과 전체 정보
        """
        start_time = time.time()
        
        # 1. 라우팅 분석
        routing = self.truth.route_query(query, enable_tools)
        
        # 2. 실행 로그 기록
        log_entry = {
            "timestamp": time.time(),
            "query": query,
            "routing": routing,
            "tools_enabled": enable_tools,
            "execution_path": []
        }
        
        # 3. 액션별 처리
        if routing["action"] == "refuse_with_template":
            response = self.truth.generate_no_tools_response(query)
            log_entry["execution_path"].append("template_response")
            tool_results = []
            
        elif routing["action"] == "use_tools":
            # 실제 도구 실행 (시뮬레이션)
            tool_results = self._execute_tools_simulation(query)
            log_entry["execution_path"].append("tools_executed")
            
            # LM Studio 호출로 메인 응답 생성 (시뮬레이션)
            main_response = self._generate_main_response(query, tool_results)
            
            # 근거 블록 추가
            evidence_block = self.truth.format_evidence_block(tool_results)
            response = main_response + evidence_block
            
            log_entry["execution_path"].append("evidence_added")
            
        else:  # answer_directly
            response = self._generate_direct_response(query)
            log_entry["execution_path"].append("direct_response")
            tool_results = []
        
        # 4. 결과 패키징
        duration = time.time() - start_time
        log_entry.update({
            "response_length": len(response),
            "duration_ms": int(duration * 1000),
            "tool_count": len(tool_results) if tool_results else 0
        })
        
        self.execution_log.append(log_entry)
        
        result = {
            "query": query,
            "response": response,
            "routing": routing,
            "tool_results": tool_results,
            "execution_time_ms": int(duration * 1000),
            "evidence_included": "근거" in response,
            "log_entry": log_entry
        }
        
        return result
    
    def _execute_tools_simulation(self, query: str) -> List[Dict[str, Any]]:
        """도구 실행 시뮬레이션 (실제 구현에서는 Claude Code 도구 호출)"""
        
        # 키워드 기반 도구 선택 시뮬레이션
        tools_to_run = []
        
        if any(kw in query.lower() for kw in ["목록", "구조", "list", "ls"]):
            tools_to_run.append({
                "tool": "list_dir",
                "command": "ls -la",
                "output": "workspace/\nextensions/\ntest_files/\nagent_runner.py\ntruth_mode.py\nllm_bridge.py"
            })
        
        if any(kw in query.lower() for kw in ["내용", "읽어", "cat", "read"]):
            tools_to_run.append({
                "tool": "read_file",
                "command": "cat agent_runner.py",
                "output": "#!/usr/bin/env python3\n# Agent Runner - Main execution module\n[... 1371 lines total ...]"
            })
        
        if any(kw in query.lower() for kw in ["크기", "size", "stat"]):
            tools_to_run.append({
                "tool": "file_stat", 
                "command": "stat -c%s agent_runner.py",
                "output": "45632 bytes"
            })
        
        # 기본 도구가 없으면 디렉토리 목록
        if not tools_to_run:
            tools_to_run.append({
                "tool": "default_ls",
                "command": "ls",
                "output": "agent_runner.py  truth_mode.py  llm_bridge.py  workspace/"
            })
        
        return tools_to_run
    
    def _generate_main_response(self, query: str, tool_results: List[Dict[str, Any]]) -> str:
        """LM Studio 호출로 메인 응답 생성 (시뮬레이션)"""
        
        # 실제로는 여기서 llm_bridge.py의 lm_chat() 호출
        # 시뮬레이션 응답
        if "목록" in query or "list" in query.lower():
            response = f"현재 디렉토리에는 다음 파일들이 있습니다:\n"
            for result in tool_results:
                if "output" in result:
                    files = result["output"].split("\n")
                    for file in files[:5]:  # 처음 5개만
                        if file.strip():
                            response += f"- {file.strip()}\n"
        
        elif "내용" in query or "read" in query.lower():
            response = "요청하신 파일의 내용은 다음과 같습니다:\n\n"
            response += "이 파일은 AI-LEE 시스템의 핵심 실행 모듈로, 다양한 도구와 LLM 호출을 관리합니다."
        
        else:
            response = f"'{query}' 질문에 대한 답변입니다.\n\n실행된 도구 결과를 바탕으로 정확한 정보를 제공드립니다."
        
        return response
    
    def _generate_direct_response(self, query: str) -> str:
        """일반적인 질문에 대한 직접 응답"""
        return f"'{query}' 질문은 파일시스템 접근이 불필요한 일반적인 질문입니다.\n\n[여기에 LM Studio가 생성한 일반 답변이 들어갑니다]"
    
    def get_execution_stats(self) -> Dict[str, Any]:
        """실행 통계"""
        if not self.execution_log:
            return {"total_queries": 0}
        
        total = len(self.execution_log)
        fs_queries = sum(1 for log in self.execution_log if log["routing"]["fs_required"])
        template_responses = sum(1 for log in self.execution_log 
                               if "template_response" in log["execution_path"])
        tools_executed = sum(1 for log in self.execution_log 
                           if "tools_executed" in log["execution_path"])
        
        avg_duration = sum(log["duration_ms"] for log in self.execution_log) / total
        
        return {
            "total_queries": total,
            "fs_queries": fs_queries,
            "template_responses": template_responses,
            "tools_executed": tools_executed,
            "avg_duration_ms": int(avg_duration),
            "fs_ratio": f"{fs_queries/total*100:.1f}%" if total > 0 else "0%",
            "tool_usage_ratio": f"{tools_executed/total*100:.1f}%" if total > 0 else "0%"
        }
    
    def export_execution_log(self, filepath: str):
        """실행 로그 내보내기"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.execution_log, f, indent=2, ensure_ascii=False)
        
        print(f"실행 로그가 {filepath}에 저장되었습니다. (총 {len(self.execution_log)}개 항목)")

def demo_integration():
    """통합 시스템 데모"""
    integration = ClaudeTruthIntegration()
    
    print("=== Claude Code 진실 모드 통합 데모 ===")
    
    # 테스트 질문들
    test_queries = [
        ("현재 디렉토리 구조를 보여주세요", True),
        ("agent_runner.py 파일 내용을 읽어주세요", True),
        ("현재 디렉토리 목록을 알려주세요", False),  # 도구 비활성화
        ("Python의 기본 문법을 설명해주세요", True),
        ("workspace 폴더에 뭐가 있나요?", True)
    ]
    
    for i, (query, enable_tools) in enumerate(test_queries, 1):
        print(f"\n=== 테스트 {i} ===")
        print(f"질문: {query}")
        print(f"도구 허용: {'Y' if enable_tools else 'N'}")
        
        result = integration.process_user_query(query, enable_tools)
        
        print(f"라우팅: {result['routing']['action']}")
        print(f"실행시간: {result['execution_time_ms']}ms")
        print(f"근거 포함: {'Y' if result['evidence_included'] else 'N'}")
        print(f"응답 길이: {len(result['response'])} 문자")
        
        if result["evidence_included"]:
            print("응답 (처음 200자):", result["response"][:200] + "...")
        else:
            print("응답 (처음 150자):", result["response"][:150] + "...")
    
    # 최종 통계
    print("\n=== 실행 통계 ===")
    stats = integration.get_execution_stats()
    for key, value in stats.items():
        print(f"{key}: {value}")
    
    # 로그 내보내기
    integration.export_execution_log("execution_log.json")

if __name__ == "__main__":
    demo_integration()