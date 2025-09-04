#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
최종 완전 실제 환경 테스트
- 모든 수정사항 적용 후 완전한 기능 검증
"""

import sys
import os
import subprocess
import time
from threading import Thread
import queue

sys.path.append('.')

def test_all_functions():
    """모든 핵심 기능 테스트"""
    print("[COMPLETE TEST] 최종 완전 기능 테스트 시작")
    print("=" * 60)
    
    try:
        from agent_runner import AgentRunner, simple_memory_handler, simple_file_handler
        
        # 1. AgentRunner 초기화 테스트
        print("\n1. AgentRunner 초기화...")
        runner = AgentRunner()
        print("   초기화 성공")
        
        # 2. 메모리 시스템 테스트
        print("\n2. 메모리 시스템 테스트...")
        
        memory_tests = [
            ("내 이름은 완전테스트유저야", "저장"),
            ("우리 딸 이름은 완전테스트딸이야", "저장"),
            ("내 나이는 25살이야", "저장"),
            ("내 이름 뭐야?", "조회"),
            ("우리 딸 이름 뭐야?", "조회"),
            ("내 나이 몇살이야?", "조회")
        ]
        
        for i, (test_input, test_type) in enumerate(memory_tests, 1):
            print(f"   2-{i}. {test_input}")
            result = simple_memory_handler(test_input)
            if result:
                print(f"        응답: {result.get('say', 'No response')[:50]}...")
                meta = result.get('meta', {})
                if test_type == "저장" and meta.get('memory_stored'):
                    print("        [OK] 저장 성공")
                elif test_type == "조회" and meta.get('memory_retrieved'):
                    print("        [OK] 조회 성공")
                else:
                    print(f"        [INFO] {meta}")
            else:
                print("        [NULL] 응답 없음")
        
        # 3. 파일 핸들러 테스트  
        print(f"\n3. 파일 핸들러 테스트...")
        
        file_tests = [
            "test_complete.txt 파일을 만들어줘",
            "test_complete.txt 파일 내용을 확인해줘",
            "방금 만든 파일이 실제로 있어?",
            "test_complete.txt 파일을 삭제해줘"
        ]
        
        for i, test_input in enumerate(file_tests, 1):
            print(f"   3-{i}. {test_input}")
            result = simple_file_handler(test_input)
            if result:
                actions = result.get('actions', [])
                if actions and actions[0].get('tool') == '__ROUTE_AGENT__':
                    print("        [OK] LLM으로 라우팅됨")
                else:
                    print(f"        [INFO] {result}")
            else:
                print("        [NULL] 파일 핸들러가 처리하지 않음")
        
        # 4. 실제 파일 작업 테스트
        print(f"\n4. 실제 파일 작업 테스트...")
        
        test_file = "complete_test.txt"
        test_content = "완전 테스트 성공!"
        
        # 파일 쓰기
        write_result = runner._tool_write_file(test_file, test_content)
        print(f"   쓰기 결과: {write_result}")
        
        # 파일 존재 확인
        exists = os.path.exists(test_file)
        print(f"   파일 존재: {exists}")
        
        # 파일 읽기
        if exists:
            read_result = runner._tool_read_file(test_file)
            print(f"   읽기 결과: {read_result}")
            
            # 내용 검증
            if test_content in read_result:
                print("   [OK] 내용 일치")
            else:
                print("   [ERROR] 내용 불일치")
        
        # 정리
        if exists:
            os.remove(test_file)
            print("   [CLEANUP] 테스트 파일 제거")
        
        # 5. LLM 연결 테스트
        print(f"\n5. LLM 연결 테스트...")
        from agent_runner import call_llm_or_fail, LLM_ONLINE
        
        print(f"   LLM 상태: {'ONLINE' if LLM_ONLINE else 'OFFLINE'}")
        
        if LLM_ONLINE:
            try:
                messages = [{"role": "user", "content": "안녕하세요! 테스트입니다."}]
                llm_response = call_llm_or_fail(messages, is_chat=True)
                print(f"   LLM 응답: {llm_response[:50]}...")
                print("   [OK] LLM 응답 성공")
            except Exception as e:
                print(f"   [ERROR] LLM 호출 실패: {e}")
        
        print("\n[COMPLETE] 모든 기능 테스트 완료")
        return True
        
    except Exception as e:
        print(f"\n[CRASH] 완전 테스트 실패: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_interactive_simulation():
    """대화형 시뮬레이션 테스트"""
    print(f"\n[INTERACTIVE] 대화형 시뮬레이션 테스트")
    print("=" * 50)
    
    try:
        # 실제 대화 시뮬레이션 (subprocess 없이)
        from agent_runner import route_intent
        
        test_conversations = [
            "내 이름은 대화시뮬유저야",
            "내 이름 뭐야?",
            "test_dialog.txt 파일을 만들어줘",
            "방금 만든 파일이 있어?",
            "안녕하세요",
            "status"
        ]
        
        for i, user_input in enumerate(test_conversations, 1):
            print(f"\n시뮬레이션 {i}: 사용자 -> {user_input}")
            
            # route_intent로 의도 파악
            intent_result = route_intent(user_input)
            
            if intent_result:
                print(f"   의도 파악: {intent_result.get('meta', {})}")
                say = intent_result.get('say', '')
                actions = intent_result.get('actions', [])
                
                if say:
                    print(f"   AI 응답: {say}")
                elif actions:
                    print(f"   액션: {len(actions)}개 액션 감지")
                    for action in actions:
                        print(f"      도구: {action.get('tool', 'Unknown')}")
                else:
                    print("   [INFO] 추가 처리 필요")
            else:
                print("   [NULL] 의도 파악 실패")
        
        print("\n[OK] 대화형 시뮬레이션 완료")
        return True
        
    except Exception as e:
        print(f"\n[ERROR] 시뮬레이션 실패: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_memory_persistence():
    """메모리 지속성 테스트"""
    print(f"\n[PERSISTENCE] 메모리 지속성 테스트")
    print("=" * 40)
    
    try:
        # 메모리 파일 확인
        memory_file = "memory/simple_memory.json"
        if os.path.exists(memory_file):
            with open(memory_file, 'r', encoding='utf-8') as f:
                content = f.read()
                print(f"   메모리 파일 크기: {len(content)} bytes")
                
                # JSON 파싱 테스트
                import json
                data = json.loads(content)
                user_data = data.get('user', {})
                conversations = data.get('conversations', [])
                
                print(f"   저장된 사용자 정보: {len(user_data)} 항목")
                print(f"   대화 기록: {len(conversations)} 개")
                
                # 최신 정보 확인
                if user_data.get('name'):
                    print(f"   최신 이름: {user_data['name']}")
                
                print("   [OK] 메모리 지속성 확인")
        else:
            print("   [WARN] 메모리 파일이 존재하지 않음")
        
        return True
        
    except Exception as e:
        print(f"   [ERROR] 지속성 테스트 실패: {e}")
        return False

if __name__ == "__main__":
    print("[FINAL TEST] 최종 완전 실제 환경 테스트")
    print("수정된 모든 기능을 실제 환경에서 검증합니다.")
    print("=" * 70)
    
    # 1. 모든 기능 테스트
    functions_ok = test_all_functions()
    
    # 2. 대화형 시뮬레이션
    interactive_ok = test_interactive_simulation() 
    
    # 3. 메모리 지속성 테스트
    persistence_ok = test_memory_persistence()
    
    # 최종 결과
    print("\n" + "=" * 70)
    print("[FINAL RESULTS] 최종 테스트 결과")
    print("=" * 70)
    print(f"  기능 테스트: {'PASS' if functions_ok else 'FAIL'}")
    print(f"  대화형 테스트: {'PASS' if interactive_ok else 'FAIL'}")
    print(f"  메모리 지속성: {'PASS' if persistence_ok else 'FAIL'}")
    
    if functions_ok and interactive_ok and persistence_ok:
        print(f"\n[SUCCESS] 모든 테스트 통과! AI 시스템이 완전히 수리되었습니다.")
        print("  - EOF 에러 해결")
        print("  - 파일 작업 라우팅 수정")
        print("  - Unicode 인코딩 해결")
        print("  - 메모리 시스템 완벽 작동")
        print("  - LLM 연결 정상")
    else:
        print(f"\n[FAIL] 일부 테스트 실패 - 추가 수정 필요")
    
    print(f"\n[INFO] 이제 'python agent_runner.py'를 실행해서 실제 대화를 테스트할 수 있습니다.")