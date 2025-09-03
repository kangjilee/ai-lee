#!/usr/bin/env python3
"""
위험지점 분석 및 즉시 패치안
LM Studio 통합 후 보안 및 안정성 강화 방안
"""

# 위험지점 1: 토큰 초과로 인한 응답 잘림
def patch_token_overflow_prevention():
    """토큰 초과 방지 패치"""
    return """
# agent_runner.py에 추가할 코드
def check_and_continue_response(response: str, original_messages: list, max_retries: int = 2) -> str:
    '''응답 잘림 감지 및 자동 이어쓰기'''
    if not response or response.endswith(('...', '<|', '###')):
        print("[WARNING] Response appears truncated, attempting continuation...")
        
        for attempt in range(max_retries):
            try:
                continue_messages = original_messages + [
                    {"role": "assistant", "content": response},
                    {"role": "user", "content": "[CONTINUE]"}
                ]
                continuation = call_llm_or_fail(continue_messages, is_chat=False)
                response += continuation
                
                if not continuation.endswith(('...', '<|', '###')):
                    break
            except Exception as e:
                print(f"[ERROR] Continuation attempt {attempt+1} failed: {e}")
                break
    
    return response

# 사용법: call_llm_or_fail 호출 후 적용
# response = call_llm_or_fail(messages, is_chat=False)  
# response = check_and_continue_response(response, messages)
"""

# 위험지점 2: 네트워크 재시도 미흡
def patch_network_retry_logic():
    """네트워크 연결 재시도 로직 강화"""
    return """
# llm_bridge.py에 추가할 코드
import time
import random
from functools import wraps

def retry_on_network_error(max_retries=3, backoff_factor=2):
    '''네트워크 오류 시 지수 백오프로 재시도하는 데코레이터'''
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    # 네트워크 관련 오류만 재시도
                    error_msg = str(e).lower()
                    if any(keyword in error_msg for keyword in 
                           ['connection', 'timeout', 'network', 'unreachable', 'refused']):
                        
                        if attempt < max_retries - 1:
                            wait_time = (backoff_factor ** attempt) + random.uniform(0, 1)
                            print(f"[RETRY] Attempt {attempt+1} failed: {e}")
                            print(f"[RETRY] Waiting {wait_time:.1f}s before retry...")
                            time.sleep(wait_time)
                            continue
                    
                    # 네트워크 오류가 아니면 즉시 실패
                    raise e
            
            # 모든 재시도 실패
            raise last_exception
        return wrapper
    return decorator

# 적용 예시:
@retry_on_network_error(max_retries=3)
def lm_chat_with_retry(messages, **kwargs):
    return lm_chat(messages, **kwargs)
"""

# 위험지점 3: 스톱 시퀀스 충돌
def patch_stop_sequence_conflicts():
    """스톱 시퀀스 충돌 방지"""
    return """
# llm_bridge.py에 수정할 코드
def sanitize_stop_sequences(stop_sequences):
    '''LM Studio와 충돌하지 않는 안전한 스톱 시퀀스 필터링'''
    if not stop_sequences:
        return None
    
    # LM Studio 내장 스톱 시퀀스와 충돌 가능한 것들 제거
    dangerous_stops = ['<|', '###', '```', '[INST]', '[/INST]', '<s>', '</s>']
    
    if isinstance(stop_sequences, str):
        stop_sequences = [stop_sequences]
    
    # 안전한 스톱 시퀀스만 필터링
    safe_stops = [stop for stop in stop_sequences if stop not in dangerous_stops]
    
    # 너무 짧은 스톱 시퀀스 제거 (우발적 매칭 방지)
    safe_stops = [stop for stop in safe_stops if len(stop) >= 2]
    
    return safe_stops if safe_stops else None

# lm_chat 함수에서 사용:
# if stop is not None:
#     args["stop"] = sanitize_stop_sequences(stop)
"""

# 위험지점 4: 메모리 부족으로 인한 크래시
def patch_memory_management():
    """메모리 사용량 모니터링 및 관리"""
    return """
# 새 파일: utils/memory_monitor.py
import psutil
import gc
import os

class MemoryMonitor:
    '''시스템 메모리 사용량 모니터링 및 관리'''
    
    def __init__(self, warning_threshold=0.85, critical_threshold=0.95):
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
    
    def get_memory_usage(self):
        '''현재 메모리 사용률 반환'''
        return psutil.virtual_memory().percent / 100.0
    
    def check_memory_status(self):
        '''메모리 상태 확인 및 경고'''
        usage = self.get_memory_usage()
        
        if usage > self.critical_threshold:
            print(f"[CRITICAL] Memory usage: {usage:.1%} - Emergency cleanup needed!")
            self.emergency_cleanup()
            return "critical"
        elif usage > self.warning_threshold:
            print(f"[WARNING] Memory usage: {usage:.1%} - Consider cleanup")
            return "warning"
        else:
            return "normal"
    
    def emergency_cleanup(self):
        '''응급 메모리 정리'''
        print("[CLEANUP] Running emergency garbage collection...")
        gc.collect()
        
        # 대화 히스토리 축약
        if hasattr(self, 'agent_runner') and self.agent_runner:
            if hasattr(self.agent_runner, 'chat_history'):
                if len(self.agent_runner.chat_history) > 20:
                    # 최근 10개만 유지
                    self.agent_runner.chat_history = self.agent_runner.chat_history[-10:]
                    print("[CLEANUP] Chat history trimmed to last 10 entries")

# 사용법: LLM 호출 전 메모리 체크
monitor = MemoryMonitor()
if monitor.check_memory_status() == "critical":
    print("Skipping LLM call due to memory constraints")
"""

# 위험지점 5: 긴 응답으로 인한 타임아웃
def patch_timeout_handling():
    """타임아웃 처리 개선"""
    return """
# llm_bridge.py에 추가할 코드
import signal
from contextlib import contextmanager

@contextmanager
def timeout_context(seconds):
    '''지정된 시간 후 타임아웃 발생시키는 컨텍스트 매니저'''
    def timeout_handler(signum, frame):
        raise TimeoutError(f"Operation timed out after {seconds} seconds")
    
    # 이전 핸들러 백업
    old_handler = signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(seconds)
    
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)

def lm_chat_with_timeout(messages, timeout_seconds=120, **kwargs):
    '''타임아웃이 있는 LM Studio 호출'''
    try:
        with timeout_context(timeout_seconds):
            return lm_chat(messages, **kwargs)
    except TimeoutError as e:
        print(f"[TIMEOUT] LLM call timed out after {timeout_seconds}s")
        
        # 더 짧은 응답으로 재시도
        if kwargs.get('max_tokens', 0) > 500:
            print("[RETRY] Attempting with reduced token limit...")
            kwargs['max_tokens'] = min(kwargs.get('max_tokens', 2048) // 2, 500)
            return lm_chat(messages, **kwargs)
        
        raise e
"""

# 통합 패치 적용 함수
def apply_all_patches():
    """모든 패치를 통합 적용"""
    patches = {
        "토큰 초과 방지": patch_token_overflow_prevention(),
        "네트워크 재시도": patch_network_retry_logic(),
        "스톱 시퀀스 정리": patch_stop_sequence_conflicts(),
        "메모리 관리": patch_memory_management(),
        "타임아웃 처리": patch_timeout_handling()
    }
    
    print("=== 위험지점 분석 및 패치안 ===")
    
    for i, (name, code) in enumerate(patches.items(), 1):
        print(f"\n[위험지점 {i}] {name}")
        print("패치 코드:")
        print(code)
        print("-" * 50)
    
    print("\n=== 즉시 적용 가능한 개선사항 ===")
    print("1. agent_runner.py에 check_and_continue_response() 함수 추가")
    print("2. llm_bridge.py에 재시도 로직 데코레이터 추가")  
    print("3. 스톱 시퀀스 필터링 로직 적용")
    print("4. utils/memory_monitor.py 새 파일 생성")
    print("5. 타임아웃 컨텍스트 매니저 구현")

if __name__ == "__main__":
    apply_all_patches()