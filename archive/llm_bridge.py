#!/usr/bin/env python3
"""
LLM Bridge - LM Studio 서버를 직접 호출하는 래퍼
우리 시스템과 LM Studio 간의 완벽한 통합을 위한 브릿지 모듈
"""

import os
import time
import json
from typing import List, Dict, Any, Optional, Union
from openai import OpenAI

# LM Studio 설정 (환경변수 우선, 기본값 제공)
BASE_URL = os.getenv("BASE_URL", os.getenv("AI_BASE_URL", "http://127.0.0.1:1234/v1"))
API_KEY = os.getenv("API_KEY", "lm-studio")
MODEL = os.getenv("AI_MODEL", "openai/gpt-oss-20b")

# PC 사양 최적화된 기본값 (RTX 3080 12GB, 32GB RAM)
DEFAULT_TEMPERATURE = float(os.getenv("AI_TEMPERATURE", "0.3"))
DEFAULT_TOP_P = float(os.getenv("AI_CHAT_TOP_P", "0.9"))
DEFAULT_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "2048"))  # 증가
DEFAULT_CHAT_MAX_TOKENS = int(os.getenv("AI_CHAT_MAX_TOKENS", "160"))

# OpenAI 클라이언트 초기화
CLIENT = OpenAI(base_url=BASE_URL, api_key=API_KEY)

def lm_chat(messages: List[Dict[str, str]], 
           model: str = None,
           temperature: float = None,
           top_p: float = None, 
           top_k: Optional[int] = None,
           max_tokens: int = None,
           stop: Optional[Union[str, List[str]]] = None,
           stream: bool = False,
           is_chat: bool = True) -> str:
    """
    LM Studio 서버를 직접 호출하는 통합 래퍼 함수
    
    Args:
        messages: OpenAI 형식의 메시지 배열
        model: 모델명 (기본값: 환경변수 설정)
        temperature: 온도 (0.0-2.0)
        top_p: Top-p 샘플링 (0.0-1.0)
        top_k: Top-k 샘플링 (선택사항)
        max_tokens: 최대 토큰 수
        stop: 중지 시퀀스
        stream: 스트리밍 여부
        is_chat: 채팅 모드 여부 (토큰 제한 구분용)
    
    Returns:
        str: LLM 응답 텍스트
    """
    
    # 기본값 설정
    if model is None:
        model = MODEL
    if temperature is None:
        temperature = DEFAULT_TEMPERATURE
    if top_p is None:
        top_p = DEFAULT_TOP_P
    if max_tokens is None:
        max_tokens = DEFAULT_CHAT_MAX_TOKENS if is_chat else DEFAULT_MAX_TOKENS
    
    # API 호출 파라미터 구성
    args = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "stream": stream
    }
    
    # 선택적 파라미터 추가
    if top_k is not None:
        args["top_k"] = top_k
    if stop is not None:
        args["stop"] = stop
    
    # 호출 시작 시간 기록
    start_time = time.time()
    
    try:
        # LM Studio 서버 호출
        response = CLIENT.chat.completions.create(**args)
        
        # 응답 처리
        if stream:
            # 스트리밍 모드 (향후 구현)
            content = ""
            for chunk in response:
                if chunk.choices[0].delta.content:
                    content += chunk.choices[0].delta.content
            return content
        else:
            # 일반 모드
            content = response.choices[0].message.content or ""
            
            # 성능 로깅
            duration = (time.time() - start_time) * 1000
            usage = getattr(response, "usage", None)
            if usage:
                print(f"[LLM] {int(duration)}ms | {usage.prompt_tokens}→{usage.completion_tokens} tokens | {len(content)} chars")
            
            return content
            
    except Exception as e:
        print(f"[LLM] Error calling LM Studio: {e}")
        raise

def lm_health_check(timeout: float = 5.0) -> tuple[bool, Optional[str]]:
    """
    LM Studio 서버 상태 확인
    
    Returns:
        tuple: (온라인 여부, 오류 메시지)
    """
    try:
        import requests
        
        # 모델 목록 요청으로 서버 상태 확인
        url = f"{BASE_URL}/models" if BASE_URL.endswith("/v1") else f"{BASE_URL}/v1/models"
        response = requests.get(url, timeout=timeout)
        
        if response.ok:
            data = response.json()
            if data.get("data"):
                return True, None
            else:
                return False, "No models available"
        else:
            return False, f"HTTP {response.status_code}"
            
    except Exception as e:
        return False, str(e)

def lm_continue_response(messages: List[Dict[str, str]], 
                        partial_response: str,
                        **kwargs) -> str:
    """
    끊김 방지: 부분 응답을 이어서 완성
    
    Args:
        messages: 원본 메시지
        partial_response: 끊긴 응답
        **kwargs: lm_chat에 전달할 추가 파라미터
    
    Returns:
        str: 완성된 응답
    """
    # [CONTINUE] 프롬프트 구성
    continue_messages = messages + [
        {"role": "assistant", "content": partial_response},
        {"role": "user", "content": "[CONTINUE]"}
    ]
    
    # 이어서 생성
    continuation = lm_chat(continue_messages, **kwargs)
    
    # 부분 응답 + 연속 응답 결합
    return partial_response + continuation

# 기존 코드와의 호환성을 위한 별칭
def call_llm_or_fail(messages: List[Dict[str, str]], *, is_chat: bool = False) -> str:
    """
    기존 agent_runner.py의 call_llm_or_fail 함수와 호환되는 래퍼
    """
    return lm_chat(messages, is_chat=is_chat)

# 모듈 초기화 시 연결 상태 확인
if __name__ == "__main__":
    print("=== LLM Bridge 초기화 ===")
    print(f"Base URL: {BASE_URL}")
    print(f"Model: {MODEL}")
    
    is_online, error = lm_health_check()
    if is_online:
        print("✅ LM Studio 연결 성공")
        
        # 간단한 테스트
        test_messages = [{"role": "user", "content": "안녕하세요"}]
        try:
            response = lm_chat(test_messages, max_tokens=20)
            print(f"✅ 테스트 응답: {response[:50]}...")
        except Exception as e:
            print(f"❌ 테스트 실패: {e}")
    else:
        print(f"❌ LM Studio 연결 실패: {error}")