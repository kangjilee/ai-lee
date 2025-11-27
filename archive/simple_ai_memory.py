#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 직접 제어 단순 메모리 시스템
- 복잡한 중간 단계 제거
- AI가 대화를 직접 분석하여 메모리 관리
- 단일 JSON 파일 기반
"""

import json
import os
import re
from datetime import datetime
from typing import Dict, Any, Optional, List

class SimpleAIMemory:
    """AI가 직접 제어하는 단순한 메모리 시스템"""
    
    def __init__(self, memory_file: str = "memory/simple_memory.json"):
        self.memory_file = memory_file
        self.memory_data = {}
        
        # 메모리 파일 디렉토리 생성
        os.makedirs(os.path.dirname(self.memory_file), exist_ok=True)
        
        # 기존 메모리 로드
        self._load_memory()
        
        print(f"[SimpleAIMemory] 초기화 완료: {self.memory_file}")
    
    def _load_memory(self):
        """메모리 파일 로드"""
        try:
            if os.path.exists(self.memory_file):
                with open(self.memory_file, 'r', encoding='utf-8') as f:
                    self.memory_data = json.load(f)
                print(f"[SimpleAIMemory] 기존 메모리 로드: {len(self.memory_data)} 항목")
            else:
                self.memory_data = {
                    "user": {},
                    "conversations": [],
                    "last_updated": datetime.now().isoformat()
                }
                print("[SimpleAIMemory] 새 메모리 초기화")
        except Exception as e:
            print(f"[SimpleAIMemory] 메모리 로드 실패: {e}")
            self.memory_data = {
                "user": {},
                "conversations": [],
                "last_updated": datetime.now().isoformat()
            }
    
    def _save_memory(self):
        """메모리 파일 저장"""
        try:
            self.memory_data["last_updated"] = datetime.now().isoformat()
            with open(self.memory_file, 'w', encoding='utf-8') as f:
                json.dump(self.memory_data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"[SimpleAIMemory] 메모리 저장 실패: {e}")
            return False
    
    def analyze_and_store_conversation(self, user_input: str, ai_response: str = "") -> Dict[str, Any]:
        """
        대화를 분석하여 개인정보 자동 추출 및 저장
        AI가 직접 판단하는 핵심 함수
        """
        analysis_result = {
            "stored_info": [],
            "retrieved_info": [],
            "conversation_saved": False
        }
        
        try:
            # 1. 대화 기록 저장
            conversation_entry = {
                "timestamp": datetime.now().isoformat(),
                "user": user_input,
                "ai": ai_response
            }
            self.memory_data["conversations"].append(conversation_entry)
            analysis_result["conversation_saved"] = True
            
            # 2. 개인정보 패턴 분석 및 저장
            user_input_lower = user_input.lower().strip()
            
            # A. 이름 정보 추출
            name_patterns = [
                r"내\s*이름(?:은|이)?\s*([가-힣]{2,})\s*(?:이야|야|입니다|이다|기억해)",
                r"([가-힣]{2,})\s*(?:이야|야|입니다|이다).*(?:내\s*이름|나\s*이름)",
                r"([가-힣]{2,})\s*기억해"
            ]
            
            for pattern in name_patterns:
                match = re.search(pattern, user_input)
                if match:
                    name = match.group(1).strip()
                    if name and len(name) >= 2 and name not in ["뭐야", "뭐지", "어디", "몇살"]:
                        self.memory_data["user"]["name"] = name
                        analysis_result["stored_info"].append(f"사용자 이름: {name}")
                        break
            
            # B. 아들 이름 정보 추출
            son_name_patterns = [
                r"우리\s*아들\s*이름(?:은|이)?\s*([가-힣]{2,})\s*(?:이야|야|입니다|이다|기억해)",
                r"내\s*아들\s*이름(?:은|이)?\s*([가-힣]{2,})\s*(?:이야|야|입니다|이다|기억해)",
                r"아들\s*이름(?:은|이)?\s*([가-힣]{2,})\s*(?:이야|야|입니다|이다)"
            ]
            
            for pattern in son_name_patterns:
                match = re.search(pattern, user_input)
                if match:
                    son_name = match.group(1).strip()
                    if son_name and len(son_name) >= 2:
                        if "family" not in self.memory_data["user"]:
                            self.memory_data["user"]["family"] = {}
                        self.memory_data["user"]["family"]["son_name"] = son_name
                        analysis_result["stored_info"].append(f"아들 이름: {son_name}")
                        break
            
            # C. 나이 정보 추출
            age_patterns = [
                r"내\s*나이(?:는|가)?\s*(\d{1,2})\s*(?:살|세|입니다|이야|야)",
                r"(\d{1,2})\s*살.*(?:내\s*나이|나이가)"
            ]
            
            for pattern in age_patterns:
                match = re.search(pattern, user_input)
                if match:
                    age = match.group(1).strip()
                    if age and age.isdigit():
                        self.memory_data["user"]["age"] = int(age)
                        analysis_result["stored_info"].append(f"나이: {age}살")
                        break
            
            # D. 취미 정보 추출
            hobby_patterns = [
                r"내\s*취미(?:는|가)?\s*([가-힣\s]+)\s*(?:이야|야|입니다|이다|기억해)",
                r"([가-힣\s]+)\s*(?:좋아해|즐겨해).*(?:취미|hobby)"
            ]
            
            for pattern in hobby_patterns:
                match = re.search(pattern, user_input)
                if match:
                    hobby = match.group(1).strip()
                    if hobby and len(hobby) >= 2:
                        self.memory_data["user"]["hobby"] = hobby
                        analysis_result["stored_info"].append(f"취미: {hobby}")
                        break
            
            # 3. 메모리 저장
            if analysis_result["stored_info"]:
                self._save_memory()
            
            return analysis_result
            
        except Exception as e:
            print(f"[SimpleAIMemory] 분석 실패: {e}")
            return analysis_result
    
    def get_user_info(self, query: str) -> Dict[str, Any]:
        """사용자 정보 조회"""
        try:
            query_lower = query.lower().strip()
            result = {
                "found": False,
                "info": {},
                "response": ""
            }
            
            # 이름 조회
            if any(keyword in query_lower for keyword in ["내 이름", "내이름", "나 이름"]):
                if "name" in self.memory_data["user"]:
                    result["found"] = True
                    result["info"]["name"] = self.memory_data["user"]["name"]
                    result["response"] = f"당신의 이름은 {self.memory_data['user']['name']}입니다."
                else:
                    result["response"] = "죄송합니다. 아직 이름을 기억하지 못하고 있어요."
            
            # 아들 이름 조회  
            elif any(keyword in query_lower for keyword in ["우리 아들", "내 아들", "아들 이름"]):
                if "family" in self.memory_data["user"] and "son_name" in self.memory_data["user"]["family"]:
                    result["found"] = True
                    result["info"]["son_name"] = self.memory_data["user"]["family"]["son_name"]
                    result["response"] = f"아들 이름은 {self.memory_data['user']['family']['son_name']}입니다."
                else:
                    result["response"] = "죄송합니다. 아직 아들 이름을 기억하지 못하고 있어요."
            
            # 나이 조회
            elif any(keyword in query_lower for keyword in ["내 나이", "내나이", "나 나이", "몇살"]):
                if "age" in self.memory_data["user"]:
                    result["found"] = True
                    result["info"]["age"] = self.memory_data["user"]["age"]
                    result["response"] = f"당신의 나이는 {self.memory_data['user']['age']}살입니다."
                else:
                    result["response"] = "죄송합니다. 아직 나이를 기억하지 못하고 있어요."
            
            # 취미 조회
            elif any(keyword in query_lower for keyword in ["내 취미", "내취미", "나 취미"]):
                if "hobby" in self.memory_data["user"]:
                    result["found"] = True
                    result["info"]["hobby"] = self.memory_data["user"]["hobby"]
                    result["response"] = f"당신의 취미는 {self.memory_data['user']['hobby']}입니다."
                else:
                    result["response"] = "죄송합니다. 아직 취미를 기억하지 못하고 있어요."
            
            return result
            
        except Exception as e:
            print(f"[SimpleAIMemory] 조회 실패: {e}")
            return {"found": False, "info": {}, "response": "메모리 조회 중 오류가 발생했습니다."}
    
    def get_all_memory(self) -> Dict[str, Any]:
        """전체 메모리 조회"""
        return self.memory_data.copy()
    
    def clear_memory(self):
        """메모리 초기화"""
        self.memory_data = {
            "user": {},
            "conversations": [],
            "last_updated": datetime.now().isoformat()
        }
        self._save_memory()
        print("[SimpleAIMemory] 메모리 초기화 완료")

# 전역 인스턴스
simple_memory = SimpleAIMemory()

# 편의 함수들
def analyze_conversation(user_input: str, ai_response: str = "") -> Dict[str, Any]:
    """대화 분석 및 저장"""
    return simple_memory.analyze_and_store_conversation(user_input, ai_response)

def get_memory_info(query: str) -> Dict[str, Any]:
    """메모리 정보 조회"""
    return simple_memory.get_user_info(query)

def get_full_memory() -> Dict[str, Any]:
    """전체 메모리 조회"""
    return simple_memory.get_all_memory()

def clear_all_memory():
    """전체 메모리 초기화"""
    simple_memory.clear_memory()

# 테스트 함수
def test_simple_memory():
    """단순 메모리 시스템 테스트"""
    print("=== 단순 AI 메모리 시스템 테스트 ===")
    
    # 1. 메모리 초기화
    clear_all_memory()
    
    # 2. 정보 저장 테스트
    test_inputs = [
        "내 이름은 이강지야",
        "우리 아들 이름은 이은우야", 
        "내 나이는 35살이야",
        "내 취미는 독서야"
    ]
    
    print("\n1. 정보 저장 테스트:")
    for inp in test_inputs:
        result = analyze_conversation(inp)
        print(f"입력: {inp}")
        print(f"저장: {result['stored_info']}")
    
    # 3. 정보 조회 테스트
    test_queries = [
        "내 이름 뭐야?",
        "우리 아들 이름 뭐야?",
        "내 나이 몇살이야?",
        "내 취미 뭐야?"
    ]
    
    print("\n2. 정보 조회 테스트:")
    for query in test_queries:
        result = get_memory_info(query)
        print(f"질문: {query}")
        print(f"답변: {result['response']}")
        print(f"발견: {result['found']}")
    
    # 4. 전체 메모리 확인
    print("\n3. 전체 메모리:")
    memory = get_full_memory()
    print(json.dumps(memory["user"], ensure_ascii=False, indent=2))

if __name__ == "__main__":
    test_simple_memory()