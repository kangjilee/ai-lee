#!/usr/bin/env python3
"""
수학 문제 재현 테스트 - LM Studio 결과와 동일성 보증
연속함수 f(x+y)+f(x-y)=2f(x)f(y), f(0)=1 문제 검증
"""

import sys
import os
import re
import time
from typing import List, Dict, Tuple

# 프로젝트 루트를 Python path에 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from llm_bridge import lm_chat

# 수학 문제 프롬프트
MATH_PROMPT = [
    {"role": "system", "content": "너는 수학 풀이를 정확히 요약해서 답만 또박또박 말하는 조교다."},
    {"role": "user", "content": (
        "연속함수 f:R→R 가 f(0)=1 이고 모든 실수 x,y 에 대해 "
        "f(x+y)+f(x-y)=2f(x)f(y) 를 만족한다. 가능한 모든 f 를 구하라. "
        "필수: 'cosh(cx)' 또는 'cos(cx)' 형태를 명시하고, 조건 f(0)=1을 확인해라."
    )}
]

def test_math_solution() -> Dict[str, any]:
    """수학 문제 해결 테스트"""
    
    print("=== 수학 문제 재현 테스트 ===")
    print("문제: 연속함수 f(x+y)+f(x-y)=2f(x)f(y), f(0)=1")
    print("예상 답: f(x)=cosh(cx) 또는 f(x)=cos(cx)")
    print("="*50)
    
    start_time = time.time()
    
    try:
        # LM Studio를 통한 수학 문제 해결
        print("LM Studio로 문제 해결 중...")
        response = lm_chat(MATH_PROMPT, 
                          model="openai/gpt-oss-20b",
                          temperature=0.0,  # 일관된 결과
                          max_tokens=800,   # 충분한 토큰
                          is_chat=False)
        
        duration = (time.time() - start_time) * 1000
        
        print(f"응답 받음 ({duration:.0f}ms, {len(response)} 문자)")
        print(f"응답: {response[:200]}...")
        
        # 답안 검증
        validation_results = validate_math_response(response)
        
        # 결과 출력
        print(f"\n검증 결과:")
        for check, result in validation_results.items():
            status = "✅" if result else "❌"
            print(f"  {status} {check}")
        
        # 전체 성공 여부
        all_passed = all(validation_results.values())
        
        if all_passed:
            print(f"\n🎉 수학 문제 테스트 성공!")
            print("LM Studio가 올바른 수학적 해답을 제공했습니다.")
        else:
            print(f"\n⚠️ 수학 문제 테스트 부분 실패")
            failed_checks = [k for k, v in validation_results.items() if not v]
            print(f"실패한 검증: {', '.join(failed_checks)}")
        
        return {
            "success": True,
            "response": response,
            "duration": duration,
            "validation": validation_results,
            "all_passed": all_passed
        }
        
    except Exception as e:
        print(f"❌ 오류 발생: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "duration": (time.time() - start_time) * 1000
        }

def validate_math_response(response: str) -> Dict[str, bool]:
    """수학 응답의 정확성 검증"""
    response_lower = response.lower()
    
    validations = {}
    
    # 1. cosh(cx) 또는 cos(cx) 형태 언급 여부
    cosh_pattern = r"cosh\s*\(\s*c\s*x\s*\)"
    cos_pattern = r"cos\s*\(\s*c\s*x\s*\)"
    
    has_cosh = bool(re.search(cosh_pattern, response_lower))
    has_cos = bool(re.search(cos_pattern, response_lower))
    
    validations["cosh(cx) 형태 언급"] = has_cosh
    validations["cos(cx) 형태 언급"] = has_cos
    validations["올바른 함수 형태 중 하나 언급"] = has_cosh or has_cos
    
    # 2. f(0)=1 조건 확인 언급
    f0_patterns = [
        r"f\s*\(\s*0\s*\)\s*=\s*1",
        r"f\(0\)=1",
        r"초기조건.*f.*0.*=.*1",
        r"조건.*f.*0.*1"
    ]
    
    has_f0_condition = any(re.search(pattern, response_lower) for pattern in f0_patterns)
    validations["f(0)=1 조건 확인"] = has_f0_condition
    
    # 3. 수학적 키워드 존재
    math_keywords = ["연속함수", "함수방정식", "해", "만족", "조건"]
    has_math_keywords = any(keyword in response_lower for keyword in math_keywords)
    validations["수학적 키워드 포함"] = has_math_keywords
    
    # 4. 응답 길이 적절성 (너무 짧지 않아야 함)
    validations["응답 길이 적절"] = len(response) >= 50
    
    # 5. 하이퍼볼릭 또는 삼각함수 언급
    hyp_trig_keywords = ["하이퍼볼릭", "삼각함수", "cosine", "hyperbolic", "코사인", "코시"]
    has_function_type = any(keyword in response_lower for keyword in hyp_trig_keywords)
    validations["함수 유형 설명"] = has_function_type
    
    return validations

def run_multiple_tests(num_tests: int = 3) -> List[Dict[str, any]]:
    """여러 번 테스트하여 일관성 확인"""
    print(f"\n=== {num_tests}회 반복 테스트 ===")
    
    results = []
    
    for i in range(num_tests):
        print(f"\n테스트 {i+1}/{num_tests}:")
        result = test_math_solution()
        results.append(result)
        
        if i < num_tests - 1:
            print("다음 테스트까지 3초 대기...")
            time.sleep(3)
    
    # 일관성 분석
    success_count = sum(1 for r in results if r.get("all_passed", False))
    
    print(f"\n=== 반복 테스트 결과 ===")
    print(f"성공: {success_count}/{num_tests}")
    
    if success_count == num_tests:
        print("🎉 모든 반복 테스트 성공! 일관된 수학적 해답 제공")
    elif success_count > 0:
        print("⚠️ 부분적 성공. LM Studio 설정 또는 프롬프트 조정 필요")
    else:
        print("❌ 모든 테스트 실패. 모델 또는 설정 점검 필요")
    
    return results

if __name__ == "__main__":
    # 단일 테스트
    single_result = test_math_solution()
    
    # 반복 테스트 (선택사항)
    if single_result.get("success") and len(sys.argv) > 1 and sys.argv[1] == "--multiple":
        multiple_results = run_multiple_tests(3)
        
        # 최종 성공 여부
        overall_success = all(r.get("all_passed", False) for r in multiple_results if r.get("success"))
        sys.exit(0 if overall_success else 1)
    else:
        # 단일 테스트 결과
        success = single_result.get("success") and single_result.get("all_passed", False)
        sys.exit(0 if success else 1)