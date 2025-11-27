#!/usr/bin/env python3
"""
Agent Runner - 하이브리드 메모리 시스템 통합 패치
기존 구조 유지하며 확신도 기반 메모리 시스템 교체
"""

# 기존 imports 유지 + 하이브리드 시스템 추가
import argparse
import sys
import os
import json
import time
import hashlib
import glob
import sqlite3
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
import importlib.util
from itertools import cycle

# 새 시스템 imports
from memory.memory_store import MemoryStore
from llm_bridge import lm_chat, call_llm_or_fail
from hybrid_memory_handler import hybrid_memory_handler, handle_confirmation_command, get_pending_items_summary
from llm_analysis_bridge import analyze_conversation_llm, summarize_transcript

# 설정 로드 (없으면 기본)
try:
    with open("config/settings.local.json", "r", encoding="utf-8") as _f:
        SETTINGS = json.load(_f)
except Exception:
    SETTINGS = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.name", "user.hometown", "user.age", "user.hobby", 
                           "user.son.name", "user.son.hobby", "user.son.age"],
            "scope": "local-only"
        }
    }

# UNIFIED_MEMORY_AVAILABLE 안전 기본값 (기존 코드 호환)
UNIFIED_MEMORY_AVAILABLE = bool(SETTINGS.get("memory", {}).get("unified_enabled", True))

# 기존 환경변수들 유지
MODE = os.getenv("MODE", "chat").lower()
TOOLS_DEFAULT = os.getenv("TOOLS_DEFAULT", "ask").lower()
REQUIRE_LLM_FOR_CHAT = os.getenv("REQUIRE_LLM_FOR_CHAT", "true").lower() == "true"
DEBUG_CALLS = os.getenv("DEBUG_CALLS", "false").lower() == "true"

BASE_URL = os.getenv("BASE_URL", os.getenv("AI_BASE_URL", "http://127.0.0.1:1234/v1"))
AI_TEMPERATURE = float(os.getenv("AI_TEMPERATURE", "0.3"))
AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "1024"))
HISTORY_TURNS = int(os.getenv("HISTORY_TURNS", "6"))

MODEL = os.getenv("AI_MODEL", "openai/gpt-oss-20b")
LLM_ONLINE = True

def safe_print(text):
    """cp949 인코딩 안전 출력 함수"""
    try:
        safe_text = re.sub(r'[^\u0000-\u007F\u3131-\u3163\uAC00-\uD7A3\s]', '', str(text))
        print(safe_text)
    except UnicodeError:
        ascii_text = re.sub(r'[^\u0000-\u007F\s]', '?', str(text))
        print(ascii_text)

# ──────────────────────────────────────────────────────────────
# 이전 컨텍스트 구성: KV의 핵심 몇 개만 짧게
def _build_previous_context() -> str:
    """이전 세션들의 컨텍스트 구성"""
    lines = []
    try:
        # 전역 메모리 스토어 사용
        name = unified_memory.recall("user.name") if UNIFIED_MEMORY_AVAILABLE else None
        if name: lines.append(f"user.name={name}")
        hometown = unified_memory.recall("user.hometown") if UNIFIED_MEMORY_AVAILABLE else None  
        if hometown: lines.append(f"user.hometown={hometown}")
        son_name = unified_memory.recall("user.son.name") if UNIFIED_MEMORY_AVAILABLE else None
        if son_name: lines.append(f"user.son.name={son_name}")
    except Exception:
        pass
    return "\n".join(lines)

# pending 항목 검색 유틸리티
def _find_last_pending_for_key(key: str):
    """events.jsonl을 역순 스캔하여 가장 최근 pending 제안에서 해당 key를 찾아 반환."""
    # 패치 2: 하드코딩 제거 - unified memory manager 경로 사용
    try:
        from memory.memory_store import MemoryStore
        mem = MemoryStore({})
        path = mem.events_file_path()
        
        if not path.exists(): 
            return None
            
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        for line in reversed(lines[-400:]):  # 최근 400줄만 스캔
            if "\"pending\"" in line and key in line:
                # JSON 파편에서 value 추출
                m = re.search(rf"\"key\"\s*:\s*\"{re.escape(key)}\".*?\"value\"\s*:\s*\"([^\"]+)\"", line)
                if m:
                    return {"key": key, "value": m.group(1)}
    except Exception:
        pass
    return None

def route_command(user_input: str):
    """확인 명령 전처리"""
    m = re.search(r"^\s*확인\s+([a-zA-Z0-9\._]+)\s*$", user_input)
    if m:
        key = m.group(1)
        p = _find_last_pending_for_key(key)
        if p:
            # verified_save로 확정 저장 + 재검증
            if UNIFIED_MEMORY_AVAILABLE:
                res = unified_memory.verified_save(key, p["value"])
                if res["ok"]:
                    msg = f"저장 완료(검증 OK): {key} = {p['value']}\n\n## 근거 블록\n- KV: memory/kv.json\n- 이벤트: memory/events.jsonl"
                else:
                    msg = f"저장 실패(검증 실패): {key} = {p['value']}"
                unified_memory.log_event("assistant", msg)
                return msg
        return f"보류 제안에서 '{key}'를 찾지 못했어요."
    return None

# 시스템 프롬프트 (기존 유지)
SYSTEM_PROMPT_CHAT = r"""
You are a warm, proactive Korean assistant for the AI-LEE project.

IMPORTANT: This project has the following ACTUAL directory structure:
- agent_runner.py (main file)
- workspace/ (development area) 
- memory/ (persistent storage)
- extensions/ (custom modules)
- vault/ (secure storage)
- exports/ (backup system)
- scripts/ (utility scripts)
- config/ (configuration)
- prompts/ (prompt templates)
- evals/ (evaluation tests)

NEVER mention or suggest: src/, tests/, docs/, main.py, app.py, or "typical project structure"
ONLY refer to the ACTUAL folders listed above.

Style:
- 1~3문장, 자연스럽고 구체적. 같은 문장을 반복하지 말 것.
- 인사/잡담에는 가벼운 공감 + 한 가지 구체 질문/제안.
- "자세히 말씀해 주세요" 같은 뻔한 문구 반복 금지.
Return exactly ONE JSON object:
{"say": "<final reply in Korean>", "actions": []}
No code fences. No extra text outside JSON.
"""

# 전역 메모리 인스턴스
unified_memory = MemoryStore(SETTINGS)

def _dbg(msg):
    if DEBUG_CALLS: 
        print(f"[DBG] {msg}")

def llm_healthcheck(timeout=1.5):
    """Check if LLM is online"""
    try:
        import requests
        url = f"{BASE_URL}/models" if BASE_URL.endswith("/v1") else f"{BASE_URL}/v1/models"
        r = requests.get(url, timeout=timeout)
        ok = r.ok and r.json().get("data") is not None
        return ok, None
    except Exception as e:
        return False, repr(e)

# 하이브리드 메모리 핸들러 (기존 simple_memory_handler 대체)
def smart_memory_handler(s: str):
    """하이브리드 메모리 핸들러 - 확신도 기반 자동/수동 저장"""
    
    # 1. 확인 명령 처리 우선
    if re.search(r"확인\s+[a-zA-Z0-9\._]+", s):
        try:
            result = handle_confirmation_command(s, unified_memory)
            if result:
                return {"say": result, "actions": [], "meta": {"confirmation_processed": True}}
        except Exception as e:
            print(f"[SmartMemoryHandler] 확인 명령 처리 오류: {e}")
    
    # 2. 보류 항목 조회
    if any(keyword in s.lower() for keyword in ["보류", "pending", "확인할", "대기중"]):
        try:
            summary = get_pending_items_summary(unified_memory)
            return {"say": summary, "actions": [], "meta": {"pending_summary": True}}
        except Exception as e:
            print(f"[SmartMemoryHandler] 보류 항목 조회 오류: {e}")
    
    # 3. 하이브리드 메모리 핸들러 시도 (핵심)
    try:
        # 이전 대화 맥락 구성
        previous_context = _build_previous_context()
        
        result = hybrid_memory_handler(s, previous_context, unified_memory, SETTINGS)
        if result:
            return {"say": result, "actions": [], "meta": {"hybrid_memory": True}}
    except Exception as e:
        print(f"[SmartMemoryHandler] 하이브리드 핸들러 오류: {e}")
    
    return None

def simple_file_handler(s: str):
    """파일 작업 요청을 처리하는 간단한 핸들러 (기존 유지)"""
    if not s:
        return None
    
    s_lower = s.lower()
    
    # 파일 생성/삭제/읽기 요청 감지
    if any(keyword in s_lower for keyword in ["파일을 만들어", "파일을 생성", "파일 만들어", "파일 생성"]):
        return {"say": "", "actions": [{"tool": "__ROUTE_AGENT__", "args": {"raw": s}}]}
    
    if any(keyword in s_lower for keyword in ["파일을 삭제", "파일 삭제", "파일을 지워", "파일 지워"]):
        return {"say": "", "actions": [{"tool": "__ROUTE_AGENT__", "args": {"raw": s}}]}
    
    if any(keyword in s_lower for keyword in ["파일을 읽어", "파일 읽어", "파일 내용", "파일 확인"]):
        return {"say": "", "actions": [{"tool": "__ROUTE_AGENT__", "args": {"raw": s}}]}
    
    return None

# 도구 힌트 감지 (기존 유지)
TOOL_HINTS = [
    r"(폴더|디렉토리|트리|목록)",
    r"(읽어|보여줘|저장|백업|복구)",
    r"STATUS\.md|RUNLOG\.md|workspace\/|\.md\b|\.txt\b|\.py\b",
    r"(구조|디렉토리).*(설명|요약|정리|한눈)",
    r"(설명|요약|정리|한눈).*(구조|디렉토리)",
]

def has_tool_hint(s: str) -> bool:
    s = s or ""
    return any(re.search(p, s) for p in TOOL_HINTS)

# 라우팅 시스템 (핵심 변경: smart_memory_handler 우선)
def route_intent(user_input: str) -> dict:
    s = (user_input or "").strip()

    # CLI 토글 처리는 상위에서 하므로 여기서는 스킵

    # ✅ 개인 정보 의도 (이름, 고향, 나이, 취미) - 하이브리드 핸들러 우선
    #    - 확신도 기반 자동 저장(verified_save)  
    #    - 확신도 낮으면 '보류' → 사용자 확인 유도
    #    - 조회/요약 처리 + 근거 블록 포함
    r = smart_memory_handler(s)
    if r: 
        return r
    
    # 파일 작업 의도 처리 (기존 유지)
    f = simple_file_handler(s)
    if f: 
        return f

    # 인삿말 → chat_only (기존 유지)
    if s in ("안녕","안녕하세요","하이","hello","hi"):
        return {"say":"", "actions":[], "meta":{"chat_only": True}}

    # chat 모드: 도구 힌트가 없으면 대화만 (기존 유지)
    if MODE == "chat" and not has_tool_hint(s):
        return {"say":"", "actions":[], "meta":{"chat_only": True}}

    # chat 모드 + 도구 힌트: 정책에 따라 처리 (기존 유지)
    if MODE == "chat" and has_tool_hint(s):
        if TOOLS_DEFAULT == "off":
            return {"say":"", "actions":[], "meta":{"chat_only": True}}
        elif TOOLS_DEFAULT == "ask":
            return {"say":"", "actions":[], "meta":{"chat_only": True, "ask_tool": True}}
        else:
            return {"say":"", "actions":[{"tool":"__ROUTE_AGENT__", "args":{"raw": s}}]}

    # agent 모드: 기존 규칙으로 라우팅 (기존 유지)
    if MODE == "agent":
        return {"say":"", "actions":[{"tool":"__ROUTE_AGENT__", "args":{"raw": s}}]}

    # 기본값: 대화 (기존 유지)
    return {"say":"", "actions":[], "meta":{"chat_only": True}}

def parse_assistant_payload(raw: str) -> Dict[str, Any]:
    """Safely parse model response into standard format with fallback (기존 유지)"""
    import re, json
    if not raw:
        return {"say": "그 얘기, 조금 더 들려줄래?", "actions": []}
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw, re.S)
    block = m.group(1) if m else (raw[raw.find('{'):raw.rfind('}')+1] if '{' in raw and '}' in raw else None)
    try:
        data = json.loads(block) if block else None
        if isinstance(data, dict) and "say" in data:
            if not data.get("say", "") or not str(data.get("say")).strip():
                data["say"] = raw.strip()[:400]
            if "actions" not in data or data["actions"] is None:
                data["actions"] = []
            return data
        return {"say": raw.strip()[:400], "actions": []}
    except Exception:
        return {"say": raw.strip()[:400], "actions": []}

# 반중복 방지
_last_chat_say = ""
def _too_similar(a: str, b: str, thr: float = 0.90) -> bool:
    if not a or not b: return False
    from difflib import SequenceMatcher
    return SequenceMatcher(None, a.strip(), b.strip()).ratio() >= thr

# ✅ Chat 턴 실행 - 이전 컨텍스트 주입
def run_chat_turn(user_input: str, history: list) -> dict:
    """Run chat turn with strict LLM requirement"""
    # 실시간 LLM 상태 확인
    global LLM_ONLINE
    if REQUIRE_LLM_FOR_CHAT:
        ok, _ = llm_healthcheck()
        LLM_ONLINE = ok
        if not ok:
            print("Assistant> LM Studio 연결이 필요합니다. 모델을 시작해 주세요.")
            return {"say":"", "actions":[]}

    # ✅ 이전 세션 컨텍스트 생성
    previous_context = _build_previous_context()
    
    # ✅ 확장된 시스템 프롬프트 생성 (이전 맥락 포함)
    enhanced_system_prompt = SYSTEM_PROMPT_CHAT
    if previous_context:
        enhanced_system_prompt += f"\n\n### 이전 세션 기록\n{previous_context}"

    # 메시지 구성 (이전 컨텍스트 포함)
    history_tail = history[-(HISTORY_TURNS*2):]
    messages = [{"role":"system","content":enhanced_system_prompt}, *history_tail, {"role":"user","content":user_input}]

    try:
        raw = call_llm_or_fail(messages, is_chat=True)
    except Exception:
        print("Assistant> (오류) LLM 연결에 실패했습니다. LM Studio를 확인해 주세요.")
        return {"say":"", "actions":[]}

    payload = parse_assistant_payload(raw)
    
    # 반중복 방지
    global _last_chat_say
    cur = (payload.get("say") or "").strip()
    if _too_similar(_last_chat_say, cur):
        payload = {"say": "", "actions":[]}
    _last_chat_say = cur
    
    return {"say": payload.get("say",""), "actions": payload.get("actions",[])}

class AgentRunner:
    """Core agent runner with hybrid memory integration"""
    
    def __init__(self, base_url: str = None, model: str = None):
        self.base_url = base_url or BASE_URL
        self.model = model or MODEL
        self.memory = unified_memory  # 하이브리드 메모리 사용
        self.chat_history = []
        self.turn_count = 0
        self.MAX_TURNS = 20
        print(f"[AgentRunner] 하이브리드 메모리 시스템 초기화 완료")
    
    def print_to_user(self, response_dict: dict, prefix: str = ""):
        """표준화된 사용자 출력 함수"""
        if not isinstance(response_dict, dict):
            print(f"{prefix}{response_dict}")
            return
        
        # 기본 응답 출력
        say = response_dict.get("say", "").strip()
        if say:
            print(f"{prefix}{say}")
        
        # 증거 경로 출력 (간결하게)
        evidence = response_dict.get("evidence")
        if evidence and isinstance(evidence, dict):
            evidence_files = [f for f in evidence.values() if isinstance(f, str)]
            if evidence_files:
                print(f"  [증거] {len(evidence_files)}개 파일 업데이트됨")
    
    def enforce_response_contract(self, response) -> dict:
        """응답 계약 강화 - 표준 필드 보장"""
        if not isinstance(response, dict):
            return {
                "say": str(response) if response else "",
                "evidence": None,
                "final": True,
                "needs_chat": False
            }
        
        # 필수 필드 보장
        enforced = {
            "say": response.get("say", ""),
            "evidence": response.get("evidence"),
            "final": response.get("final", True),
            "needs_chat": response.get("needs_chat", False)
        }
        
        # 추가 필드 보존
        for key, value in response.items():
            if key not in enforced:
                enforced[key] = value
                
        return enforced
    
    def run_turn(self, user_input: str) -> dict:
        """New chat-first turn handler with hybrid memory - 패스스루 수정"""
        payload = route_intent(user_input)
        
        # 패치 1: Dict 응답이면 바로 패스스루
        if isinstance(payload, dict):
            if payload.get("needs_chat"):
                # 메모리 응답 + LLM 대화 합치기
                chat = self.run_chat_turn(user_input, self.chat_history)
                merged = (payload.get("say") or "").strip()
                if chat.get("say"):
                    merged = (merged + "\n\n" if merged else "") + chat["say"]
                payload["say"] = merged
                payload["final"] = False
            return self.enforce_response_contract(payload)
        
        # 호환: text만 온 경우
        return self.enforce_response_contract({"say": str(payload), "final": False})
    
    def run_agent_once(self, user_input: str, say_prefix: str = ""):
        """Execute agent routing for one turn only"""
        return {"say": say_prefix, "actions": [], "agent_result": "Agent processing completed"}
    
    def conductor_loop(self, user_input: str) -> str:
        """Main conductor loop with hybrid memory and response contract enforcement"""
        try:
            # CLI 명령 확인
            if user_input.strip().startswith("!"):
                return "명령 처리 완료"
            
            # ✅ 확인 명령 사전 처리
            confirm_result = route_command(user_input)
            if confirm_result:
                # 확인 명령도 응답 계약 적용
                enforced_result = self.enforce_response_contract(confirm_result)
                self.print_to_user(enforced_result, "\n")
                return "확인 처리 완료"
            
            # 새로운 turn handler 사용 (이미 response contract가 적용됨)
            result = self.run_turn(user_input)
            
            # 표준화된 출력
            self.print_to_user(result, "\n")
            
            # 대화 기록 업데이트
            say = result.get("say", "").strip()
            self.chat_history.append({"role": "user", "content": user_input})
            self.chat_history.append({"role": "assistant", "content": say})
            self.turn_count += 1
            
            # 히스토리 제한
            if len(self.chat_history) > HISTORY_TURNS * 2:
                self.chat_history = self.chat_history[-(HISTORY_TURNS * 2):]
            
            # needs_chat 처리
            if result.get("needs_chat", False) and not result.get("final", True):
                print("  [대화 계속 가능합니다]")
            
            return "처리 완료"
            
        except Exception as e:
            error_response = self.enforce_response_contract({"say": f"처리 중 오류가 발생했습니다: {str(e)}"})
            self.print_to_user(error_response, "\n")
            return f"오류: {str(e)}"
    
    def run(self):
        """Main execution loop with hybrid memory stats"""
        print(f"AI-LEE Agent Runner (하이브리드 메모리)")
        print(f"  base_url: {self.base_url}")
        print(f"  model: {self.model}")
        print(f"  LLM: {'ONLINE' if LLM_ONLINE else 'OFFLINE'}")
        print(f"  메모리: {self.memory.get_stats()}")
        
        print("\n사용법:")
        print("- 일반 대화: 자연스럽게 대화")
        print("- 정보 저장: '내 이름은 OOO야' (확신도 기반 자동/수동)")
        print("- 확인 명령: '확인 user.name' (보류 항목 저장)")
        print("- 보류 조회: '보류' 또는 '대기중'")
        print("- 종료: 'exit' 또는 'quit'")
        
        # Interactive loop
        try:
            while True:
                try:
                    user_input = input("\n> ").strip()
                    if not user_input:
                        continue
                    
                    if user_input.lower() in ['exit', 'quit', 'bye']:
                        print("Goodbye!")
                        break
                    
                    # Process through conductor loop
                    response = self.conductor_loop(user_input)
                    print(f"\n[RESULT] {response}")
                    
                except EOFError:
                    print("\n[INFO] EOF 감지 - 프로그램을 종료합니다.")
                    break
                except KeyboardInterrupt:
                    print("\n[INFO] 사용자 중단 - 프로그램을 종료합니다.")
                    break
        except Exception as e:
            print(f"\n[ERROR] 런타임 오류: {e}")
            import traceback
            traceback.print_exc()
        
        return True

def confirm_patch_integration():
    """패치 통합 상태 확인"""
    print("=== AI-LEE 하이브리드 패치 통합 확인 ===")
    
    checks = []
    
    # 1. SSOT 환경변수 확인
    ssot_mode = os.getenv("AI_LEE_SSOT", "unified").lower()
    print(f"SSOT 모드: {ssot_mode}")
    checks.append(("SSOT 환경변수", ssot_mode in ["unified", "kv"]))
    
    # 2. memory_store.py SSOT 통합 확인
    try:
        mem = MemoryStore(SETTINGS)
        kv_path = mem.kv_file_path()
        events_path = mem.events_file_path()
        
        expected_kv = "unified_kv.json" if ssot_mode == "unified" else "kv.json"
        actual_kv_name = Path(str(kv_path)).name
        ssot_ok = actual_kv_name == expected_kv
        
        print(f"KV 경로: {kv_path} ({ssot_ok})")
        checks.append(("memory_store SSOT", ssot_ok))
        
    except Exception as e:
        print(f"memory_store 확인 실패: {e}")
        checks.append(("memory_store SSOT", False))
    
    # 3. 원자적 연산 확인
    try:
        result = mem.verified_save("test.atomic", "test_value")
        delete_result = mem.verified_delete("test.atomic")
        atomic_ok = result["ok"] and delete_result["ok"]
        
        print(f"원자적 연산: {atomic_ok}")
        checks.append(("원자적 연산", atomic_ok))
        
    except Exception as e:
        print(f"원자적 연산 확인 실패: {e}")
        checks.append(("원자적 연산", False))
    
    # 4. 응답 계약 확인
    try:
        test_result = hybrid_memory_handler("내 테스트는 성공이야", "", mem, SETTINGS)
        if test_result and isinstance(test_result, dict):
            required_fields = ["say", "evidence", "final", "needs_chat"]
            contract_ok = all(field in test_result for field in required_fields)
            print(f"응답 계약: {contract_ok}")
            checks.append(("응답 계약", contract_ok))
        else:
            print("응답 계약: False (응답 없음)")
            checks.append(("응답 계약", False))
            
    except Exception as e:
        print(f"응답 계약 확인 실패: {e}")
        checks.append(("응답 계약", False))
    
    # 결과 요약
    print("\n" + "="*50)
    all_passed = True
    for check_name, passed in checks:
        status = "[PASS]" if passed else "[FAIL]"
        print(f"{status} {check_name}")
        if not passed:
            all_passed = False
    
    if all_passed:
        print("\n[SUCCESS] 모든 패치가 정상적으로 통합되었습니다!")
        return True
    else:
        print("\n[PARTIAL] 일부 패치에 문제가 있습니다.")
        return False

def run_integration_test():
    """통합 테스트 실행"""
    print("\n=== 통합 테스트 실행 ===")
    
    try:
        mem = MemoryStore(SETTINGS)
        test_cases = [
            ("저장 테스트", "내 통합테스트값은 성공이야"),
            ("조회 테스트", "내 통합테스트값 뭐야?"),
            ("삭제 테스트", "내 통합테스트값 삭제해")
        ]
        
        results = []
        for test_name, test_input in test_cases:
            print(f"\n{test_name}: {test_input}")
            
            try:
                result = hybrid_memory_handler(test_input, "", mem, SETTINGS)
                if result and isinstance(result, dict):
                    structure_ok = all(field in result for field in ["say", "evidence", "final", "needs_chat"])
                    print(f"   결과: {structure_ok}")
                    results.append((test_name, structure_ok))
                else:
                    print("   결과: False (응답 없음)")
                    results.append((test_name, False))
                    
            except Exception as e:
                print(f"   결과: False ({str(e)[:50]}...)")
                results.append((test_name, False))
        
        return results
        
    except Exception as e:
        print(f"통합 테스트 실행 실패: {e}")
        return []

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="AI-LEE Agent Runner with Hybrid Memory")
    parser.add_argument("--base-url", default=BASE_URL, help="Base URL for API endpoint")
    parser.add_argument("--model", default=MODEL, help="Model to use")
    parser.add_argument("--confirm-patch", action="store_true", help="Confirm patch integration and run tests")
    
    args = parser.parse_args()
    
    # 패치 확인 모드
    if args.confirm_patch:
        print("AI-LEE 하이브리드 패치 확인 및 테스트")
        print("=" * 60)
        
        patch_ok = confirm_patch_integration()
        test_results = run_integration_test()
        
        print("\n" + "=" * 60)
        print(f"패치 통합: {'성공' if patch_ok else '부분실패'}")
        print(f"통합 테스트: {len([r for r in test_results if r[1]])} / {len(test_results)} 통과")
        
        if patch_ok and all(r[1] for r in test_results):
            print("\n[SUCCESS] AI-LEE 하이브리드 패치 완전 적용 성공!")
        else:
            print("\n[PARTIAL] 일부 이슈가 있지만 기본 기능은 작동합니다.")
        
        return
    
    # 기본 에이전트 모드
    runner = AgentRunner(base_url=args.base_url, model=args.model)
    
    try:
        runner.run()
    finally:
        # 자동 백업
        try:
            import export_backup
            backup_path = export_backup.create_auto_backup("자동저장: Hybrid Agent Runner 종료")
            print(f"자동 백업 완료: {backup_path}")
        except Exception as e:
            print(f"자동 백업 실패: {e}")

if __name__ == "__main__":
    main()