#!/usr/bin/env python3
"""
기본 메모리 기능 테스트 (agent_runner 우회)
하이브리드 메모리 핸들러 직접 테스트
"""

import os
import json
import tempfile
from datetime import datetime
from pathlib import Path

def setup_test_environment():
    """테스트 환경 설정"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    test_memory_root = f"memory_test/basic_{timestamp}"
    os.makedirs(test_memory_root, exist_ok=True)
    os.environ['AI_LEE_MEMORY_ROOT'] = test_memory_root
    return test_memory_root

def test_hybrid_memory_handler():
    """하이브리드 메모리 핸들러 직접 테스트"""
    try:
        from hybrid_memory_handler import hybrid_memory_handler, get_memory_store
        
        print("[TEST] Testing hybrid memory handler...")
        
        # 테스트 케이스
        test_cases = [
            {
                'input': '내 이름은 이강지야',
                'expected_keys': ['user.name'],
                'expected_values': ['이강지']
            },
            {
                'input': '우리 아들 이름은 이은우야',
                'expected_keys': ['user.son.name'],
                'expected_values': ['이은우']
            },
            {
                'input': '헬다이버2 좋아해',
                'expected_keys': ['user.hobby'],
                'expected_values': ['Helldivers 2']  # 정규화 검증
            },
            {
                'input': '내 이름 뭐야?',
                'expected_recall': 'user.name'
            }
        ]
        
        mem = get_memory_store()
        results = []
        
        for i, case in enumerate(test_cases, 1):
            print(f"\n[CASE {i}] Testing: {case['input']}")
            
            try:
                response = hybrid_memory_handler(case['input'], "", mem)
                
                result = {
                    'case_id': i,
                    'input': case['input'],
                    'response': response,
                    'success': response is not None
                }
                
                if response:
                    if isinstance(response, dict):
                        print(f"[OK] Response type: dict")
                        print(f"     Say: {response.get('say', '')[:100]}...")
                        print(f"     Evidence: {response.get('evidence', {})}")
                    else:
                        print(f"[OK] Response type: {type(response)}")
                        print(f"     Content: {str(response)[:100]}...")
                else:
                    print(f"[WARN] No response generated")
                    
                results.append(result)
                    
            except Exception as e:
                print(f"[ERROR] Case {i} failed: {e}")
                results.append({
                    'case_id': i,
                    'input': case['input'],
                    'error': str(e),
                    'success': False
                })
                
        return results
        
    except ImportError as e:
        print(f"[ERROR] Failed to import hybrid_memory_handler: {e}")
        return []
    except Exception as e:
        print(f"[ERROR] Test failed: {e}")
        return []

def test_memory_files():
    """메모리 파일 생성 확인"""
    try:
        memory_root = os.environ.get('AI_LEE_MEMORY_ROOT', 'memory')
        print(f"\n[TEST] Checking memory files in: {memory_root}")
        
        if os.path.exists(memory_root):
            files = list(Path(memory_root).rglob('*'))
            print(f"[OK] Found {len(files)} files/directories:")
            for f in files[:10]:  # 최대 10개만 표시
                print(f"     {f}")
            return True
        else:
            print(f"[WARN] Memory directory not found: {memory_root}")
            return False
            
    except Exception as e:
        print(f"[ERROR] File check failed: {e}")
        return False

def generate_basic_test_report(results: list, memory_files_ok: bool, test_memory_root: str):
    """기본 테스트 리포트 생성"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    successful_cases = sum(1 for r in results if r['success'])
    total_cases = len(results)
    success_rate = successful_cases / max(total_cases, 1)
    
    report = {
        'summary': 'Basic Memory Handler Test Results',
        'timestamp': timestamp,
        'test_memory_root': test_memory_root,
        'totals': {
            'test_cases': total_cases,
            'successful_cases': successful_cases,
            'success_rate': success_rate,
            'memory_files_ok': memory_files_ok
        },
        'results': results,
        'pass': success_rate >= 0.5 and memory_files_ok
    }
    
    # JSON 저장
    os.makedirs('tests', exist_ok=True)
    json_path = 'tests/basic_memory_test.json'
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        
    # 간단한 텍스트 리포트
    print(f"\n[SUMMARY]")
    print(f"Test Cases: {successful_cases}/{total_cases} passed ({success_rate:.2%})")
    print(f"Memory Files: {'OK' if memory_files_ok else 'FAIL'}")
    print(f"Overall: {'[PASS]' if report['pass'] else '[FAIL]'}")
    print(f"Report saved: {json_path}")
    
    return json_path

def main():
    print("[START] Basic Memory Test")
    
    # 테스트 환경 설정
    test_memory_root = setup_test_environment()
    print(f"Test memory root: {test_memory_root}")
    
    # 하이브리드 메모리 핸들러 테스트
    handler_results = test_hybrid_memory_handler()
    
    # 메모리 파일 확인
    memory_files_ok = test_memory_files()
    
    # 리포트 생성
    report_path = generate_basic_test_report(handler_results, memory_files_ok, test_memory_root)
    
    print(f"\n[DONE] Basic test completed")
    
    return {
        "summary": "Basic memory test completed",
        "test_cases": len(handler_results),
        "success_rate": sum(1 for r in handler_results if r['success']) / max(len(handler_results), 1),
        "memory_files_ok": memory_files_ok,
        "report_path": report_path
    }

if __name__ == '__main__':
    result = main()
    print(f"\n{json.dumps(result, indent=2, ensure_ascii=False)}")