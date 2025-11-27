#!/usr/bin/env python3
"""
Enhanced LLM Bridge - 개선된 LLM 호출 시스템
스트리밍, 적응형 토큰, 프로그레시브 응답을 통합한 완전한 솔루션
"""

import os
import time
import json
from typing import List, Dict, Any, Optional, Union
from openai import OpenAI
from streaming_response import StreamingLLM

# LM Studio 설정
BASE_URL = os.getenv("BASE_URL", os.getenv("AI_BASE_URL", "http://127.0.0.1:1234/v1"))
API_KEY = os.getenv("API_KEY", "lm-studio")
MODEL = os.getenv("AI_MODEL", "openai/gpt-oss-20b")

# 최적화된 기본값
DEFAULT_TEMPERATURE = 0.3
DEFAULT_TOP_P = 0.9
DEFAULT_MAX_TOKENS = 1024  # 2048에서 1024로 감소
DEFAULT_CHAT_MAX_TOKENS = 512  # 160에서 512로 증가

class EnhancedLLMBridge:
    """개선된 LLM 브릿지 클래스"""
    
    def __init__(self):
        self.client = OpenAI(base_url=BASE_URL, api_key=API_KEY)
        self.streaming_llm = StreamingLLM()
        self.call_history = []
        
    def adaptive_token_limit(self, query_length: int, is_chat: bool = False) -> int:
        """질문 길이와 모드에 따른 적응형 토큰 설정"""
        
        if is_chat:
            # 채팅 모드: 더 짧고 대화형
            if query_length < 30:
                return 128
            elif query_length < 100:
                return 256
            else:
                return 512
        else:
            # 일반 모드: 상세한 설명
            if query_length < 50:
                return 256
            elif query_length < 150:
                return 512
            elif query_length < 300:
                return 1024
            else:
                return 1536  # 최대값
    
    def smart_llm_call(self, messages: List[Dict[str, str]], 
                      is_chat: bool = False,
                      use_streaming: Optional[bool] = None,
                      use_progressive: bool = False,
                      timeout: int = 240) -> str:
        """
        스마트 LLM 호출 - 상황에 따라 최적의 방법 선택
        
        Args:
            messages: OpenAI 메시지 형식
            is_chat: 채팅 모드 여부
            use_streaming: 스트리밍 사용 여부 (None이면 자동 판단)
            use_progressive: 프로그레시브 응답 사용 여부
            timeout: 타임아웃 (초)
            
        Returns:
            str: LLM 응답
        """
        
        start_time = time.time()
        
        # 질문 분석
        query_length = sum(len(m.get('content', '')) for m in messages)
        adaptive_tokens = self.adaptive_token_limit(query_length, is_chat)
        
        # 스트리밍 자동 판단
        if use_streaming is None:
            # 긴 응답이 예상되면 스트리밍 사용
            use_streaming = adaptive_tokens > 512 and not is_chat
        
        print(f"[Smart LLM] 질문길이: {query_length}자, 예상토큰: {adaptive_tokens}, 스트리밍: {'ON' if use_streaming else 'OFF'}")
        
        try:
            if use_progressive and adaptive_tokens > 1024:
                # 프로그레시브 응답
                response = self.streaming_llm.progressive_response(messages, max_time=timeout)
                
            elif use_streaming:
                # 스트리밍 응답
                response = self.streaming_llm.stream_chat(
                    messages=messages,
                    max_tokens=adaptive_tokens,
                    show_progress=True
                )
                
            else:
                # 일반 응답 (빠른 채팅용)
                response = self._standard_call(messages, adaptive_tokens, is_chat)
            
            # 호출 이력 기록
            duration = time.time() - start_time
            self._record_call(messages, response, duration, adaptive_tokens, use_streaming)
            
            return response
            
        except Exception as e:
            print(f"[Smart LLM Error] {e}")
            
            # 폴백: 더 짧은 토큰으로 재시도
            if adaptive_tokens > 256:
                print("[Fallback] 토큰을 줄여서 재시도...")
                return self.smart_llm_call(
                    messages, is_chat=True, use_streaming=False, timeout=60
                )
            else:
                raise e
    
    def _standard_call(self, messages: List[Dict[str, str]], 
                      max_tokens: int, is_chat: bool) -> str:
        """표준 LLM 호출 (비스트리밍)"""
        
        response = self.client.chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=DEFAULT_TEMPERATURE,
            top_p=DEFAULT_TOP_P,
            max_tokens=max_tokens,
            frequency_penalty=0.4 if is_chat else 0.0,
            presence_penalty=0.6 if is_chat else 0.0,
            stream=False
        )
        
        content = response.choices[0].message.content or ""
        
        # 사용량 로깅
        usage = getattr(response, "usage", None)
        if usage:
            print(f"[Standard] {usage.prompt_tokens}→{usage.completion_tokens} tokens | {len(content)} chars")
        
        return content
    
    def _record_call(self, messages: List[Dict[str, str]], response: str, 
                    duration: float, tokens: int, streaming: bool):
        """호출 이력 기록"""
        
        self.call_history.append({
            "timestamp": time.time(),
            "query_length": sum(len(m.get('content', '')) for m in messages),
            "response_length": len(response),
            "duration": duration,
            "tokens_requested": tokens,
            "streaming_used": streaming,
            "speed_chars_per_sec": len(response) / duration if duration > 0 else 0
        })
        
        # 최근 10개만 유지
        if len(self.call_history) > 10:
            self.call_history = self.call_history[-10:]
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """성능 통계 반환"""
        
        if not self.call_history:
            return {"message": "No call history available"}
        
        recent_calls = self.call_history[-5:]  # 최근 5개
        
        avg_duration = sum(c["duration"] for c in recent_calls) / len(recent_calls)
        avg_speed = sum(c["speed_chars_per_sec"] for c in recent_calls) / len(recent_calls)
        streaming_ratio = sum(1 for c in recent_calls if c["streaming_used"]) / len(recent_calls)
        
        return {
            "total_calls": len(self.call_history),
            "avg_duration_sec": round(avg_duration, 2),
            "avg_speed_chars_per_sec": round(avg_speed, 0),
            "streaming_usage_ratio": f"{streaming_ratio*100:.0f}%",
            "recent_performance": "Good" if avg_speed > 50 else "Needs improvement"
        }

# 기존 호환성을 위한 래퍼 함수들
_enhanced_bridge = EnhancedLLMBridge()

def enhanced_lm_chat(messages: List[Dict[str, str]], 
                    is_chat: bool = False,
                    **kwargs) -> str:
    """향상된 lm_chat - 기존 API 호환"""
    return _enhanced_bridge.smart_llm_call(messages, is_chat=is_chat, **kwargs)

def call_llm_or_fail(messages: List[Dict[str, str]], *, is_chat: bool = False) -> str:
    """기존 agent_runner.py 호환성 유지"""
    return _enhanced_bridge.smart_llm_call(messages, is_chat=is_chat)

def get_llm_stats() -> Dict[str, Any]:
    """LLM 성능 통계 조회"""
    return _enhanced_bridge.get_performance_stats()

def demo_enhanced_bridge():
    """개선된 브릿지 데모"""
    print("=== Enhanced LLM Bridge 데모 ===")
    
    test_queries = [
        {
            "name": "간단한 인사",
            "messages": [{"role": "user", "content": "안녕하세요!"}],
            "is_chat": True,
            "expected": "빠른 응답"
        },
        {
            "name": "중간 질문", 
            "messages": [{"role": "user", "content": "AI-LEE 프로젝트가 무엇인가요?"}],
            "is_chat": False,
            "expected": "일반 응답"
        },
        {
            "name": "복잡한 분석",
            "messages": [{"role": "user", "content": "agent_runner.py의 call_llm_or_fail 함수를 완전히 분석하고, 모든 파라미터와 예외 처리, 그리고 성능 특성까지 자세히 설명해주세요."}],
            "is_chat": False,
            "use_progressive": True,
            "expected": "프로그레시브 응답"
        }
    ]
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n=== 테스트 {i}: {query['name']} ===")
        
        try:
            start = time.time()
            response = _enhanced_bridge.smart_llm_call(
                messages=query["messages"],
                is_chat=query["is_chat"],
                use_progressive=query.get("use_progressive", False)
            )
            duration = time.time() - start
            
            print(f"결과: {len(response)}자, {duration:.1f}초")
            print(f"예상: {query['expected']}")
            
        except Exception as e:
            print(f"오류: {e}")
    
    # 성능 통계
    print(f"\n=== 성능 통계 ===")
    stats = get_llm_stats()
    for key, value in stats.items():
        print(f"{key}: {value}")

if __name__ == "__main__":
    demo_enhanced_bridge()