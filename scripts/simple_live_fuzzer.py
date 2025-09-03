#!/usr/bin/env python3
"""
간단한 라이브 퍼즈 러너 (Windows 호환)
subprocess 기반 단방향 테스트
"""

import os
import sys
import json
import yaml
import random
import time
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

class SimpleFuzzer:
    def __init__(self, config_path: str):
        self.config = self.load_config(config_path)
        self.metrics = {
            'runs': 0,
            'agent_starts': 0,
            'successful_runs': 0,
            'total_tests': 0
        }
        
    def load_config(self, config_path: str) -> Dict:
        """시나리오 설정 로드"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
            
    def setup_test_environment(self) -> str:
        """테스트 환경 설정"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_memory_root = f"memory_test/{timestamp}"
        os.makedirs(test_memory_root, exist_ok=True)
        os.environ['AI_LEE_MEMORY_ROOT'] = test_memory_root
        return test_memory_root
        
    def generate_scenario(self, turns: int) -> List[str]:
        """시나리오 생성"""
        scenarios = []
        categories = self.config['categories']
        
        all_utterances = []
        for cat_data in categories.values():
            all_utterances.extend(cat_data['utterances'])
            
        return random.sample(all_utterances, min(turns, len(all_utterances)))
        
    def test_agent_runner_basic(self) -> bool:
        """기본 agent_runner 실행 테스트"""
        try:
            # 간단한 입력 파일 생성
            test_input = "내 이름은 테스터야\n"
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
                f.write(test_input)
                input_file = f.name
                
            # agent_runner 실행 (타임아웃 설정)
            cmd = ['python', 'agent_runner.py']
            result = subprocess.run(
                cmd,
                input=test_input,
                capture_output=True,
                text=True,
                timeout=30,
                encoding='utf-8'
            )
            
            # 정리
            os.unlink(input_file)
            
            if result.returncode == 0:
                output = result.stdout
                # 기본적인 응답 검사
                if len(output.strip()) > 0:
                    print(f"[OK] Agent responded: {output[:100]}...")
                    return True
                else:
                    print("[ERROR] Agent produced no output")
                    return False
            else:
                print(f"[ERROR] Agent failed: {result.stderr[:200]}...")
                return False
                
        except subprocess.TimeoutExpired:
            print("[ERROR] Agent timed out")
            return False
        except Exception as e:
            print(f"[ERROR] Agent test failed: {e}")
            return False
            
    def run_scenario_batch(self, scenarios: List[str]) -> Dict:
        """배치 시나리오 실행"""
        print(f"Running batch with {len(scenarios)} scenarios")
        
        results = []
        batch_input = "\n".join(scenarios) + "\n"
        
        try:
            # 배치 실행
            cmd = ['python', 'agent_runner.py']
            result = subprocess.run(
                cmd,
                input=batch_input,
                capture_output=True,
                text=True,
                timeout=60,
                encoding='utf-8'
            )
            
            if result.returncode == 0:
                output = result.stdout
                responses = output.split('\n')
                
                # 응답 분석
                evidence_count = sum(1 for r in responses if any(marker in r for marker in ['[SAVE]', '[DELETE]', '[RECALL]']))
                non_empty_responses = sum(1 for r in responses if len(r.strip()) > 5)
                
                return {
                    'success': True,
                    'scenarios': scenarios,
                    'responses': responses,
                    'evidence_count': evidence_count,
                    'non_empty_responses': non_empty_responses,
                    'total_responses': len(responses)
                }
            else:
                return {
                    'success': False,
                    'error': result.stderr,
                    'scenarios': scenarios
                }
                
        except subprocess.TimeoutExpired:
            return {
                'success': False,
                'error': 'Timeout',
                'scenarios': scenarios
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'scenarios': scenarios
            }
            
    def run_test_suite(self, seeds: int, turns_range: Tuple[int, int]) -> List[Dict]:
        """테스트 스위트 실행"""
        results = []
        
        print(f"=== Running {seeds} test runs ===")
        
        for i in range(seeds):
            seed = random.randint(1000, 9999)
            turns = random.randint(*turns_range)
            random.seed(seed)
            
            print(f"\nRun {i+1}/{seeds} (seed={seed}, turns={turns})")
            
            # 시나리오 생성
            scenarios = self.generate_scenario(turns)
            
            # 실행
            run_result = self.run_scenario_batch(scenarios)
            run_result['seed'] = seed
            run_result['turns'] = turns
            run_result['run_id'] = i + 1
            
            results.append(run_result)
            
            # 통계 업데이트
            self.metrics['runs'] += 1
            self.metrics['total_tests'] += len(scenarios)
            if run_result['success']:
                self.metrics['successful_runs'] += 1
                
        return results
        
    def generate_report(self, results: List[Dict], test_memory_root: str) -> Tuple[str, str]:
        """리포트 생성"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 통계 계산
        successful_runs = sum(1 for r in results if r['success'])
        total_evidence = sum(r.get('evidence_count', 0) for r in results)
        total_responses = sum(r.get('total_responses', 0) for r in results)
        
        evidence_rate = total_evidence / max(total_responses, 1)
        success_rate = successful_runs / max(len(results), 1)
        
        # JSON 리포트
        report_data = {
            'summary': 'Simple Live Fuzzer Test Results',
            'timestamp': timestamp,
            'test_memory_root': test_memory_root,
            'totals': {
                'runs': len(results),
                'successful_runs': successful_runs,
                'success_rate': success_rate,
                'evidence_rate': evidence_rate,
                'total_evidence': total_evidence,
                'total_responses': total_responses
            },
            'by_run': results,
            'pass': success_rate >= 0.8 and evidence_rate >= 0.1  # 낮은 임계값
        }
        
        # 저장
        json_path = "tests/simple_live_report.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False)
            
        # Markdown
        md_content = f"""# Simple Live Fuzzer Report

Generated: {timestamp}

## Results Summary

| Metric | Value |
|--------|-------|
| Total Runs | {len(results)} |
| Successful Runs | {successful_runs} |
| Success Rate | {success_rate:.2%} |
| Evidence Rate | {evidence_rate:.2%} |
| Total Evidence | {total_evidence} |
| Total Responses | {total_responses} |

## Pass Status
**{"[PASS]" if report_data['pass'] else "[FAIL]"}**

## Run Details

"""
        
        for result in results:
            status = "[OK]" if result['success'] else "[FAIL]"
            md_content += f"- Run {result['run_id']} (seed={result['seed']}): {status} "
            if result['success']:
                md_content += f"Evidence: {result.get('evidence_count', 0)}/{result.get('total_responses', 0)}\n"
            else:
                md_content += f"Error: {result.get('error', 'Unknown')[:50]}...\n"
                
        md_path = "tests/simple_live_report.md"
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
            
        return json_path, md_path

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Simple Live Fuzzer')
    parser.add_argument('--config', default='tests/scenarios.yaml', help='시나리오 설정')
    parser.add_argument('--seeds', type=int, default=3, help='실행할 시드 수')
    parser.add_argument('--turns-min', type=int, default=3, help='최소 턴 수')
    parser.add_argument('--turns-max', type=int, default=8, help='최대 턴 수')
    
    args = parser.parse_args()
    
    fuzzer = SimpleFuzzer(args.config)
    test_memory_root = fuzzer.setup_test_environment()
    
    print("[START] Starting Simple Live Fuzzer")
    print(f"Config: {args.config}")
    print(f"Test memory: {test_memory_root}")
    
    # 기본 테스트 먼저
    print("\n[TEST] Testing basic agent_runner functionality...")
    if fuzzer.test_agent_runner_basic():
        print("[PASS] Basic test passed")
    else:
        print("[FAIL] Basic test failed - continuing anyway")
        
    # 테스트 스위트 실행
    results = fuzzer.run_test_suite(args.seeds, (args.turns_min, args.turns_max))
    
    # 리포트 생성
    json_path, md_path = fuzzer.generate_report(results, test_memory_root)
    
    print(f"\n[DONE] Testing Complete")
    print(f"JSON Report: {json_path}")
    print(f"MD Report: {md_path}")
    
    # 요약 출력
    summary = {
        "summary": "Simple live fuzzer completed",
        "total_runs": len(results),
        "successful_runs": sum(1 for r in results if r['success']),
        "success_rate": sum(1 for r in results if r['success']) / max(len(results), 1),
        "report_path": json_path,
        "md_report_path": md_path
    }
    
    print(f"\n{json.dumps(summary, indent=2, ensure_ascii=False)}")

if __name__ == '__main__':
    main()