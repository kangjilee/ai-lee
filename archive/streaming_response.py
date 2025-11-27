#!/usr/bin/env python3
"""
스트리밍 응답 시스템
실시간으로 응답 생성 진행상황을 표시하는 개선된 LLM 호출
"""

import time
import sys
from typing import List, Dict, Any, Optional, Iterator
from pathlib import Path

# 기존 모듈 import
sys.path.append(str(Path(__file__).parent))
from llm_bridge import BASE_URL, API_KEY, MODEL
from openai import OpenAI

class StreamingLLM:
    """스트리밍 LLM 응답 처리 클래스"""
    
    def __init__(self):
        self.client = OpenAI(base_url=BASE_URL, api_key=API_KEY)
        self.progress_interval = 100  # 100자마다 진행 표시
    
    def adaptive_token_limit(self, query_length: int) -> int:
        """질문 길이에 따른 적응형 토큰 설정"""
        if query_length < 50:
            return 256      # 간단한 질문
        elif query_length < 150:
            return 512      # 보통 질문
        elif query_length < 300:
            return 1024     # 복잡한 질문
        else:
            return 1536     # 매우 복잡한 질문
    
    def stream_chat(self, messages: List[Dict[str, str]], 
                   max_tokens: Optional[int] = None,
                   temperature: float = 0.3,
                   show_progress: bool = True) -> str:
        """
        스트리밍으로 LLM 응답 생성
        
        Args:
            messages: OpenAI 형식 메시지
            max_tokens: 최대 토큰 수 (None이면 자동 설정)
            temperature: 온도 설정
            show_progress: 진행 표시 여부
            
        Returns:
            str: 완성된 응답
        """
        
        # 적응형 토큰 설정
        if max_tokens is None:
            query_length = sum(len(m.get('content', '')) for m in messages)
            max_tokens = self.adaptive_token_limit(query_length)
        
        if show_progress:
            print(f"[AI 응답 생성 중] 예상 길이: ~{max_tokens*2} 문자", end="", flush=True)
        
        start_time = time.time()
        content = ""
        chunk_count = 0
        
        try:
            response = self.client.chat.completions.create(
                model=MODEL,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                top_p=0.9,
                stream=True  # 스트리밍 활성화
            )
            
            for chunk in response:
                if chunk.choices[0].delta.content:
                    chunk_content = chunk.choices[0].delta.content
                    content += chunk_content
                    chunk_count += 1
                    
                    # 진행 표시
                    if show_progress:
                        # 100자마다 점 표시
                        if len(content) % self.progress_interval == 0:
                            print(".", end="", flush=True)
                        
                        # 500자마다 상태 표시
                        if len(content) % 500 == 0 and len(content) > 0:
                            elapsed = time.time() - start_time
                            speed = len(content) / elapsed if elapsed > 0 else 0
                            print(f"\n[{len(content)}자/{elapsed:.1f}초] 속도: {speed:.0f}자/초", end="", flush=True)
            
            # 완료 표시
            total_time = time.time() - start_time
            if show_progress:
                print(f"\n[완료] {len(content)}자를 {total_time:.1f}초에 생성 (평균 {len(content)/total_time:.0f}자/초)")
            
            return content
            
        except Exception as e:
            if show_progress:
                print(f"\n[오류] {e}")
            raise
    
    def progressive_response(self, messages: List[Dict[str, str]], 
                           max_time: int = 120) -> str:
        """
        프로그레시브 응답: 시간 제한 내에서 점진적으로 응답 생성
        
        Args:
            messages: 메시지 배열
            max_time: 최대 허용 시간 (초)
            
        Returns:
            str: 최종 응답
        """
        
        print("=== 프로그레시브 응답 시스템 ===")
        
        # 1단계: 빠른 요약 (30초 내, 256토큰)
        print("\n[1단계] 빠른 요약 생성 중...")
        start_stage1 = time.time()
        
        try:
            quick_response = self.stream_chat(
                messages=messages,
                max_tokens=256,
                show_progress=True
            )
            
            stage1_time = time.time() - start_stage1
            print(f"[1단계 완료] {len(quick_response)}자, {stage1_time:.1f}초")
            
            # 응답 품질 평가
            if self._should_continue(quick_response, stage1_time, max_time):
                print("\n[2단계] 상세 설명 생성 중...")
                
                # 이어쓰기용 메시지 구성
                continue_messages = messages + [
                    {"role": "assistant", "content": quick_response},
                    {"role": "user", "content": "더 자세히 설명해주세요."}
                ]
                
                # 2단계: 상세 설명 (남은 시간, 768토큰)
                remaining_time = max_time - stage1_time
                detailed_response = self.stream_chat(
                    messages=continue_messages,
                    max_tokens=768,
                    show_progress=True
                )
                
                # 응답 결합
                final_response = quick_response + "\n\n" + detailed_response
                total_time = time.time() - start_stage1
                
                print(f"[최종 완료] {len(final_response)}자, 총 {total_time:.1f}초")
                return final_response
            
            else:
                print("[1단계만으로 충분] 빠른 응답으로 완료")
                return quick_response
                
        except Exception as e:
            print(f"[프로그레시브 응답 오류] {e}")
            # 폴백: 일반 응답
            return self.stream_chat(messages, max_tokens=512)
    
    def _should_continue(self, response: str, elapsed_time: float, max_time: int) -> bool:
        """2단계 진행 여부 판단"""
        
        # 시간 여유가 충분한가?
        if elapsed_time > max_time * 0.5:  # 절반 이상 소요되면 중단
            return False
        
        # 응답이 불충분한가?
        if len(response) < 200:  # 너무 짧으면 계속
            return True
            
        # 불완전하게 끝나는가?
        incomplete_endings = ['...', '입니다', '됩니다', '있습니다']
        if any(response.strip().endswith(ending) for ending in incomplete_endings):
            return True
            
        return False

def test_streaming_system():
    """스트리밍 시스템 테스트"""
    print("=== 스트리밍 LLM 테스트 ===")
    
    streaming_llm = StreamingLLM()
    
    test_cases = [
        {
            "name": "간단한 질문",
            "messages": [{"role": "user", "content": "안녕하세요!"}],
            "expected_speed": "빠름"
        },
        {
            "name": "보통 질문", 
            "messages": [{"role": "user", "content": "AI-LEE 프로젝트에 대해 간단히 설명해주세요."}],
            "expected_speed": "보통"
        },
        {
            "name": "복잡한 질문",
            "messages": [{"role": "user", "content": "agent_runner.py 파일의 call_llm_or_fail 함수가 어떻게 작동하는지 상세히 분석해주세요."}],
            "expected_speed": "느림"
        }
    ]
    
    results = []
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n=== 테스트 {i}: {test_case['name']} ===")
        
        start_time = time.time()
        try:
            # 스트리밍 응답 테스트
            response = streaming_llm.stream_chat(test_case["messages"])
            
            # 결과 기록
            duration = time.time() - start_time
            results.append({
                "test": test_case["name"],
                "length": len(response),
                "duration": duration,
                "speed": len(response) / duration if duration > 0 else 0,
                "success": True
            })
            
            print(f"결과: {len(response)}자, {duration:.1f}초, {len(response)/duration:.0f}자/초")
            
        except Exception as e:
            print(f"오류: {e}")
            results.append({
                "test": test_case["name"],
                "error": str(e),
                "success": False
            })
    
    # 프로그레시브 응답 테스트
    print(f"\n=== 프로그레시브 응답 테스트 ===")
    try:
        progressive_messages = [{"role": "user", "content": "AI-LEE 프로젝트의 전체 구조와 주요 컴포넌트들을 자세히 설명해주세요."}]
        progressive_result = streaming_llm.progressive_response(progressive_messages)
        
        print(f"프로그레시브 결과: {len(progressive_result)}자")
        results.append({
            "test": "Progressive Response",
            "length": len(progressive_result),
            "success": True
        })
        
    except Exception as e:
        print(f"프로그레시브 오류: {e}")
        results.append({
            "test": "Progressive Response", 
            "error": str(e),
            "success": False
        })
    
    # 결과 요약
    print(f"\n=== 테스트 결과 요약 ===")
    successful = sum(1 for r in results if r.get("success", False))
    print(f"성공률: {successful}/{len(results)} ({successful/len(results)*100:.0f}%)")
    
    return results

if __name__ == "__main__":
    test_streaming_system()