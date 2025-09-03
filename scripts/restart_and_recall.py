#!/usr/bin/env python3
"""
재시작 후 회상 테스트 스크립트
프로세스 kill→재기동→핵심 키 질의→정답률 산출
"""

import os
import sys
import json
import time
import signal
import subprocess
import argparse
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import pexpect

class RestartRecallTester:
    def __init__(self, keys: List[str]):
        self.test_keys = keys
        self.agent_process = None
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'test_keys': keys,
            'restart_attempts': 0,
            'successful_restarts': 0,
            'recall_tests': [],
            'overall_success_rate': 0.0
        }
        
    def setup_test_memory(self):
        """테스트용 메모리 데이터 사전 설정"""
        test_data = {
            'user.name': '이강지',
            'user.son.name': '이은우', 
            'user.son.hobby': '헬다이버스 2',
            'user.hobby': '낚시',
            'user.hometown': '완도',
            'user.age': '42',
            'user.joint_activities': 'Helldivers 2'
        }
        
        # 메모리에 테스트 데이터 주입 (간단한 방식)
        memory_dir = os.environ.get('AI_LEE_MEMORY_ROOT', 'memory')
        os.makedirs(memory_dir, exist_ok=True)
        
        # KV 스토어에 데이터 저장
        kv_path = os.path.join(memory_dir, 'unified_kv.json')
        with open(kv_path, 'w', encoding='utf-8') as f:
            json.dump(test_data, f, indent=2, ensure_ascii=False)
            
        print(f"✅ Test memory data setup in {memory_dir}")
        return test_data
        
    def start_agent(self) -> bool:
        """에이전트 시작"""
        try:
            self.agent_process = pexpect.spawn(
                'python agent_runner.py',
                timeout=30,
                encoding='utf-8'
            )
            time.sleep(3)  # 초기화 대기
            return True
        except Exception as e:
            print(f"❌ Failed to start agent: {e}")
            return False
            
    def kill_agent(self):
        """에이전트 강제 종료"""
        if self.agent_process and self.agent_process.isalive():
            self.agent_process.kill(signal.SIGTERM)
            time.sleep(1)
            if self.agent_process.isalive():
                self.agent_process.kill(signal.SIGKILL)
            self.agent_process = None
            print("🔪 Agent killed")
            
    def restart_agent(self) -> bool:
        """에이전트 재시작"""
        print("🔄 Restarting agent...")
        self.results['restart_attempts'] += 1
        
        self.kill_agent()
        time.sleep(2)
        
        if self.start_agent():
            self.results['successful_restarts'] += 1
            print("✅ Agent restarted successfully")
            return True
        else:
            print("❌ Agent restart failed")
            return False
            
    def send_query(self, query: str) -> str:
        """질의 전송 및 응답 수신"""
        if not self.agent_process or not self.agent_process.isalive():
            return ""
            
        try:
            self.agent_process.sendline(query)
            time.sleep(2)  # 응답 대기
            
            # 응답 수집 (간단화)
            response = ""
            if self.agent_process.before:
                response = str(self.agent_process.before)
                
            return response.strip()
            
        except Exception as e:
            print(f"❌ Query failed: {e}")
            return ""
            
    def test_key_recall(self, key: str, expected_value: str) -> Dict:
        """특정 키 회상 테스트"""
        # 다양한 질의 패턴
        query_patterns = {
            'user.name': ['내 이름 뭐야?', '사용자 이름 기억해?'],
            'user.son.name': ['아들 이름 뭐야?', '우리 아들 이름 기억해?'],
            'user.son.hobby': ['아들 취미 뭐야?', '우리 아들 취미는?'],
            'user.hobby': ['내 취미 뭐야?', '나 뭘 좋아해?'],
            'user.hometown': ['내 고향 어디야?', '내가 어디 출신이야?'],
            'user.joint_activities': ['우리 같이 뭐 했지?', '함께 한 활동 뭐야?']
        }
        
        patterns = query_patterns.get(key, [f'{key} 뭐야?'])
        query = patterns[0]  # 첫 번째 패턴 사용
        
        print(f"🔍 Testing {key}: '{query}'")
        response = self.send_query(query)
        
        # 응답 평가
        success = expected_value.lower() in response.lower() if expected_value else False
        
        test_result = {
            'key': key,
            'query': query,
            'expected': expected_value,
            'response': response,
            'success': success,
            'timestamp': datetime.now().isoformat()
        }
        
        status = "✅" if success else "❌"
        print(f"  {status} Expected: {expected_value}, Got: {response[:50]}...")
        
        return test_result
        
    def run_restart_recall_test(self, test_data: Dict) -> Dict:
        """재시작 후 회상 전체 테스트"""
        print("\n=== Restart & Recall Test ===")
        
        # 1. 초기 에이전트 시작
        if not self.start_agent():
            return {'error': 'Failed to start initial agent'}
            
        # 2. 재시작
        if not self.restart_agent():
            return {'error': 'Failed to restart agent'}
            
        # 3. 각 키에 대한 회상 테스트
        recall_results = []
        for key in self.test_keys:
            if key in test_data:
                expected_value = test_data[key]
                test_result = self.test_key_recall(key, expected_value)
                recall_results.append(test_result)
                self.results['recall_tests'].append(test_result)
                time.sleep(1)  # 턴 간 지연
                
        # 4. 성공률 계산
        successful_recalls = sum(1 for r in recall_results if r['success'])
        total_recalls = len(recall_results)
        success_rate = successful_recalls / total_recalls if total_recalls > 0 else 0
        self.results['overall_success_rate'] = success_rate
        
        print(f"\n📊 Recall Success Rate: {successful_recalls}/{total_recalls} ({success_rate:.2%})")
        
        return {
            'restart_success': True,
            'recall_results': recall_results,
            'success_rate': success_rate,
            'successful_recalls': successful_recalls,
            'total_recalls': total_recalls
        }
        
    def cleanup(self):
        """정리"""
        self.kill_agent()
        print("🧹 Cleanup completed")
        
    def save_results(self, output_path: str):
        """결과 저장"""
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False)
        print(f"💾 Results saved to {output_path}")
        
    def generate_summary(self) -> Dict:
        """요약 생성"""
        return {
            'summary': f'Restart & Recall Test: {self.results["overall_success_rate"]:.2%} success rate',
            'restart_attempts': self.results['restart_attempts'],
            'successful_restarts': self.results['successful_restarts'],
            'total_recall_tests': len(self.results['recall_tests']),
            'successful_recalls': sum(1 for r in self.results['recall_tests'] if r['success']),
            'success_rate': self.results['overall_success_rate'],
            'pass_threshold': 0.90,
            'pass': self.results['overall_success_rate'] >= 0.90
        }

def main():
    parser = argparse.ArgumentParser(description='Restart & Recall Tester')
    parser.add_argument('--keys', 
                       default='user.name,user.son.name,user.son.hobby,user.hobby',
                       help='테스트할 키 목록 (콤마 구분)')
    parser.add_argument('--output', 
                       default='tests/restart_recall_report.json',
                       help='결과 파일 경로')
    parser.add_argument('--memory-root',
                       help='테스트 메모리 루트 경로')
    
    args = parser.parse_args()
    
    # 키 목록 파싱
    keys = [k.strip() for k in args.keys.split(',')]
    
    # 메모리 루트 설정
    if args.memory_root:
        os.environ['AI_LEE_MEMORY_ROOT'] = args.memory_root
        
    print("🚀 Starting Restart & Recall Test")
    print(f"Keys to test: {keys}")
    print(f"Memory root: {os.environ.get('AI_LEE_MEMORY_ROOT', 'memory')}")
    
    # 테스터 생성 및 실행
    tester = RestartRecallTester(keys)
    
    try:
        # 테스트 데이터 설정
        test_data = tester.setup_test_memory()
        
        # 메인 테스트 실행
        test_result = tester.run_restart_recall_test(test_data)
        
        # 결과 출력
        if 'error' in test_result:
            print(f"❌ Test failed: {test_result['error']}")
            sys.exit(1)
        else:
            summary = tester.generate_summary()
            print(f"\n🏁 Test Summary:")
            print(f"   Success Rate: {summary['success_rate']:.2%}")
            print(f"   Pass Status: {'✅ PASS' if summary['pass'] else '❌ FAIL'}")
            
            # 결과 저장
            os.makedirs('tests', exist_ok=True)
            tester.save_results(args.output)
            
            # JSON 출력
            print(f"\n{json.dumps(summary, indent=2, ensure_ascii=False)}")
            
    except KeyboardInterrupt:
        print("\n⚠️ Test interrupted by user")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)
    finally:
        tester.cleanup()

if __name__ == '__main__':
    main()