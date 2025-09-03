#!/usr/bin/env python3
"""
삭제 의도 동적 검증 - 코드 수정 없이 분석기만 호출
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

try:
    from llm_analysis_bridge import analyze_conversation_llm
    print("[PROBE] LLM 분석 브리지 로드 성공")
    
    test_cases = [
        "내 고향 삭제해",
        "내 이름 지워버려", 
        "개인정보 지워줘",
        "내 고향 뭐였지?"  # 비교용 조회
    ]
    
    for i, test_input in enumerate(test_cases, 1):
        print(f"\n=== {i}. 테스트: {test_input} ===")
        try:
            result = analyze_conversation_llm(test_input, "")
            print(f"분석 결과: {result}")
            
            # 삭제 의도 생성 여부 확인
            intents = result.get("intents", [])
            if "delete" in intents:
                print("✅ DELETE 의도 생성됨")
            else:
                print(f"❌ DELETE 의도 없음 - 생성된 의도: {intents}")
                
        except Exception as e:
            print(f"❌ 분석 실패: {e}")
            
except Exception as e:
    print(f"[ERROR] LLM 분석 브리지 로드 실패: {e}")
    print("LM Studio가 실행 중인지 확인하세요.")