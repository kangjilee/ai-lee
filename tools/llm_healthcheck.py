#!/usr/bin/env python3
"""
LLM Health Check - 직접 호출 vs 래퍼 호출 비교 검증
LM Studio 서버가 우리 코드와 정확히 동일한 결과를 반환하는지 확인
"""

import sys
import os
import json
import time
import requests
from typing import Dict, Any, List

# 프로젝트 루트를 Python path에 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from llm_bridge import lm_chat

# LM Studio 직접 호출 설정
LM_URL = "http://127.0.0.1:1234/v1/chat/completions"
HEADERS = {
    "Authorization": "Bearer lm-studio",
    "Content-Type": "application/json"
}

# 테스트 메시지들 (다양한 복잡도)
TEST_CASES = [
    {
        "name": "간단한 수학",
        "messages": [
            {"role": "system", "content": "너는 정확하게 대답하는 수학 비서다."},
            {"role": "user", "content": "한 줄로 대답해: 2+2=?"}
        ],
        "max_tokens": 8
    },
    {
        "name": "한국어 처리",
        "messages": [
            {"role": "user", "content": "안녕하세요! 간단히 인사해주세요."}
        ],
        "max_tokens": 20
    },
    {
        "name": "논리적 추론",
        "messages": [
            {"role": "user", "content": "모든 새는 날 수 있다. 펭귄은 새다. 펭귄이 날 수 있는가? 예/아니오로만 답해."}
        ],
        "max_tokens": 10
    }
]

def call_direct(messages: List[Dict[str, str]], max_tokens: int = 50) -> Dict[str, Any]:
    """LM Studio 서버에 직접 HTTP 요청"""
    payload = {
        "model": "openai/gpt-oss-20b",
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.0  # 일관된 결과를 위해 0.0
    }
    
    start_time = time.time()
    
    try:
        response = requests.post(LM_URL, headers=HEADERS, 
                               data=json.dumps(payload), timeout=20)
        response.raise_for_status()
        
        result = response.json()
        duration = (time.time() - start_time) * 1000
        
        return {
            "success": True,
            "content": result["choices"][0]["message"]["content"].strip(),
            "usage": result.get("usage", {}),
            "duration": duration,
            "finish_reason": result["choices"][0].get("finish_reason")
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "duration": (time.time() - start_time) * 1000
        }

def call_via_wrapper(messages: List[Dict[str, str]], max_tokens: int = 50) -> Dict[str, Any]:
    """우리 래퍼를 통한 호출"""
    start_time = time.time()
    
    try:
        content = lm_chat(messages, 
                         temperature=0.0,  # 직접 호출과 동일하게
                         max_tokens=max_tokens,
                         is_chat=False)
        
        duration = (time.time() - start_time) * 1000
        
        return {
            "success": True,
            "content": content.strip(),
            "duration": duration
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "duration": (time.time() - start_time) * 1000
        }

def compare_results(direct: Dict[str, Any], wrapper: Dict[str, Any]) -> Dict[str, Any]:
    """두 결과를 비교하여 분석"""
    if not direct["success"] or not wrapper["success"]:
        return {
            "status": "ERROR",
            "reason": f"Direct: {direct.get('error', 'OK')}, Wrapper: {wrapper.get('error', 'OK')}"
        }
    
    direct_content = direct["content"]
    wrapper_content = wrapper["content"]
    
    # 정확히 일치하는가?
    if direct_content == wrapper_content:
        return {"status": "EXACT_MATCH"}
    
    # 의미적으로 유사한가? (간단한 휴리스틱)
    if direct_content.lower() == wrapper_content.lower():
        return {"status": "CASE_DIFF", "reason": "대소문자만 다름"}
    
    # 공백 차이만 있는가?
    if direct_content.replace(" ", "") == wrapper_content.replace(" ", ""):
        return {"status": "WHITESPACE_DIFF", "reason": "공백 차이만 있음"}
    
    # 길이가 크게 다른가?
    len_diff = abs(len(direct_content) - len(wrapper_content))
    if len_diff > 10:
        return {"status": "LENGTH_DIFF", "reason": f"길이 차이: {len_diff}자"}
    
    return {"status": "CONTENT_DIFF", "reason": "내용이 다름"}

def run_health_check():
    """전체 헬스체크 실행"""
    print("=== LM Studio Health Check ===")
    print(f"Direct URL: {LM_URL}")
    print(f"Test cases: {len(TEST_CASES)}")
    print("="*50)
    
    results = []
    
    for i, test_case in enumerate(TEST_CASES, 1):
        print(f"\n[테스트 {i}] {test_case['name']}")
        print(f"프롬프트: {test_case['messages'][-1]['content'][:50]}...")
        
        # 직접 호출
        print("  직접 호출 중...")
        direct_result = call_direct(test_case["messages"], test_case["max_tokens"])
        
        # 래퍼 호출  
        print("  래퍼 호출 중...")
        wrapper_result = call_via_wrapper(test_case["messages"], test_case["max_tokens"])
        
        # 결과 비교
        comparison = compare_results(direct_result, wrapper_result)
        
        # 결과 출력
        if direct_result["success"]:
            print(f"  [직접] \"{direct_result['content']}\" ({direct_result['duration']:.0f}ms)")
        else:
            print(f"  [직접] 오류: {direct_result['error']}")
            
        if wrapper_result["success"]:
            print(f"  [래퍼] \"{wrapper_result['content']}\" ({wrapper_result['duration']:.0f}ms)")
        else:
            print(f"  [래퍼] 오류: {wrapper_result['error']}")
        
        print(f"  [비교] {comparison['status']} {comparison.get('reason', '')}")
        
        # 결과 저장
        results.append({
            "test_name": test_case["name"],
            "direct": direct_result,
            "wrapper": wrapper_result, 
            "comparison": comparison
        })
        
        # 테스트 간 대기
        time.sleep(1)
    
    # 종합 결과
    print(f"\n{'='*50}")
    print("종합 결과:")
    
    success_count = sum(1 for r in results if r["comparison"]["status"] in ["EXACT_MATCH", "CASE_DIFF", "WHITESPACE_DIFF"])
    total_count = len(results)
    
    print(f"성공: {success_count}/{total_count}")
    
    for result in results:
        status = result["comparison"]["status"]
        emoji = "✅" if status in ["EXACT_MATCH", "CASE_DIFF", "WHITESPACE_DIFF"] else "❌"
        print(f"  {emoji} {result['test_name']}: {status}")
    
    # 최종 판정
    if success_count == total_count:
        print("\n🎉 모든 테스트 통과! 우리 코드가 LM Studio와 완벽히 동기화됨")
        return True
    else:
        print(f"\n⚠️ {total_count - success_count}개 테스트 실패. 설정 점검 필요")
        return False

if __name__ == "__main__":
    success = run_health_check()
    sys.exit(0 if success else 1)