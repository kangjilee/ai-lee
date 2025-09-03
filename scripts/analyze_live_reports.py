#!/usr/bin/env python3
"""
라이브 퍼즈 리포트 집계 및 분석
여러 차수의 테스트 결과를 합산하여 종합 분석 제공
"""

import os
import sys
import json
import glob
from typing import Dict, List, Any, Tuple
from datetime import datetime
from collections import Counter, defaultdict

class LiveReportAnalyzer:
    def __init__(self):
        self.reports = []
        self.aggregated_data = {}
        self.failure_patterns = Counter()
        self.recommendations = []
        
    def load_reports(self, pattern: str = "tests/live_convo_report*.json") -> int:
        """리포트 파일들 로드"""
        report_files = glob.glob(pattern)
        loaded_count = 0
        
        for file_path in report_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    report_data = json.load(f)
                    self.reports.append({
                        'file_path': file_path,
                        'data': report_data
                    })
                    loaded_count += 1
                    print(f"📄 Loaded: {file_path}")
            except Exception as e:
                print(f"❌ Failed to load {file_path}: {e}")
                
        print(f"📊 Total reports loaded: {loaded_count}")
        return loaded_count
        
    def extract_failure_patterns(self, report_data: Dict):
        """실패 패턴 추출"""
        # Top failures 추출
        if 'top_failures' in report_data:
            for failure in report_data['top_failures']:
                pattern = failure.get('pattern', 'Unknown pattern')
                count = failure.get('count', 1)
                self.failure_patterns[pattern] += count
                
        # 개별 run 실패 분석
        if 'by_run' in report_data:
            for run in report_data['by_run']:
                metrics = run.get('metrics', {})
                anomalies = run.get('anomalies', [])
                
                # 메트릭 기반 실패 패턴
                if metrics.get('evidence_hit_rate', 0) < 0.98:
                    self.failure_patterns['Evidence hit rate below threshold'] += 1
                    
                if metrics.get('empty_say_rate', 0) > 0.01:
                    self.failure_patterns['Empty response rate too high'] += 1
                    
                if metrics.get('recall_precision', 0) < 0.93:
                    self.failure_patterns['Recall precision below threshold'] += 1
                    
                if metrics.get('normalization_rate', 0) < 0.95:
                    self.failure_patterns['Normalization rate below threshold'] += 1
                    
                # Anomalies 추가
                for anomaly in anomalies:
                    self.failure_patterns[f"Anomaly: {anomaly}"] += 1
                    
    def aggregate_metrics(self):
        """메트릭 집계"""
        if not self.reports:
            return
            
        # 집계 초기화
        total_runs = 0
        metrics_sum = defaultdict(float)
        metrics_count = defaultdict(int)
        pass_count = 0
        
        for report_info in self.reports:
            report_data = report_info['data']
            
            # Pass/Fail 카운트
            if report_data.get('pass', False):
                pass_count += 1
                
            # 전체 메트릭 합계
            totals = report_data.get('totals', {})
            runs_in_report = totals.get('runs', 0)
            total_runs += runs_in_report
            
            # 가중 평균을 위한 합계 계산
            for metric, value in totals.items():
                if isinstance(value, (int, float)) and metric != 'runs':
                    metrics_sum[metric] += value * runs_in_report
                    metrics_count[metric] += runs_in_report
                elif metric == 'summary_exposed' and value:
                    metrics_sum[metric] += runs_in_report
                    metrics_count[metric] += runs_in_report
                    
            # 실패 패턴 추출
            self.extract_failure_patterns(report_data)
            
        # 평균 계산
        self.aggregated_data = {
            'total_reports': len(self.reports),
            'total_runs': total_runs,
            'pass_rate': pass_count / len(self.reports) if self.reports else 0,
            'metrics': {}
        }
        
        for metric in metrics_sum:
            if metrics_count[metric] > 0:
                if metric == 'summary_exposed':
                    # Boolean 메트릭은 비율로
                    self.aggregated_data['metrics'][metric] = metrics_sum[metric] / metrics_count[metric]
                else:
                    self.aggregated_data['metrics'][metric] = metrics_sum[metric] / metrics_count[metric]
                    
    def generate_recommendations(self):
        """개선 권고사항 생성"""
        metrics = self.aggregated_data.get('metrics', {})
        
        # 임계값 정의
        thresholds = {
            'evidence_hit_rate': 0.98,
            'empty_say_rate': 0.01,
            'recall_precision': 0.93,
            'normalization_rate': 0.95,
            'summary_exposed': 0.8,
            'restart_recall_ok': 0.90
        }
        
        # 메트릭별 권고
        if metrics.get('evidence_hit_rate', 0) < thresholds['evidence_hit_rate']:
            self.recommendations.append({
                'priority': 'HIGH',
                'issue': 'Evidence hit rate below threshold',
                'suggestion': 'Check [SAVE]/[DELETE]/[RECALL] marker generation in agent responses',
                'target_files': ['agent_runner.py', 'hybrid_memory_handler.py']
            })
            
        if metrics.get('empty_say_rate', 0) > thresholds['empty_say_rate']:
            self.recommendations.append({
                'priority': 'HIGH', 
                'issue': 'Too many empty responses',
                'suggestion': 'Implement response quality guard in run_turn function',
                'target_files': ['agent_runner.py']
            })
            
        if metrics.get('recall_precision', 0) < thresholds['recall_precision']:
            self.recommendations.append({
                'priority': 'MEDIUM',
                'issue': 'Low recall precision',
                'suggestion': 'Improve memory retrieval accuracy and key-value normalization',
                'target_files': ['memory/memory_store.py', 'hybrid_memory_handler.py']
            })
            
        if metrics.get('normalization_rate', 0) < thresholds['normalization_rate']:
            self.recommendations.append({
                'priority': 'MEDIUM',
                'issue': 'Normalization rate below threshold',
                'suggestion': 'Expand normalization table with more game titles and common variations',
                'target_files': ['hybrid_memory_handler.py']
            })
            
        if metrics.get('summary_exposed', 0) < thresholds['summary_exposed']:
            self.recommendations.append({
                'priority': 'LOW',
                'issue': 'Summary paths not consistently exposed',
                'suggestion': 'Always include snapshot/rolling_summary paths in summary responses',
                'target_files': ['agent_runner.py', 'llm_analysis_bridge.py']
            })
            
        # Top 실패 패턴 기반 권고
        top_failures = self.failure_patterns.most_common(5)
        for pattern, count in top_failures:
            if count >= 3:  # 3회 이상 반복된 실패만
                self.recommendations.append({
                    'priority': 'MEDIUM',
                    'issue': f'Recurring failure: {pattern}',
                    'suggestion': f'Investigate and fix root cause (occurred {count} times)',
                    'target_files': ['Multiple files may be involved']
                })
                
    def generate_markdown_report(self) -> str:
        """Markdown 종합 리포트 생성"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        md = f"""# Live Conversation Fuzzer - Aggregate Analysis Report

Generated: {timestamp}

## Executive Summary

| Metric | Value |
|--------|-------|
| Total Reports Analyzed | {self.aggregated_data['total_reports']} |
| Total Test Runs | {self.aggregated_data['total_runs']} |
| Overall Pass Rate | {self.aggregated_data['pass_rate']:.2%} |

## Aggregated Metrics

| Metric | Average Value | Threshold | Status |
|--------|---------------|-----------|---------|
"""

        # 메트릭 테이블
        thresholds = {
            'evidence_hit_rate': ('≥0.98', 0.98, 'higher'),
            'empty_say_rate': ('≤0.01', 0.01, 'lower'),
            'recall_precision': ('≥0.93', 0.93, 'higher'),
            'normalization_rate': ('≥0.95', 0.95, 'higher'),
            'summary_exposed': ('≥0.8', 0.8, 'higher'),
            'restart_recall_ok': ('≥0.90', 0.90, 'higher')
        }
        
        for metric, value in self.aggregated_data['metrics'].items():
            if metric in thresholds:
                threshold_str, threshold_val, direction = thresholds[metric]
                
                if direction == 'higher':
                    status = "✅" if value >= threshold_val else "❌"
                else:  # lower
                    status = "✅" if value <= threshold_val else "❌"
                    
                if isinstance(value, bool):
                    value_str = str(value)
                else:
                    value_str = f"{value:.3f}"
                    
                md += f"| {metric.replace('_', ' ').title()} | {value_str} | {threshold_str} | {status} |\n"
                
        md += f"""
## Top Failure Patterns

"""
        
        if self.failure_patterns:
            for pattern, count in self.failure_patterns.most_common(10):
                md += f"- **{pattern}**: {count} occurrences\n"
        else:
            md += "No significant failure patterns detected. 🎉\n"
            
        md += f"""
## Recommendations

"""
        
        if self.recommendations:
            # Priority별 정렬
            high_priority = [r for r in self.recommendations if r['priority'] == 'HIGH']
            medium_priority = [r for r in self.recommendations if r['priority'] == 'MEDIUM']
            low_priority = [r for r in self.recommendations if r['priority'] == 'LOW']
            
            for priority, recs in [('HIGH', high_priority), ('MEDIUM', medium_priority), ('LOW', low_priority)]:
                if recs:
                    md += f"\n### {priority} Priority\n\n"
                    for i, rec in enumerate(recs, 1):
                        md += f"""**{i}. {rec['issue']}**
- **Suggestion**: {rec['suggestion']}
- **Target Files**: {', '.join(rec['target_files'])}

"""
        else:
            md += "No specific recommendations. System performing well! 🚀\n"
            
        md += f"""
## Test Coverage Analysis

- **Scenario Categories Tested**: Profile, Preferences, Joint Activities, Queries, Corrections, Tool Truth, Multilingual
- **Chaos Testing**: Latency injection, line drops, random restarts
- **State Model Validation**: Expected vs actual memory state tracking
- **Normalization Testing**: Game titles, names, typos
- **Restart Resilience**: Memory persistence after process restart

## Next Steps

1. **Address HIGH priority recommendations immediately**
2. **Review recurring failure patterns**
3. **Expand test scenarios based on findings**
4. **Consider adding new edge cases to fuzzer**
5. **Update thresholds if consistently exceeded**

---
*Report generated by AI-LEE Live Conversation Fuzzer Analyzer*
"""
        
        return md
        
    def save_aggregate_report(self, output_path: str = "tests/live_convo_aggregate.md"):
        """집계 리포트 저장"""
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(self.generate_markdown_report())
            
        print(f"📝 Aggregate report saved to: {output_path}")
        
        # JSON 형태의 원시 데이터도 저장
        json_path = output_path.replace('.md', '_data.json')
        json_data = {
            'aggregated_data': self.aggregated_data,
            'failure_patterns': dict(self.failure_patterns.most_common()),
            'recommendations': self.recommendations,
            'timestamp': datetime.now().isoformat()
        }
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)
            
        print(f"📊 Raw data saved to: {json_path}")
        
        return output_path, json_path

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Analyze Live Conversation Fuzzer Reports')
    parser.add_argument('--pattern', 
                       default='tests/live_convo_report*.json',
                       help='파일 패턴 (glob)')
    parser.add_argument('--output',
                       default='tests/live_convo_aggregate.md',
                       help='출력 파일 경로')
    
    args = parser.parse_args()
    
    print("📈 Starting Live Report Analysis...")
    
    analyzer = LiveReportAnalyzer()
    
    # 리포트 로드
    report_count = analyzer.load_reports(args.pattern)
    
    if report_count == 0:
        print("❌ No reports found to analyze")
        sys.exit(1)
        
    # 분석 실행
    print("🔍 Aggregating metrics...")
    analyzer.aggregate_metrics()
    
    print("💡 Generating recommendations...")
    analyzer.generate_recommendations()
    
    # 리포트 저장
    print("📝 Generating aggregate report...")
    md_path, json_path = analyzer.save_aggregate_report(args.output)
    
    # 요약 출력
    summary = {
        'analysis_summary': f'{report_count} reports analyzed',
        'total_runs': analyzer.aggregated_data['total_runs'],
        'pass_rate': analyzer.aggregated_data['pass_rate'],
        'top_failures': list(analyzer.failure_patterns.most_common(3)),
        'high_priority_recommendations': len([r for r in analyzer.recommendations if r['priority'] == 'HIGH']),
        'markdown_report': md_path,
        'json_data': json_path
    }
    
    print(f"\n🏁 Analysis Complete!")
    print(f"   Reports Analyzed: {report_count}")
    print(f"   Total Runs: {analyzer.aggregated_data['total_runs']}")
    print(f"   Pass Rate: {analyzer.aggregated_data['pass_rate']:.2%}")
    print(f"   High Priority Issues: {summary['high_priority_recommendations']}")
    
    print(f"\n{json.dumps(summary, indent=2, ensure_ascii=False)}")
    
if __name__ == '__main__':
    main()