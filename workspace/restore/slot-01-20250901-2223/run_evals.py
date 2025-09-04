#!/usr/bin/env python3
"""
AI-LEE Evaluation Runner
Runs smoke tests and other evaluations defined in evals/ directory
"""

import os
import sys
import yaml
import json
import subprocess
from datetime import datetime
from pathlib import Path

class EvalRunner:
    def __init__(self, verbose=True):
        self.verbose = verbose
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'tests': [],
            'summary': {'total': 0, 'passed': 0, 'failed': 0, 'skipped': 0}
        }
    
    def log(self, message, level="INFO"):
        if self.verbose:
            timestamp = datetime.now().strftime('%H:%M:%S')
            print(f"[{timestamp}] {level}: {message}")
    
    def load_smoke_config(self):
        """Load smoke test configuration"""
        config_path = "evals/smoke.yaml"
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            self.log(f"ERROR: {config_path} not found", "ERROR")
            return None
        except yaml.YAMLError as e:
            self.log(f"ERROR: Invalid YAML in {config_path}: {e}", "ERROR")
            return None
    
    def run_filesystem_test(self, test):
        """Run filesystem-based tests"""
        self.log(f"Running filesystem test: {test['name']}")
        passed = 0
        failed = 0
        
        for check in test['checks']:
            path = check['path']
            check_type = check['type']
            required = check.get('required', True)
            readable = check.get('readable', False)
            
            if check_type == 'directory':
                if os.path.isdir(path):
                    self.log(f"  [OK] Directory exists: {path}")
                    passed += 1
                else:
                    self.log(f"  [FAIL] Directory missing: {path}", "ERROR")
                    failed += 1
                    
            elif check_type == 'file':
                if os.path.isfile(path):
                    self.log(f"  [OK] File exists: {path}")
                    if readable:
                        try:
                            with open(path, 'r', encoding='utf-8') as f:
                                f.read(1)  # Try to read first character
                            self.log(f"    [OK] File is readable: {path}")
                        except Exception as e:
                            self.log(f"    [FAIL] File not readable: {path} - {e}", "ERROR")
                            failed += 1
                            continue
                    passed += 1
                else:
                    if required:
                        self.log(f"  [FAIL] File missing: {path}", "ERROR")
                        failed += 1
                    else:
                        self.log(f"  [SKIP] File missing (optional): {path}", "INFO")
                        # Don't count as failure for optional files
        
        return {'passed': passed, 'failed': failed, 'skipped': 0}
    
    def run_script_test(self, test):
        """Run script-based tests"""
        self.log(f"Running script test: {test['name']}")
        passed = 0
        failed = 0
        
        for check in test['checks']:
            path = check['path']
            script_type = check['type']
            
            if os.path.isfile(path):
                self.log(f"  [OK] Script exists: {path}")
                passed += 1
            else:
                self.log(f"  [FAIL] Script missing: {path}", "ERROR")
                failed += 1
        
        return {'passed': passed, 'failed': failed, 'skipped': 0}
    
    def run_operation_test(self, test):
        """Run operation-based tests"""
        self.log(f"Running operation test: {test['name']}")
        passed = 0
        failed = 0
        temp_files = []
        
        for check in test['checks']:
            action = check['action']
            
            if action == 'write':
                path = check['path']
                content = check['content']
                cleanup = check.get('cleanup', False)
                
                try:
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, 'w', encoding='utf-8') as f:
                        f.write(content)
                    self.log(f"  [OK] File written: {path}")
                    if cleanup:
                        temp_files.append(path)
                    passed += 1
                except Exception as e:
                    self.log(f"  [FAIL] Failed to write file: {path} - {e}", "ERROR")
                    failed += 1
                    
            elif action == 'read':
                path = check['path']
                expected = check.get('expected', '')
                
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    if expected and content != expected:
                        self.log(f"  [FAIL] File content mismatch: {path}", "ERROR")
                        failed += 1
                    else:
                        self.log(f"  [OK] File read successfully: {path}")
                        passed += 1
                except Exception as e:
                    self.log(f"  [FAIL] Failed to read file: {path} - {e}", "ERROR")
                    failed += 1
        
        # Cleanup temp files
        for temp_file in temp_files:
            try:
                os.remove(temp_file)
                self.log(f"  [OK] Cleaned up temp file: {temp_file}")
            except Exception as e:
                self.log(f"  [WARN] Failed to cleanup temp file: {temp_file} - {e}", "WARN")
        
        return {'passed': passed, 'failed': failed, 'skipped': 0}
    
    def run_integration_test(self, test):
        """Run integration tests"""
        self.log(f"Running integration test: {test['name']}")
        passed = 0
        failed = 0
        
        for check in test['checks']:
            action = check['action']
            
            if action == 'run_script':
                script = check['script']
                expect_success = check.get('expect_success', True)
                
                try:
                    result = subprocess.run(script, shell=True, capture_output=True, text=True, timeout=30)
                    if (result.returncode == 0) == expect_success:
                        self.log(f"  [OK] Script executed as expected: {script}")
                        passed += 1
                    else:
                        self.log(f"  [FAIL] Script execution failed: {script}", "ERROR")
                        self.log(f"    stdout: {result.stdout}", "DEBUG")
                        self.log(f"    stderr: {result.stderr}", "DEBUG")
                        failed += 1
                except subprocess.TimeoutExpired:
                    self.log(f"  [FAIL] Script timeout: {script}", "ERROR")
                    failed += 1
                except Exception as e:
                    self.log(f"  [FAIL] Script error: {script} - {e}", "ERROR")
                    failed += 1
                    
            elif action == 'check_content':
                path = check['path']
                contains = check.get('contains', [])
                
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    all_found = True
                    for pattern in contains:
                        if pattern not in content:
                            self.log(f"  [FAIL] Pattern not found in {path}: {pattern}", "ERROR")
                            all_found = False
                    
                    if all_found:
                        self.log(f"  [OK] All patterns found in: {path}")
                        passed += 1
                    else:
                        failed += 1
                        
                except Exception as e:
                    self.log(f"  [FAIL] Failed to check content: {path} - {e}", "ERROR")
                    failed += 1
        
        return {'passed': passed, 'failed': failed, 'skipped': 0}
    
    def run_smoke_tests(self):
        """Run all smoke tests"""
        self.log("Starting smoke tests...")
        
        config = self.load_smoke_config()
        if not config:
            return False
        
        self.log(f"Loaded config: {config['name']} {config['version']}")
        
        overall_success = True
        
        for test in config['tests']:
            test_type = test['type']
            
            if test_type == 'filesystem':
                result = self.run_filesystem_test(test)
            elif test_type == 'script':
                result = self.run_script_test(test)
            elif test_type == 'operation':
                result = self.run_operation_test(test)
            elif test_type == 'integration':
                result = self.run_integration_test(test)
            else:
                self.log(f"Unknown test type: {test_type}", "ERROR")
                result = {'passed': 0, 'failed': 1, 'skipped': 0}
            
            # Record test result
            test_result = {
                'name': test['name'],
                'type': test_type,
                'description': test.get('description', ''),
                'passed': result['passed'],
                'failed': result['failed'],
                'skipped': result['skipped'],
                'success': result['failed'] == 0
            }
            
            self.results['tests'].append(test_result)
            
            # Update summary
            self.results['summary']['total'] += 1
            if test_result['success']:
                self.results['summary']['passed'] += 1
                self.log(f"[PASS] {test['name']}")
            else:
                self.results['summary']['failed'] += 1
                self.log(f"[FAIL] {test['name']}", "ERROR")
                overall_success = False
        
        return overall_success
    
    def update_runlog(self, success):
        """Update the run log"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        summary = self.results['summary']
        status = "PASS" if success else "FAIL"
        
        log_entry = f"[{timestamp}] EVAL: Smoke tests {status} - {summary['passed']}/{summary['total']} passed\n"
        
        try:
            with open('RUNLOG.md', 'a', encoding='utf-8') as f:
                f.write(log_entry)
            self.log("Updated RUNLOG.md")
        except Exception as e:
            self.log(f"Failed to update RUNLOG: {e}", "ERROR")
    
    def print_summary(self):
        """Print test summary"""
        summary = self.results['summary']
        print("\n" + "="*50)
        print("SMOKE TEST RESULTS")
        print("="*50)
        print(f"Total Tests: {summary['total']}")
        print(f"Passed: {summary['passed']}")
        print(f"Failed: {summary['failed']}")
        print(f"Success Rate: {(summary['passed']/summary['total']*100):.1f}%" if summary['total'] > 0 else "N/A")
        print("="*50)
        
        if summary['failed'] > 0:
            print("\nFAILED TESTS:")
            for test in self.results['tests']:
                if not test['success']:
                    print(f"- {test['name']}: {test['failed']} failures")
        print()

def main():
    """Main function"""
    print("AI-LEE Evaluation Runner v0.1")
    print("-" * 40)
    
    runner = EvalRunner(verbose=True)
    
    success = runner.run_smoke_tests()
    runner.update_runlog(success)
    runner.print_summary()
    
    if not success:
        sys.exit(1)
    
    print("All smoke tests passed!")

if __name__ == '__main__':
    main()