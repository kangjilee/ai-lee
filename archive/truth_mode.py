#!/usr/bin/env python3
"""
진실 모드 + 툴 강제 + 증거제시 시스템
Claude Code 지시문 구현

정책:
1. 파일/디렉토리/코드 관련 질문은 반드시 도구 사용 검증
2. LM Studio 두뇌 유지 (기존 설정 그대로)
3. 증거 출력 의무 (도구 결과를 "근거 블록"에 제시)
"""

import re
from typing import List, Dict, Any, Tuple, Optional

class TruthMode:
    """진실 모드 핵심 클래스"""
    
    def __init__(self):
        # FS 관련 키워드 (한글/영어 혼용)
        self.fs_keywords = [
            "디렉토리", "폴더", "파일", "구조", "목록", "내용", "크기", 
            "존재", "경로", "코드", "삭제", "복사", "열어", "생성",
            "list", "ls", "cat", "open", "read", "write", "dir", 
            "path", "file", "directory", "folder", "structure"
        ]
        
        # 도구 비활성화 템플릿
        self.no_tools_template = """요청: "{query}"

지금은 도구 사용이 비활성화되어 실제 파일시스템을 확인할 수 없습니다.
- 가능 작업: 개념 설명, 절차 안내, 다음에 어떤 도구를 써야 하는지 가이드
- 불가 작업: 현재 디렉토리 구조/파일 내용/코드 존재 여부 단정

도구 사용(Y)을 허용하면, 실측 결과와 근거(목록/샘플 코드)를 붙여 정확히 보고하겠습니다."""

    def needs_fs(self, query: str) -> bool:
        """
        FS 접근이 필요한 질문인지 판단
        
        Args:
            query: 사용자 질문
            
        Returns:
            bool: FS 접근 필요 여부
        """
        q = query.lower()
        return any(keyword.lower() in q for keyword in self.fs_keywords)
    
    def route_query(self, query: str, tools_enabled: bool) -> Dict[str, Any]:
        """
        질문 분류 및 라우팅
        
        Args:
            query: 사용자 질문
            tools_enabled: 도구 사용 가능 여부
            
        Returns:
            Dict: 라우팅 정보
        """
        fs_required = self.needs_fs(query)
        
        return {
            "fs_required": fs_required,
            "tools_enabled": tools_enabled,
            "action": "use_tools" if (fs_required and tools_enabled) else 
                     "refuse_with_template" if fs_required else "answer_directly",
            "template_needed": fs_required and not tools_enabled
        }
    
    def generate_no_tools_response(self, query: str) -> str:
        """
        도구 비활성화 시 템플릿 응답 생성
        
        Args:
            query: 사용자 질문
            
        Returns:
            str: 템플릿 응답
        """
        return self.no_tools_template.format(query=query)
    
    def truth_mode_guard(self, query: str, tools_allowed: bool = False) -> str:
        """
        Truth 모드 가드 - 도구/FS 비허용일 때 추측 금지
        
        Args:
            query: 사용자 질문
            tools_allowed: 도구 사용 허용 여부
            
        Returns:
            str: Truth 모드 응답
        """
        if self.needs_fs(query) and not tools_allowed:
            return """도구 없이 확인은 불가합니다. (Truth Mode)

이 질문은 파일시스템 접근이 필요하지만 현재 도구 사용이 비활성화되어 있습니다.
추측이나 가정으로 답변하는 대신, 정확한 확인을 위해 도구 사용이 필요합니다.

도구 사용을 허용하시겠습니까? (y/n)"""
        
        return ""  # Truth 모드 가드 불필요
    
    def format_evidence_block(self, tool_results: List[Dict[str, Any]]) -> str:
        """
        도구 결과를 근거 블록으로 포맷팅
        
        Args:
            tool_results: 도구 실행 결과 리스트
            
        Returns:
            str: 포맷된 근거 블록
        """
        if not tool_results:
            return ""
        
        evidence = ["", "### 🔍 근거 (실제 도구 실행 결과)", ""]
        
        for i, result in enumerate(tool_results, 1):
            tool_name = result.get("tool", "Unknown")
            output = result.get("output", "No output")
            
            evidence.append(f"**{i}. {tool_name} 실행결과:**")
            evidence.append(f"```")
            evidence.append(str(output)[:500] + ("..." if len(str(output)) > 500 else ""))
            evidence.append(f"```")
            evidence.append("")
        
        return "\n".join(evidence)
    
    def validate_response(self, response: str, query: str, tools_enabled: bool) -> Dict[str, bool]:
        """
        응답 검증 (헬스체크용)
        
        Args:
            response: 생성된 응답
            query: 원본 질문
            tools_enabled: 도구 사용 가능 여부
            
        Returns:
            Dict: 검증 결과
        """
        fs_required = self.needs_fs(query)
        
        if not fs_required:
            return {"valid": True, "reason": "FS not required"}
        
        if not tools_enabled:
            # 도구 비활성화 시 검증
            has_refuse_message = "확인할 수 없습니다" in response
            has_no_specific_paths = not any(path in response for path in 
                                          ["workspace/", "extensions/", "C:\\", "/home/"])
            
            return {
                "valid": has_refuse_message and has_no_specific_paths,
                "has_refuse_message": has_refuse_message,
                "has_no_specific_paths": has_no_specific_paths,
                "reason": "Template validation for tools_disabled"
            }
        else:
            # 도구 활성화 시 검증
            has_evidence_block = "근거" in response or "실행결과" in response
            
            return {
                "valid": has_evidence_block,
                "has_evidence_block": has_evidence_block,
                "reason": "Evidence block validation for tools_enabled"
            }

def demo_routing():
    """라우팅 로직 데모"""
    truth = TruthMode()
    
    test_queries = [
        "현재 디렉토리 구조를 알려주세요",
        "agent_runner.py 파일 내용을 보여주세요", 
        "Python에서 리스트를 어떻게 사용하나요?",
        "workspace 폴더에 뭐가 있나요?",
        "머신러닝의 기본 개념을 설명해주세요"
    ]
    
    print("=== 진실 모드 라우팅 데모 ===")
    
    for query in test_queries:
        print(f"\n질문: {query}")
        
        # 도구 비활성화 시
        route_off = truth.route_query(query, tools_enabled=False)
        print(f"도구 OFF: {route_off['action']}")
        
        # 도구 활성화 시  
        route_on = truth.route_query(query, tools_enabled=True)
        print(f"도구 ON: {route_on['action']}")
        
        if route_off["template_needed"]:
            print("템플릿 응답 예시:")
            print(truth.generate_no_tools_response(query)[:100] + "...")

if __name__ == "__main__":
    demo_routing()