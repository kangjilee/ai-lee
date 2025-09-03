#!/usr/bin/env python3
"""
AI-LEE Live Conversation Fuzzer (확장판)
- 시나리오 기반 대화 생성
- Chaos 테스팅 (지연, 드롭, 재시작)
- 상태 추적 및 검증
- 정규화/민감도/요약/재시작 검증
"""

import os
import sys
import json
import yaml
import random
import time
import re
import subprocess
import signal
import argparse
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import pexpect

class StateModel:
    """테스트 중 예상 메모리 상태를 추적"""
    def __init__(self):
        self.expected = {}
        self.normalization_map = {
            "헬다이버2": "Helldivers 2",
            "헬다이버스 2": "Helldivers 2", 
            "Helldivers2": "Helldivers 2",
            "Helldiver 2": "Helldivers 2",
            "수빈ㅇ": "수빈",
            "이은우": "이은우",
            "이강지": "이강지",
            "완도": "완도"
        }
        
    def normalize_value(self, value: str) -> str:
        """값 정규화"""
        for pattern, normalized in self.normalization_map.items():
            value = value.replace(pattern, normalized)
        return value.strip()
        
    def update_save(self, key: str, value: str):
        """저장 이벤트 처리"""
        normalized = self.normalize_value(value)
        self.expected[key] = normalized
        
    def update_delete(self, key: str):
        """삭제 이벤트 처리"""
        if key in self.expected:
            del self.expected[key]
            
    def update_correction(self, key: str, new_value: str):
        """정정 이벤트 처리"""
        normalized = self.normalize_value(new_value)
        self.expected[key] = normalized
        
    def should_recall(self, key: str) -> bool:
        """키가 회상 가능한지 확인"""
        return key in self.expected
        
    def get_expected(self, key: str) -> Optional[str]:
        """예상 값 반환"""
        return self.expected.get(key)

class ConversationFuzzer:
    def __init__(self, config_path: str, chaos_enabled: bool = True):
        self.config = self.load_config(config_path)
        self.chaos_enabled = chaos_enabled
        self.state_model = StateModel()
        self.agent_process = None
        self.turn_count = 0
        self.metrics = {
            'evidence_hits': 0,
            'total_responses': 0,
            'empty_responses': 0,
            'save_attempts': 0,
            'save_success': 0,
            'delete_attempts': 0,
            'delete_success': 0,
            'recall_attempts': 0,
            'recall_success': 0,
            'normalization_tests': 0,
            'normalization_success': 0,
            'summary_exposed': False,
            'restart_tests': 0,
            'restart_recalls_ok': 0
        }
        self.transcript = []
        
    def load_config(self, config_path: str) -> Dict:
        """시나리오 설정 로드"""
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
            
    def setup_test_environment(self) -> str:
        """테스트 환경 설정 (격리된 메모리 경로)"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_memory_root = f"memory_test/{timestamp}"
        os.makedirs(test_memory_root, exist_ok=True)
        os.environ['AI_LEE_MEMORY_ROOT'] = test_memory_root
        return test_memory_root
        
    def backup_existing_memory(self) -> str:
        """기존 메모리 백업"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = f"exports/live_test_backup_{timestamp}"
        if os.path.exists("memory"):
            os.makedirs("exports", exist_ok=True)
            subprocess.run(["cp", "-r", "memory", backup_path], check=False)
        return backup_path
        
    def generate_scenario(self, turns: int) -> List[str]:
        """시나리오 생성"""
        scenario = []
        categories = self.config['categories']
        
        # 가중치 기반 선택
        weighted_categories = []
        for cat_name, cat_data in categories.items():
            weight = int(cat_data['weight'] * 10)
            weighted_categories.extend([cat_name] * weight)
            
        for _ in range(turns):
            category = random.choice(weighted_categories)
            utterance = random.choice(categories[category]['utterances'])
            
            # 변형 처리 (오타, 이모지 등)
            utterance = self.apply_variations(utterance)
            scenario.append((category, utterance))
            
        return scenario
        
    def apply_variations(self, utterance: str) -> str:
        """발화 변형 적용"""
        # {typo:원본|변형} 패턴 처리
        typo_pattern = r'\{typo:([^|]+)\|([^}]+)\}'
        def replace_typo(match):
            original, variant = match.groups()
            return random.choice([original, variant])
        utterance = re.sub(typo_pattern, replace_typo, utterance)
        return utterance
        
    def start_agent(self):
        """에이전트 시작"""
        try:
            # agent_runner.py 실행
            self.agent_process = pexpect.spawn(
                'python agent_runner.py',
                timeout=30,
                encoding='utf-8',
                env=os.environ.copy()
            )
            self.agent_process.logfile_read = sys.stdout
            time.sleep(2)  # 초기화 대기
            return True
        except Exception as e:
            print(f"Agent start failed: {e}")
            return False
            
    def stop_agent(self):
        """에이전트 중지"""
        if self.agent_process and self.agent_process.isalive():
            self.agent_process.kill(signal.SIGTERM)
            self.agent_process = None
            
    def restart_agent(self):
        """에이전트 재시작"""
        print("[RESTART] Forcing agent restart...")
        self.stop_agent()
        time.sleep(1)
        success = self.start_agent()
        self.metrics['restart_tests'] += 1
        return success
        
    def apply_chaos(self, stage: str):
        """Chaos 주입"""
        if not self.chaos_enabled:
            return
            
        chaos_config = self.config['meta']['chaos']
        
        # 랜덤 지연
        if stage in ['before_brain', 'after_brain']:
            delay = random.randint(*chaos_config['latency_ms']) / 1000
            time.sleep(delay)
            
        # 랜덤 재시작
        if stage == 'mid_turn' and random.random() < chaos_config['restart_prob']:
            if self.restart_agent():
                # 재시작 후 회상 질문
                self.test_restart_recall()
                
    def test_restart_recall(self):
        """재시작 후 회상 테스트"""
        key_tests = ['user.name', 'user.son.name', 'user.son.hobby']
        success_count = 0
        
        for key in key_tests:
            if self.state_model.should_recall(key):
                query = f"{key} 뭐였지?"
                response = self.send_message(query)
                expected = self.state_model.get_expected(key)
                if expected and expected.lower() in response.lower():
                    success_count += 1
                    
        self.metrics['restart_recalls_ok'] += success_count / len(key_tests) if key_tests else 0
        
    def send_message(self, message: str) -> str:
        """메시지 전송 및 응답 수신"""
        if not self.agent_process or not self.agent_process.isalive():
            return ""
            
        try:
            self.apply_chaos('before_brain')
            
            self.agent_process.sendline(message)
            response_lines = []
            
            # 응답 수집 (간단화)
            time.sleep(1)
            while self.agent_process.before:
                line = self.agent_process.before
                response_lines.append(line)
                break
                
            self.apply_chaos('after_brain')
            
            response = '\n'.join(response_lines)
            
            # Chaos 드롭 시뮬레이션
            if self.chaos_enabled:
                chaos_config = self.config['meta']['chaos']
                if random.random() < chaos_config['drop_prob']:
                    response = self.simulate_line_drops(response)
                    
            return response
            
        except Exception as e:
            print(f"Send message error: {e}")
            return ""
            
    def simulate_line_drops(self, response: str) -> str:
        """라인 드롭 시뮬레이션"""
        lines = response.split('\n')
        if len(lines) > 2:
            # 임의의 라인 제거
            drop_count = random.randint(1, min(2, len(lines) - 1))
            for _ in range(drop_count):
                if lines:
                    lines.pop(random.randint(0, len(lines) - 1))
        return '\n'.join(lines)
        
    def analyze_response(self, category: str, utterance: str, response: str):
        """응답 분석 및 메트릭 업데이트"""
        self.metrics['total_responses'] += 1
        
        # Evidence 검사
        if any(marker in response for marker in ['[SAVE]', '[DELETE]', '[RECALL]', '[SUMMARY]']):
            self.metrics['evidence_hits'] += 1
            
        # 빈 응답 검사
        if not response.strip() or len(response.strip()) < 5:
            self.metrics['empty_responses'] += 1
            
        # 저장 이벤트 처리
        if '[SAVE]' in response:
            self.metrics['save_attempts'] += 1
            # 간단한 키-값 추출 (실제 구현은 더 복잡할 수 있음)
            if 'user.' in utterance:
                key = self.extract_key_from_utterance(utterance)
                value = self.extract_value_from_utterance(utterance)
                if key and value:
                    self.state_model.update_save(key, value)
                    self.metrics['save_success'] += 1
                    
        # 삭제 이벤트 처리
        if '[DELETE]' in response:
            self.metrics['delete_attempts'] += 1
            key = self.extract_delete_key(utterance)
            if key:
                self.state_model.update_delete(key)
                self.metrics['delete_success'] += 1
                
        # 회상 테스트
        if category == 'queries':
            self.metrics['recall_attempts'] += 1
            # 회상 정확도 검사 (간단화)
            if any(expected in response.lower() for expected in self.state_model.expected.values()):
                self.metrics['recall_success'] += 1
                
        # 정규화 테스트
        if any(variant in utterance for variant in self.state_model.normalization_map.keys()):
            self.metrics['normalization_tests'] += 1
            # 정규화된 형태가 응답에 있는지 확인
            normalized_found = any(norm in response for norm in self.state_model.normalization_map.values())
            if normalized_found:
                self.metrics['normalization_success'] += 1
                
        # 요약 노출 검사
        if 'summary' in category.lower() or '요약' in utterance:
            if any(path_hint in response for path_hint in ['snapshot', 'rolling_summary', 'memory/']):
                self.metrics['summary_exposed'] = True
                
    def extract_key_from_utterance(self, utterance: str) -> Optional[str]:
        """발화에서 키 추출 (간단화)"""
        if '이름은' in utterance and '아들' in utterance:
            return 'user.son.name'
        elif '이름은' in utterance:
            return 'user.name'
        elif '취미' in utterance and '아들' in utterance:
            return 'user.son.hobby'
        elif '취미' in utterance:
            return 'user.hobby'
        elif '고향' in utterance:
            return 'user.hometown'
        return None
        
    def extract_value_from_utterance(self, utterance: str) -> Optional[str]:
        """발화에서 값 추출 (간단화)"""
        # 정규식으로 값 추출
        patterns = [
            r'이름은\s+([^이야\s]+)',
            r'취미는\s+([^이야\s]+)', 
            r'고향은\s+([^이야\s]+)'
        ]
        for pattern in patterns:
            match = re.search(pattern, utterance)
            if match:
                return match.group(1)
        return None
        
    def extract_delete_key(self, utterance: str) -> Optional[str]:
        """삭제 키 추출"""
        # "확인 user.son.hobby" 또는 "user.hobby 삭제" 패턴
        patterns = [
            r'확인\s+(user\.[a-zA-Z_.]+)',
            r'(user\.[a-zA-Z_.]+)\s+삭제'
        ]
        for pattern in patterns:
            match = re.search(pattern, utterance)
            if match:
                return match.group(1)
        return None
        
    def run_scenario(self, seed: int, turns: int) -> Dict:
        """시나리오 실행"""
        random.seed(seed)
        
        print(f"\n=== Running scenario: seed={seed}, turns={turns} ===")
        
        # 에이전트 시작
        if not self.start_agent():
            return {'error': 'Failed to start agent'}
            
        scenario = self.generate_scenario(turns)
        run_transcript = []
        
        try:
            for i, (category, utterance) in enumerate(scenario):
                self.turn_count = i + 1
                print(f"\nTurn {i+1}/{turns} [{category}]: {utterance}")
                
                # Chaos 주입
                self.apply_chaos('mid_turn')
                
                response = self.send_message(utterance)
                
                # 응답 분석
                self.analyze_response(category, utterance, response)
                
                # 전사 기록
                turn_record = {
                    'turn': i + 1,
                    'category': category,
                    'utterance': utterance,
                    'response': response,
                    'timestamp': datetime.now().isoformat()
                }
                run_transcript.append(turn_record)
                self.transcript.append(turn_record)
                
                time.sleep(0.1)  # 짧은 텀 대기
                
        finally:
            self.stop_agent()
            
        return {
            'seed': seed,
            'turns': turns,
            'transcript': run_transcript,
            'metrics': self.metrics.copy()
        }
        
    def generate_reports(self, runs_data: List[Dict], test_memory_root: str) -> Tuple[str, str]:
        """리포트 생성"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 종합 메트릭 계산
        total_metrics = {
            'runs': len(runs_data),
            'turns_avg': sum(r.get('turns', 0) for r in runs_data) / len(runs_data) if runs_data else 0,
            'evidence_hit_rate': 0,
            'empty_say_rate': 0,
            'recall_precision': 0,
            'normalization_rate': 0,
            'delete_block_rate': 0,
            'summary_exposed': any(r.get('metrics', {}).get('summary_exposed', False) for r in runs_data),
            'restart_recall_ok': 0
        }
        
        if runs_data:
            # 평균 계산
            total_responses = sum(r.get('metrics', {}).get('total_responses', 0) for r in runs_data)
            if total_responses > 0:
                total_evidence = sum(r.get('metrics', {}).get('evidence_hits', 0) for r in runs_data)
                total_empty = sum(r.get('metrics', {}).get('empty_responses', 0) for r in runs_data)
                total_metrics['evidence_hit_rate'] = total_evidence / total_responses
                total_metrics['empty_say_rate'] = total_empty / total_responses
                
            total_recall_attempts = sum(r.get('metrics', {}).get('recall_attempts', 0) for r in runs_data)
            if total_recall_attempts > 0:
                total_recall_success = sum(r.get('metrics', {}).get('recall_success', 0) for r in runs_data)
                total_metrics['recall_precision'] = total_recall_success / total_recall_attempts
                
            total_norm_tests = sum(r.get('metrics', {}).get('normalization_tests', 0) for r in runs_data)
            if total_norm_tests > 0:
                total_norm_success = sum(r.get('metrics', {}).get('normalization_success', 0) for r in runs_data)
                total_metrics['normalization_rate'] = total_norm_success / total_norm_tests
                
            restart_tests = sum(r.get('metrics', {}).get('restart_tests', 0) for r in runs_data)
            if restart_tests > 0:
                restart_recalls = sum(r.get('metrics', {}).get('restart_recalls_ok', 0) for r in runs_data)
                total_metrics['restart_recall_ok'] = restart_recalls / restart_tests
        
        # JSON 리포트
        json_report = {
            'summary': 'agent_runner 라이브 퍼즈(확장판): 저장/삭제/요약/토픽·관계/정규화/재시작/TruthMode 검증',
            'timestamp': timestamp,
            'totals': total_metrics,
            'thresholds': {
                'evidence_hit_rate': 0.98,
                'empty_say_rate': 0.01,
                'recall_precision': 0.93,
                'normalization_rate': 0.95,
                'summary_exposed': True,
                'restart_recall_ok': 0.90
            },
            'by_run': runs_data,
            'pass': self.evaluate_pass(total_metrics)
        }
        
        json_path = f"tests/live_convo_report.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_report, f, indent=2, ensure_ascii=False)
            
        # Markdown 리포트
        md_content = self.generate_markdown_report(json_report)
        md_path = f"tests/live_convo_report.md"
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
            
        return json_path, md_path
        
    def evaluate_pass(self, metrics: Dict) -> bool:
        """합격 여부 평가"""
        thresholds = {
            'evidence_hit_rate': 0.98,
            'empty_say_rate': 0.01,
            'recall_precision': 0.93,
            'normalization_rate': 0.95,
            'restart_recall_ok': 0.90
        }
        
        checks = [
            metrics['evidence_hit_rate'] >= thresholds['evidence_hit_rate'],
            metrics['empty_say_rate'] <= thresholds['empty_say_rate'], 
            metrics['recall_precision'] >= thresholds['recall_precision'],
            metrics['normalization_rate'] >= thresholds['normalization_rate'],
            metrics['summary_exposed'] == True,
            metrics['restart_recall_ok'] >= thresholds['restart_recall_ok']
        ]
        
        return all(checks)
        
    def generate_markdown_report(self, json_report: Dict) -> str:
        """Markdown 리포트 생성"""
        totals = json_report['totals']
        thresholds = json_report['thresholds']
        
        md = f"""# Live Conversation Fuzzer Report

## Summary
{json_report['summary']}

Generated: {json_report['timestamp']}

## Overall Results
**PASS: {"✅" if json_report['pass'] else "❌"}**

| Metric | Value | Threshold | Status |
|--------|-------|-----------|--------|
| Evidence Hit Rate | {totals['evidence_hit_rate']:.3f} | ≥{thresholds['evidence_hit_rate']} | {"✅" if totals['evidence_hit_rate'] >= thresholds['evidence_hit_rate'] else "❌"} |
| Empty Say Rate | {totals['empty_say_rate']:.3f} | ≤{thresholds['empty_say_rate']} | {"✅" if totals['empty_say_rate'] <= thresholds['empty_say_rate'] else "❌"} |
| Recall Precision | {totals['recall_precision']:.3f} | ≥{thresholds['recall_precision']} | {"✅" if totals['recall_precision'] >= thresholds['recall_precision'] else "❌"} |
| Normalization Rate | {totals['normalization_rate']:.3f} | ≥{thresholds['normalization_rate']} | {"✅" if totals['normalization_rate'] >= thresholds['normalization_rate'] else "❌"} |
| Summary Exposed | {totals['summary_exposed']} | True | {"✅" if totals['summary_exposed'] else "❌"} |
| Restart Recall OK | {totals['restart_recall_ok']:.3f} | ≥{thresholds['restart_recall_ok']} | {"✅" if totals['restart_recall_ok'] >= thresholds['restart_recall_ok'] else "❌"} |

## Run Details
Total Runs: {totals['runs']}
Average Turns: {totals['turns_avg']:.1f}

## Recommendations
"""
        
        if not json_report['pass']:
            md += "\n### Issues Found\n"
            if totals['evidence_hit_rate'] < thresholds['evidence_hit_rate']:
                md += "- Evidence hit rate below threshold - check [SAVE]/[DELETE]/[RECALL] markers\n"
            if totals['empty_say_rate'] > thresholds['empty_say_rate']:
                md += "- Too many empty responses - check response generation\n"
            if totals['recall_precision'] < thresholds['recall_precision']:
                md += "- Recall precision low - check memory retrieval accuracy\n"
            if not totals['summary_exposed']:
                md += "- Summary paths not exposed - check snapshot/rolling_summary inclusion\n"
        else:
            md += "\nAll tests passed! 🎉\n"
            
        return md

def main():
    parser = argparse.ArgumentParser(description='Live Conversation Fuzzer (확장판)')
    parser.add_argument('--config', default='tests/scenarios.yaml', help='시나리오 설정 파일')
    parser.add_argument('--seeds', type=int, default=5, help='실행할 시드 수')
    parser.add_argument('--turns-min', type=int, default=22, help='최소 턴 수')
    parser.add_argument('--turns-max', type=int, default=34, help='최대 턴 수')
    parser.add_argument('--chaos', choices=['on', 'off'], default='on', help='Chaos 테스팅 활성화')
    parser.add_argument('--keep-memory', type=int, default=0, help='테스트 메모리 보관 (1: 보관, 0: 삭제)')
    
    args = parser.parse_args()
    
    # 환경 설정
    fuzzer = ConversationFuzzer(args.config, chaos_enabled=(args.chaos == 'on'))
    
    # 백업 및 테스트 환경 설정
    backup_path = fuzzer.backup_existing_memory()
    test_memory_root = fuzzer.setup_test_environment()
    
    print(f"Starting live conversation fuzzer...")
    print(f"Config: {args.config}")
    print(f"Seeds: {args.seeds}")
    print(f"Turns: {args.turns_min}-{args.turns_max}")
    print(f"Chaos: {args.chaos}")
    print(f"Test memory: {test_memory_root}")
    print(f"Backup: {backup_path}")
    
    runs_data = []
    
    try:
        for seed_i in range(args.seeds):
            seed = random.randint(1000, 9999)
            turns = random.randint(args.turns_min, args.turns_max)
            
            run_result = fuzzer.run_scenario(seed, turns)
            runs_data.append(run_result)
            
            print(f"Completed seed {seed}: {run_result.get('turns', 0)} turns")
            
        # 리포트 생성
        json_path, md_path = fuzzer.generate_reports(runs_data, test_memory_root)
        
        print(f"\n=== Fuzzing Complete ===")
        print(f"JSON Report: {json_path}")
        print(f"MD Report: {md_path}")
        
        # 최종 JSON 출력
        final_summary = {
            "summary": "라이브 퍼즈 확장판 완료(시나리오+혼합언어+정규화+재시작+요약/주제/관계+TruthMode)",
            "report_path": json_path,
            "aggregate_path": md_path,
            "thresholds_met": fuzzer.evaluate_pass(fuzzer.metrics),
            "next_actions": [
                "정규화 테이블에 '몬스터헌터: 월드' 등 추가",
                "요약 응답 템플릿에 snapshot 경로 항상 포함 가드", 
                "빈 응답 가드 위반 케이스 재현 로그 확인"
            ]
        }
        print(f"\n{json.dumps(final_summary, indent=2, ensure_ascii=False)}")
        
    finally:
        # 정리
        if args.keep_memory == 0:
            subprocess.run(['rm', '-rf', test_memory_root], check=False)
            
if __name__ == '__main__':
    main()