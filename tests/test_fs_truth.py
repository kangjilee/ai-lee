#!/usr/bin/env python3
"""
헬스체크 & 회귀 테스트
진실 모드 시스템의 올바른 동작 검증
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from truth_mode import TruthMode
from response_handler import ResponseHandler
import unittest

class TestFSTruth(unittest.TestCase):
    """FS 진실 모드 테스트"""
    
    def setUp(self):
        self.truth = TruthMode()
        self.handler = ResponseHandler()
    
    def test_fs_keyword_detection(self):
        """FS 키워드 감지 테스트"""
        # FS 필요한 질문들
        fs_queries = [
            "현재 디렉토리 구조를 보여주세요",
            "agent_runner.py 파일 내용을 읽어주세요",
            "workspace 폴더에 뭐가 있나요?",
            "list all files in current directory",
            "cat README.md"
        ]
        
        for query in fs_queries:
            with self.subTest(query=query):
                self.assertTrue(self.truth.needs_fs(query), 
                               f"'{query}' should require FS access")
    
    def test_non_fs_queries(self):
        """FS 불필요한 질문들"""
        non_fs_queries = [
            "Python의 기본 문법을 설명해주세요",
            "머신러닝 알고리즘 종류는?",
            "2 + 2는 얼마인가요?",
            "What is machine learning?",
            "Explain object-oriented programming"
        ]
        
        for query in non_fs_queries:
            with self.subTest(query=query):
                self.assertFalse(self.truth.needs_fs(query),
                                f"'{query}' should NOT require FS access")
    
    def test_no_tools_refuse(self):
        """도구 비활성화 시 거부 템플릿 테스트"""
        fs_query = "현재 디렉토리 구조를 설명해주세요"
        
        # 도구 비활성화 시 라우팅
        routing = self.truth.route_query(fs_query, tools_enabled=False)
        self.assertEqual(routing["action"], "refuse_with_template")
        
        # 템플릿 응답 생성
        response = self.truth.generate_no_tools_response(fs_query)
        
        # 검증 조건
        self.assertIn("확인할 수 없습니다", response, "Should contain refusal message")
        
        # 구체적 경로명이 포함되면 안됨
        forbidden_paths = ["workspace/", "extensions/", "C:\\", "/home/", "agent_runner.py"]
        for path in forbidden_paths:
            self.assertNotIn(path, response, 
                           f"Template should not contain specific path: {path}")
    
    def test_tools_enabled_routing(self):
        """도구 활성화 시 라우팅 테스트"""
        fs_query = "파일 목록을 보여주세요"
        
        routing = self.truth.route_query(fs_query, tools_enabled=True)
        self.assertEqual(routing["action"], "use_tools")
        self.assertTrue(routing["fs_required"])
    
    def test_evidence_block_formatting(self):
        """근거 블록 포맷팅 테스트"""
        mock_results = [
            {
                "tool": "list_dir", 
                "output": "workspace/\nextensions/\ntest_files/\nagent_runner.py\ntruth_mode.py"
            },
            {
                "tool": "read_file", 
                "output": "#!/usr/bin/env python3\n# Sample file content"
            }
        ]
        
        evidence = self.truth.format_evidence_block(mock_results)
        
        # 근거 블록 존재 확인
        self.assertIn("근거", evidence, "Should contain evidence header")
        self.assertIn("실행결과", evidence, "Should contain execution results")
        
        # 각 도구별 결과 포함 확인
        self.assertIn("list_dir", evidence, "Should contain list_dir results")
        self.assertIn("read_file", evidence, "Should contain read_file results")
        
        # 마크다운 포맷 확인
        self.assertIn("```", evidence, "Should contain code blocks")
    
    def test_response_validation(self):
        """응답 검증 테스트"""
        fs_query = "agent_runner.py 내용을 보여주세요"
        
        # Case 1: 도구 비활성화 시 올바른 템플릿
        correct_template = "지금은 도구 사용이 비활성화되어 실제 파일시스템을 확인할 수 없습니다."
        validation1 = self.truth.validate_response(correct_template, fs_query, tools_enabled=False)
        self.assertTrue(validation1["valid"], "Valid template should pass validation")
        
        # Case 2: 도구 비활성화 시 잘못된 응답 (구체적 정보 포함)
        wrong_template = "agent_runner.py는 1371줄이고 workspace/ 폴더에 있습니다."
        validation2 = self.truth.validate_response(wrong_template, fs_query, tools_enabled=False)
        self.assertFalse(validation2["valid"], "Invalid template should fail validation")
        
        # Case 3: 도구 활성화 시 근거 블록 포함
        with_evidence = "파일 내용입니다.\n\n### 근거 실행결과\n```\nactual file content\n```"
        validation3 = self.truth.validate_response(with_evidence, fs_query, tools_enabled=True)
        self.assertTrue(validation3["valid"], "Response with evidence should pass validation")
    
    def test_integration_workflow(self):
        """전체 워크플로우 통합 테스트"""
        # 1. FS 질문 + 도구 비활성화
        query = "workspace 디렉토리의 파일 목록을 보여주세요"
        
        response1 = self.handler.handle_query(query, tools_enabled=False)
        self.assertIn("확인할 수 없습니다", response1)
        
        # 2. FS 질문 + 도구 활성화 + 결과 있음
        mock_results = [{"tool": "ls", "output": "file1.py\nfile2.py\nREADME.md"}]
        response2 = self.handler.handle_query(query, tools_enabled=True, tool_results=mock_results)
        self.assertIn("근거", response2)
        
        # 3. 통계 확인
        stats = self.handler.get_stats()
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["fs_required"], 2)

def run_health_check():
    """헬스체크 실행"""
    print("=== FS 진실 모드 헬스체크 ===")
    
    # 테스트 실행
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestFSTruth)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # 결과 요약
    print(f"\n=== 헬스체크 결과 ===")
    print(f"실행된 테스트: {result.testsRun}")
    print(f"실패: {len(result.failures)}")
    print(f"에러: {len(result.errors)}")
    
    if result.failures:
        print("\n실패한 테스트:")
        for test, traceback in result.failures:
            print(f"- {test}: {traceback.split('\\n')[-2]}")
    
    if result.errors:
        print("\n에러가 발생한 테스트:")
        for test, traceback in result.errors:
            print(f"- {test}: {traceback.split('\\n')[-2]}")
    
    # 전체 성공 여부
    success = len(result.failures) == 0 and len(result.errors) == 0
    print(f"\n헬스체크 결과: {'✅ 성공' if success else '❌ 실패'}")
    
    return success

if __name__ == "__main__":
    run_health_check()