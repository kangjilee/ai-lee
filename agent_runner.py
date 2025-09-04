#!/usr/bin/env python3
"""
AI-LEE Agent Runner - Core execution engine
DO NOT MODIFY - Core file protected by patch guards
"""

import argparse
import sys
import os
import json

# Memory isolation and response guard patch
import os

def ensure_response_quality(response: str, user_input: str) -> str:
    """응답 품질 보장 (빈 응답 방지)"""
    if not response or len(response.strip()) < 3:
        return f"[ERROR: Empty response generated for input: {user_input[:50]}...]"
    return response

def _normalize_result(res, default_say=""):
    """핸들러 결과 정규화 함수 (표준화된 딕트 형식 강제)"""
    say = (res or {}).get("say") or default_say
    evidence = (res or {}).get("evidence") or ""
    final = bool((res or {}).get("final"))
    needs_chat = bool((res or {}).get("needs_chat"))
    return {"say": say, "evidence": evidence, "final": final, "needs_chat": needs_chat}

def _get_default_say(intent_type: str) -> str:
    """인텐트 타입별 기본 응답"""
    defaults = {
        "save": "저장 완료했어요.",
        "delete": "삭제 완료했어요.",
        "recall": "기억을 불러왔어요.",
        "summary": "요약을 생성했어요.",
        "confirm": "확인 처리했어요."
    }
    return defaults.get(intent_type, "처리 완료했어요.")

def _merge_evidence(result: dict) -> dict:
    """Evidence 중복 제거 및 병합"""
    parts = []
    if result.get("evidence"):
        parts.append(result["evidence"])
    if result.get("delete_evidence"):
        if isinstance(result["delete_evidence"], list):
            parts.extend(result["delete_evidence"])
        else:
            parts.append(result["delete_evidence"])
    
    # 경로 표준화 (백슬래시 → 슬래시)
    merged = "\n".join(str(p) for p in parts if p).strip()
    if merged:
        result["evidence"] = merged.replace("\\", "/")
    
    # 중복 키 제거
    result.pop("delete_evidence", None)
    return result

def _ensure_say(result: dict) -> dict:
    """빈 응답 방지 가드"""
    if not result.get("say"):
        intent = (result.get("intent", "") or "").lower()
        defaults = {
            "save": "저장 완료했어요. (근거: memory/kv.json)",
            "delete": "삭제 완료했어요. (근거: memory/kv.json)",
            "summarize": "요약을 갱신했어요.",
            "note": "메모를 남겼어요."
        }
        result["say"] = defaults.get(intent, "요청을 처리했어요.")
    return result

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

def safe_print(text):
    """cp949 인코딩 안전 출력 함수"""
    try:
        # Unicode 문자 필터링
        safe_text = re.sub(r'[^\u0000-\u007F\u3131-\u3163\uAC00-\uD7A3\s]', '', str(text))
        print(safe_text)
    except UnicodeError:
        # 최후의 수단: ASCII만 출력
        ascii_text = re.sub(r'[^\u0000-\u007F\s]', '?', str(text))
        print(ascii_text)

def print_to_user(say, evidence=None):
    """사용자 출력 표준 함수 - 메모리만 하고 조용히 끝나는 현상 봉쇄"""
    safe_print(f"\n[BRAIN] {say}")
    
    if evidence:
        safe_print("\n[EVIDENCE]")
        # dict 타입(evidence 경로)과 str 타입(로그 텍스트) 모두 지원
        if isinstance(evidence, dict):
            for key, path in evidence.items():
                if os.path.exists(path):
                    safe_print(f"- {key}: {path} [OK]")
                else:
                    safe_print(f"- {key}: {path} [MISSING]")
        else:
            safe_print(str(evidence).strip())
    
    safe_print("")  # 빈 줄 추가
import random
from difflib import SequenceMatcher
import itertools
import requests

# 패치 1: RECALL 주입을 위한 상수 정의
ALLOWED_KEYS = {
    "user.name", "user.hometown", "user.age", "user.hobby", 
    "user.son.name", "user.son.hobby", "user.son.age",
    "project.name", "project.status", "environment.type"
}

# RECALL 주입 상태 관리 (한 턴 한정)
_recall_injection_pending = False
_recalled_facts = {}

def prepare_recall_injection(recalled_list):
    """RECALL 주입 준비 - recalled 리스트를 받아서 전역 상태 설정"""
    global _recall_injection_pending, _recalled_facts
    
    if recalled_list:
        _recall_injection_pending = True
        _recalled_facts = {key: value for key, value in recalled_list}
        print(f"[DEBUG] RECALL 주입 준비됨: {len(_recalled_facts)}개 사실")
    else:
        _recall_injection_pending = False
        _recalled_facts = {}

def inject_recalled_facts(messages):
    """메시지 리스트에 RECALL 사실 주입 (한 턴 한정)"""
    global _recall_injection_pending, _recalled_facts
    
    if not _recall_injection_pending or not _recalled_facts:
        return messages
    
    # 메모리 사실 문자열 구성
    fact_parts = []
    for key, value in _recalled_facts.items():
        fact_parts.append(f"{key}={value}")
    
    fact_string = f"[메모리-사실] {', '.join(fact_parts)}"
    
    # system 프롬프트에 주입
    enhanced_messages = []
    for msg in messages:
        if msg["role"] == "system":
            original_content = msg["content"]
            enhanced_content = f"{original_content}\n\n{fact_string}\n아래 사실과 모순되는 답변 금지."
            enhanced_messages.append({"role": "system", "content": enhanced_content})
        else:
            enhanced_messages.append(msg)
    
    # 주입 완료 후 상태 초기화 (한 턴 한정)
    _recall_injection_pending = False
    _recalled_facts = {}
    
    print(f"[DEBUG] RECALL 주입 완료: {fact_string}")
    return enhanced_messages

def create_session_prewarming():
    """패치 3: 세션 시작 시 핵심 키 프리워밍"""
    if not (HYBRID_MEMORY_AVAILABLE and global_memory):
        return ""
    
    # SSOT 강제 적용
    os.environ["AI_LEE_SSOT"] = "unified"
    
    try:
        prewarming_facts = []
        for key in ALLOWED_KEYS:
            if key.startswith("user."):  # 핵심 사용자 정보만
                value = global_memory.recall(key)
                if value:
                    prewarming_facts.append(f"{key}={value}")
        
        if prewarming_facts:
            prewarming_string = f"[세션 프리워밍] {', '.join(prewarming_facts)}"
            print(f"[DEBUG] {prewarming_string}")
            return f"\n\n{prewarming_string}\n"
        
    except Exception as e:
        print(f"[WARNING] 세션 프리워밍 실패: {e}")
    
    return ""

# 하이브리드 메모리 시스템 임포트 (과거 잔재 제거)
try:
    with open("config/settings.local.json", "r", encoding="utf-8") as _f:
        SETTINGS = json.load(_f)
except Exception:
    SETTINGS = {
        "memory": {
            "personal_enabled": True,
            "allowed_keys": ["user.name", "user.hometown", "user.age", "user.hobby", 
                           "user.son.name", "user.son.hobby", "user.son.age",
                           "project.name", "project.status", "environment.type"],
            "scope": "local-only"
        }
    }

# 하이브리드 메모리 플래그 (UNIFIED_MEMORY 잔재 제거)
HYBRID_MEMORY_AVAILABLE = bool(SETTINGS.get("memory", {}).get("hybrid_enabled", True))

# 메모리 시스템 초기화 (Enhanced → Hybrid fallback)
print("[AgentRunner] 메모리 시스템 초기화 중...")
global_memory = None
try:
    from enhanced_memory_system import create_enhanced_memory
    global_memory = create_enhanced_memory(SETTINGS)
    print("[AgentRunner] Enhanced 3-Layer 메모리 시스템 연결됨")
    print("ENTER_HYBRID_ENHANCED")
except ImportError as e1:
    try:
        from hybrid_memory_handler import hybrid_memory_handler, handle_confirmation_command, get_pending_items_summary
        from llm_analysis_bridge import analyze_conversation_llm, summarize_transcript
        from memory.memory_store import MemoryStore
        global_memory = MemoryStore(SETTINGS)
        print("[AgentRunner] 기존 하이브리드 메모리 시스템 연결됨")
        print("ENTER_HYBRID")
    except ImportError as e2:
        HYBRID_MEMORY_AVAILABLE = False
        print(f"[AgentRunner] 모든 메모리 시스템 실패: Enhanced={str(e1)[:50]}..., Hybrid={str(e2)[:50]}...")

# 메모리 시스템 상태 확인
if global_memory:
    print(f"[AgentRunner] 글로벌 메모리 초기화 완료: {type(global_memory).__name__}")
else:
    print("[AgentRunner] 메모리 시스템 비활성화 - 기본 모드로 실행")

# 컨텍스트 캐싱 (성능 최적화)
_context_cache = {}
_context_cache_time = 0

# 폴백용 단순 시스템
try:
    from simple_ai_memory import simple_memory, analyze_conversation, get_memory_info
    SIMPLE_MEMORY_AVAILABLE = True
    print("[AgentRunner] 단순 AI 메모리 시스템 연결됨 (폴백)")
except ImportError:
    SIMPLE_MEMORY_AVAILABLE = False
    print("[AgentRunner] 단순 AI 메모리 시스템 없음")

# System prompt for enforcing JSON-only responses  
SYSTEM_PROMPT_JSON = r"""
You are an agent that MUST respond with ONE JSON object only. No code fences, no extra text.

Schema example:
{
  "say": "<short reply for the user in Korean if the user speaks Korean>",
  "actions": [
    {"tool": "filesystem.list_dir", "args": {"path": "."}}
  ]
}

Rules:
- If no tool is needed, set "actions": [].
- Keep "say" concise (1–3 short sentences). No fences, no extra prose.
- NEVER output anything outside the single JSON object.
"""

RUNLOG_PATH = Path("RUNLOG.md")

# --- Environment Variables ---
MODE = os.getenv("MODE", "chat").lower()            # chat | agent
TOOLS_DEFAULT = os.getenv("TOOLS_DEFAULT", "ask").lower()  # ask | on | off
REQUIRE_LLM_FOR_CHAT = os.getenv("REQUIRE_LLM_FOR_CHAT", "true").lower() == "true"
DEBUG_CALLS = os.getenv("DEBUG_CALLS", "false").lower() == "true"

# LLM Health Check Integration
from tools.llm_health import pick_healthy_endpoint
ep = pick_healthy_endpoint()
BASE_URL = ep["base_url"] 
MODEL = ep["model"]
LLM_API_KEY = ep["api_key"]
if ep.get("source") == "unhealthy":
    print("[LLM] HEALTHCHECK FAIL → local endpoint unreachable. Check LM Studio or set AI_FALLBACK_BASE_URL.", flush=True)
elif ep.get("source") == "fallback":
    print(f"[LLM] Primary unhealthy → FALLBACK in use: {ep['base_url']}", flush=True)
else:
    print(f"[LLM] PRIMARY healthy → using: {ep['base_url']}", flush=True)

AI_TEMPERATURE = float(os.getenv("AI_TEMPERATURE", "0.3"))
AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "1024"))

HISTORY_TURNS = int(os.getenv("HISTORY_TURNS", "6"))

AI_CHAT_TEMPERATURE = float(os.getenv("AI_CHAT_TEMPERATURE", "0.7"))
AI_CHAT_TOP_P = float(os.getenv("AI_CHAT_TOP_P", "0.9"))
AI_CHAT_FREQ_PENALTY = float(os.getenv("AI_CHAT_FREQ_PENALTY", "0.4"))
AI_CHAT_PRES_PENALTY = float(os.getenv("AI_CHAT_PRES_PENALTY", "0.6"))
AI_CHAT_MAX_TOKENS = int(os.getenv("AI_CHAT_MAX_TOKENS", "160"))

# LLM Health Status
LLM_ONLINE = True  # 기본값을 True로 변경 - healthcheck에서 실제 상태 확인

def _dbg(msg): 
    if DEBUG_CALLS: print(f"[DBG] {msg}")

def llm_healthcheck(timeout=1.5):
    """Check if LLM is online"""
    url = f"{BASE_URL}/models" if BASE_URL.endswith("/v1") else f"{BASE_URL}/v1/models"
    try:
        r = requests.get(url, timeout=timeout)
        ok = r.ok and r.json().get("data") is not None
        return ok, None
    except Exception as e:
        return False, repr(e)

def call_llm_or_fail(messages, *, is_chat: bool):
    """Call LLM with proper error handling and truthful logging"""
    global LLM_ONLINE
    if is_chat and not LLM_ONLINE:
        raise RuntimeError("LLM_OFFLINE")

    _dbg(f"CALL LLM → {BASE_URL}  messages={len(messages)} is_chat={is_chat}")
    t0 = time.time()
    try:
        import openai
        client = openai.OpenAI(
            base_url=BASE_URL,
            api_key=LLM_API_KEY,
            timeout=120.0,   # 읽기 대기 충분히
            max_retries=2    # 일시 끊김 자동 재시도
        )
        
        # Use continuation system for robust generation
        from tools.continuation import generate_until_done
        
        request_kwargs = {
            "temperature": AI_CHAT_TEMPERATURE if is_chat else AI_TEMPERATURE,
            "top_p": AI_CHAT_TOP_P if is_chat else 1.0,
            "frequency_penalty": AI_CHAT_FREQ_PENALTY if is_chat else 0.0,
            "presence_penalty": AI_CHAT_PRES_PENALTY if is_chat else 0.0,
        }
        
        chunk_tokens = AI_CHAT_MAX_TOKENS if is_chat else AI_MAX_TOKENS
        raw = generate_until_done(
            client, MODEL, messages,
            chunk_tokens=chunk_tokens,
            max_continuations=6,
            request_kwargs=request_kwargs
        )
        
        # cp949 인코딩 호환성을 위한 강력한 문자 정화
        import re
        try:
            # 1단계: 이모지 및 특수 Unicode 제거
            raw = re.sub(r'[^\u0000-\u007F\u3131-\u3163\uAC00-\uD7A3\s]', '', raw)
            # 2단계: cp949로 인코딩 테스트하여 안전한 문자만 유지
            test_encode = raw.encode('cp949', errors='ignore').decode('cp949')
            raw = test_encode
        except UnicodeError:
            # 최후의 수단: ASCII와 기본 한글만 유지
            raw = re.sub(r'[^\u0000-\u007F\uAC00-\uD7A3\s]', '', raw)
        
        dur = (time.time() - t0) * 1000
        _dbg(f"LLM OK  {int(dur)}ms  continuation_len={len(raw)}")
        return raw
    except Exception as e:
        # 실패 → 상태 갱신 + 진실한 에러 로그
        LLM_ONLINE = False
        _dbg(f"[ERR] LLM call failed: {repr(e)}")
        raise

# 프로그램 시작 시 1회 핑
LLM_ONLINE, err = llm_healthcheck()
if LLM_ONLINE:
    print(f"[LLM] ONLINE at {BASE_URL}")
else:
    print(f"[LLM] OFFLINE ({err}) — chat 모드는 비활성화됩니다.")

# ──────────────────────────────────────────────────────────────
# 이전 컨텍스트 구성: KV의 핵심 몇 개만 짧게
def _build_previous_context() -> str:
    """이전 세션들의 컨텍스트 구성 - KV의 핵심 몇 개만 짧게 (캐싱 최적화)"""
    global _context_cache, _context_cache_time
    import time
    
    current_time = time.time()
    # 30초 캐시
    if current_time - _context_cache_time < 30 and _context_cache:
        if DEBUG_CALLS:
            print(f"[DEBUG] 컨텍스트 캐시 사용")
        return _context_cache.get("context", "")
    
    lines = []
    try:
        if global_memory:
            # 핵심 정보만 조회 (줄여서)
            name = global_memory.recall("user.name")
            if name: lines.append(f"user.name={name}")
            hometown = global_memory.recall("user.hometown")
            if hometown: lines.append(f"user.hometown={hometown}")
            son_name = global_memory.recall("user.son.name")
            if son_name: lines.append(f"user.son.name={son_name}")
    except Exception:
        pass
    
    context = "\n".join(lines)
    
    # 캐시 갱신
    _context_cache = {"context": context}
    _context_cache_time = current_time
    
    if context and DEBUG_CALLS:
        print(f"PREV_CTX_LEN={len(context)} PREV_CTX_KEYS={lines} (새로 빌드)")
    return context

# --- 반중복 방지(대화 응답) ---
_last_chat_say = ""
def _too_similar(a: str, b: str, thr: float = 0.90) -> bool:
    if not a or not b: return False
    return SequenceMatcher(None, a.strip(), b.strip()).ratio() >= thr

# VARIETY_FALLBACKS 제거 - 가짜 응답 생성 방지
# _VAR_IT = itertools.cycle(VARIETY_FALLBACKS) - 제거됨

# Legacy compatibility
CHATTY_MODE = MODE == "chat"
MEMORY_SUMMARY_ON = True
REMEMBER_KV_ON = True
JARVIS_MODE = True

# Intent router configuration
ROUTER_ENABLED = True
ROUTER_TARGETS = [".", "workspace", "exports"]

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

def _jarvis(text: str) -> str:
    """Apply JARVIS-style formatting to text"""
    if not text: return ""
    t = text.strip()
    return "[JARVIS] " + t if JARVIS_MODE else t

# 말풍선 다양화(반복 방지)
# SAY_IDLE, SAY_GREET 제거 - 하드코딩된 응답 방지
# _IDLE = cycle(SAY_IDLE) - 제거됨
# _GREET = cycle(SAY_GREET) - 제거됨

# _var 함수 제거 - 가짜 응답 생성 방지
# CASUAL_RESPONSES = SAY_IDLE - 제거됨

def _extract_filepath(s: str) -> Optional[str]:
    """Extract file path from user input"""
    import re
    # Look for path-like patterns
    patterns = [
        r"[\w/\\]+\.\w+",  # file.ext
        r"workspace/[\w.]+",  # workspace/file
        r"STATUS\.md",  # STATUS.md
    ]
    for pattern in patterns:
        match = re.search(pattern, s)
        if match:
            return match.group(0)
    return None

# 도구 힌트(명령 의도) 감지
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

# 하이브리드 메모리 시스템
try:
    from hybrid_memory_handler import hybrid_memory_handler, handle_confirmation_command, get_pending_items_summary
    HYBRID_MEMORY_AVAILABLE = True
    print("[AgentRunner] 하이브리드 메모리 시스템 연결됨")
except ImportError:
    HYBRID_MEMORY_AVAILABLE = False
    print("[AgentRunner] 하이브리드 메모리 시스템 없음")

# 지능형 개인 정보 기억 시스템 (하이브리드 우선)
def smart_memory_handler(s: str):
    """하이브리드 메모리 핸들러 우선, 폴백으로 단순 핸들러 사용"""
    
    # 1. 확인 명령 처리 우선
    if re.search(r"확인\s+[a-zA-Z0-9\._]+", s):
        if HYBRID_MEMORY_AVAILABLE and global_memory:
            try:
                result = handle_confirmation_command(s, global_memory)
                if result:
                    # 구조화된 응답 처리
                    if isinstance(result, dict):
                        print_to_user(result.get("say", ""), result.get("evidence"))
                        return {"say": "", "actions": [], "meta": {"confirmation_processed": True, "final": result.get("final", True)}}
                    else:
                        # 레거시 문자열 응답
                        return {"say": result, "actions": [], "meta": {"confirmation_processed": True}}
            except Exception as e:
                print(f"[SmartMemoryHandler] 확인 명령 처리 오류: {e}")
    
    # 2. 보류 항목 조회
    if any(keyword in s.lower() for keyword in ["보류", "pending", "확인할", "대기중"]):
        if HYBRID_MEMORY_AVAILABLE and global_memory:
            try:
                summary = get_pending_items_summary(global_memory)
                return {"say": summary, "actions": [], "meta": {"pending_summary": True}}
            except Exception as e:
                print(f"[SmartMemoryHandler] 보류 항목 조회 오류: {e}")
    
    # 3. 하이브리드 메모리 핸들러 시도 (핵심)
    if HYBRID_MEMORY_AVAILABLE and global_memory:
        try:
            # 이전 대화 맥락 구성
            previous_context = _build_previous_context()
            
            # 컨텍스트 주입 및 자동 유지
            from context_builder import build_previous_context, auto_maintain_context
            prev_ctx = build_previous_context(global_memory, token_limit=600)
            result = hybrid_memory_handler(s, prev_ctx, global_memory, SETTINGS)
            auto_maintain_context(global_memory, getattr(SETTINGS, 'session_turn_count', 0))
            
            if result:
                # 구조화된 응답 처리 및 정규화
                if isinstance(result, dict):
                    # Evidence 병합 및 경로 표준화
                    result = _merge_evidence(result)
                    
                    # 빈 응답 가드 (출력 전에 적용)
                    result = _ensure_say(result)
                    
                    # 정규화된 결과 추출
                    say = result.get("say", "")
                    evidence = result.get("evidence")
                    needs_chat = result.get("needs_chat", False)
                    final = result.get("final", True)
                    chat_hint = result.get("chat_sys_hint")
                    
                    # 사용자에게 응답 출력
                    if say:
                        print_to_user(say, evidence)
                    
                    # needs_chat 가드 (대화 이어짐 보장) 
                    if needs_chat:
                        followup = result.get("followup") or "다음에 무엇을 할까요? (예: 저장/삭제/요약)"
                        # say에 followup 추가 (출력 전에)
                        enhanced_say = f"{say} {followup}".strip()
                        result["say"] = enhanced_say
                        
                        # RECALL 결과가 있으면 주입 준비
                        recalled = result.get("recalled", [])
                        if recalled:
                            prepare_recall_injection(recalled)
                        
                        return {"say": "", "actions": [], "meta": {
                            "hybrid_memory": True, 
                            "needs_chat": True,
                            "chat_sys_hint": chat_hint,
                            "final": False
                        }}
                    else:
                        return {"say": "", "actions": [], "meta": {
                            "hybrid_memory": True,
                            "final": final
                        }}
                else:
                    # 레거시 문자열 응답 (잔재 처리)
                    print(f"[WARNING] 레거시 문자열 응답 감지: {type(result)}")
                    return {"say": result, "actions": [], "meta": {"hybrid_memory": True}}
        except Exception as e:
            print(f"[SmartMemoryHandler] 하이브리드 핸들러 오류: {e}")
    
    # 패치 2: ENTER_SIMPLE 방지 - needs_chat로 강제 전환
    print("FORCE_CHAT_MODE")  # 대화 모드로 전환
    return {"say": "", "actions": [], "meta": {
        "needs_chat": True,
        "chat_only": True,
        "forced_chat": True
    }}
    
    # 4. 폴백: 기존 단순 핸들러 (더 이상 사용되지 않음)
    if SIMPLE_MEMORY_AVAILABLE:
        try:
            # AI가 대화를 분석하여 자동으로 저장 처리
            analysis_result = analyze_conversation(s)
            
            # 저장된 정보가 있으면 저장 응답 생성
            if analysis_result["stored_info"]:
                stored_items = ", ".join(analysis_result["stored_info"])
                return {"say": f"네, {stored_items}를 기억해둘게요!",
                        "actions": [],
                        "meta": {"memory_stored": True}}
            
            # 조회 질문인지 확인
            query_result = get_memory_info(s)
            if query_result["found"]:
                return {"say": query_result["response"],
                        "actions": [],
                        "meta": {"memory_retrieved": True}}
            elif any(keyword in s.lower() for keyword in ["내 이름", "내이름", "우리 아들", "아들 이름", "내 나이", "내 취미"]):
                # 질문이지만 답을 모르는 경우
                return {"say": query_result["response"],
                        "actions": [],
                        "meta": {"memory_not_found": True}}
            
        except Exception as e:
            print(f"[SmartMemoryHandler] 단순 핸들러 오류: {e}")
    
    return None

def simple_file_handler(s: str):
    """파일 작업 요청을 처리하는 간단한 핸들러"""
    if not s:
        return None
    
    s_lower = s.lower()
    
    # 파일 생성 요청 감지
    if any(keyword in s_lower for keyword in ["파일을 만들어", "파일을 생성", "파일 만들어", "파일 생성"]):
        # LLM으로 라우팅 (파일 작업이므로 AI가 처리)
        return {"say": "", "actions": [{"tool": "__ROUTE_AGENT__", "args": {"raw": s}}]}
    
    # 파일 삭제 요청 감지
    if any(keyword in s_lower for keyword in ["파일을 삭제", "파일 삭제", "파일을 지워", "파일 지워"]):
        # LLM으로 라우팅
        return {"say": "", "actions": [{"tool": "__ROUTE_AGENT__", "args": {"raw": s}}]}
    
    # 파일 읽기 요청 감지
    if any(keyword in s_lower for keyword in ["파일을 읽어", "파일 읽어", "파일 내용", "파일 확인"]):
        # LLM으로 라우팅
        return {"say": "", "actions": [{"tool": "__ROUTE_AGENT__", "args": {"raw": s}}]}
    
    # 파일 존재 확인 요청
    if any(keyword in s_lower for keyword in ["파일이 있어", "파일 있어", "파일이 존재", "파일 존재"]):
        # LLM으로 라우팅
        return {"say": "", "actions": [{"tool": "__ROUTE_AGENT__", "args": {"raw": s}}]}
    
    return None

def _has_tool_hint(s: str) -> bool:
    """Legacy compatibility"""
    return has_tool_hint(s)

def summarize_project_structure():
    """간단한 프로젝트 구조 요약"""
    try:
        key_files = ["STATUS.md", "RUNLOG.md", "agent_runner.py", "workspace"]
        existing = [f for f in key_files if Path(f).exists()]
        return {"key_files": existing, "structure": "AI-LEE 프로젝트 구조"}
    except:
        return {"key_files": [], "structure": "구조 분석 실패"}

def render_structure_brief(info):
    """구조 정보를 간단히 렌더링"""
    files = info.get("key_files", [])
    return f"프로젝트 주요 파일: {', '.join(files[:5])}" if files else "프로젝트 구조를 분석중입니다."

# 사용자가 입력할 때마다 라우팅
def route_intent(user_input: str) -> dict:
    s = (user_input or "").strip()

    # CLI 토글 처리는 상위에서 하므로 여기서는 스킵

    # 개인 정보 의도 (이름, 고향, 나이, 취미) - 하이브리드 핸들러 우선
    r = smart_memory_handler(s)
    if r: return r
    
    # 파일 작업 의도 처리
    f = simple_file_handler(s)
    if f: return f

    # 인삿말 → chat_only
    if s in ("안녕","안녕하세요","하이","hello","hi"):
        return {"say":"", "actions":[], "meta":{"chat_only": True}}

    # chat 모드: 도구 힌트가 없으면 대화만
    if MODE == "chat" and not has_tool_hint(s):
        return {"say":"", "actions":[], "meta":{"chat_only": True}}

    # chat 모드 + 도구 힌트: 정책에 따라 처리
    if MODE == "chat" and has_tool_hint(s):
        if TOOLS_DEFAULT == "off":
            # 도구 금지: 설명만 (chat_only)
            return {"say":"", "actions":[], "meta":{"chat_only": True}}
        elif TOOLS_DEFAULT == "ask":
            # 실행 전 사용자에게 묻기(한 턴 승인)
            return {"say":"", "actions":[], "meta":{"chat_only": True, "ask_tool": True}}
        else:
            # on → 바로 agent 라우팅으로 넘기기 (기존 분기 호출)
            return {"say":"", "actions":[{"tool":"__ROUTE_AGENT__", "args":{"raw": s}}]}

    # agent 모드: 기존 규칙(폴더/파일/STATUS 등)으로 라우팅
    if MODE == "agent":
        return {"say":"", "actions":[{"tool":"__ROUTE_AGENT__", "args":{"raw": s}}]}

    # 기본값: 대화
    return {"say":"", "actions":[], "meta":{"chat_only": True}}
    
    # 1) Directory listing  
    if any(k in s for k in ["디렉터리", "폴더", "목록", "트리", "보여줘"]):
        acts = [{"tool": "filesystem.list_dir", "args": {"path": p}} for p in ROUTER_TARGETS]
        return {"say": "프로젝트 디렉터리 구조를 살펴볼게요.", "actions": acts}
    
    # 2) File reading
    if "STATUS.md" in s or "status.md" in s.lower():
        return {"say": "STATUS.md를 확인할게요.",
                "actions": [{"tool": "filesystem.read_file", "args": {"path": "STATUS.md"}}]}
    
    fp = _extract_filepath(s)
    if fp and any(k in s for k in ["읽어", "앞", "줄", "내용", "보여줘", "요약"]):
        return {"say": f"{fp} 내용을 확인할게요.",
                "actions": [{"tool": "filesystem.read_file", "args": {"path": fp}}]}
    
    # 3) Simple save (detect path in sentence - actual content writing uses existing logic)
    if all(k in s for k in ["저장", "workspace"]) and (".txt" in s or ".md" in s):
        fp2 = _extract_filepath(s) or "workspace/memo.txt"
        return {"say": f"{fp2}에 저장을 시도할게요.", "actions": []}
    
    return None

def _extract_json_block(text: str) -> Optional[str]:
    """Extract JSON from ```json blocks or first { to last } match"""
    if not text:
        return None
    
    # Try to find ```json block first
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    if m:
        return m.group(1)
    
    # Fall back to finding first { to last }
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        return text[start:end+1].strip()
    
    return None

def parse_assistant_payload(raw: str) -> Dict[str, Any]:
    """Safely parse model response into standard format with fallback"""
    import re, json
    if not raw:
        return {"say": "그 얘기, 조금 더 들려줄래?", "actions": []}
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw, re.S)
    block = m.group(1) if m else (raw[raw.find('{'):raw.rfind('}')+1] if '{' in raw and '}' in raw else None)
    try:
        data = json.loads(block) if block else None
        if isinstance(data, dict) and "say" in data:
            if not data.get("say", "") or not str(data.get("say")).strip():
                data["say"] = raw.strip()[:400]  # 본문 자연어로 보강
            if "actions" not in data or data["actions"] is None:
                data["actions"] = []
            return data
        # 키가 다르면 자연어 say로 폴백
        return {"say": raw.strip()[:400], "actions": []}
    except Exception:
        return {"say": raw.strip()[:400], "actions": []}

def _append_runlog(title: str, payload: Any):
    """Append a section to RUNLOG.md in JSON format"""
    try:
        RUNLOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with RUNLOG_PATH.open("a", encoding="utf-8") as f:
            f.write(f"\n\n### {ts} — {title}\n\n")
            f.write("```json\n")
            f.write(json.dumps(payload, ensure_ascii=False, indent=2))
            f.write("\n```\n")
    except Exception:
        pass  # Log failures should not interrupt main flow

class AgentRunner:
    """Core agent runner with self-modification capabilities"""
    
    def __init__(self, base_url: str = None, model: str = None):
        self.config = self._load_config()
        self.base_url = base_url or self.config.get('ai', {}).get('base_url', 'http://127.0.0.1:1234/v1')
        self.model = model or self.config.get('ai', {}).get('model', 'openai/gpt-oss-20b')
        self.extensions = {}
        self.memory = None
        self.toolbox = {}
        self.hot_history = []
        self.chat_history = []  # New: conversation history
        self.turn_count = 0  # Track conversation turns
        self.MAX_TURNS = 20  # Auto-save and exit after 20 turns
        self.execution_mode = False
        self._load_chat_config()  # Load chat mode settings from .env
        self._load_extensions()
        self._init_toolbox()
    
    def _load_chat_config(self):
        """Load chat mode settings from .env"""
        global CHATTY_MODE, MEMORY_SUMMARY_ON, REMEMBER_KV_ON, HISTORY_TURNS, JARVIS_MODE
        
        # Override global settings with .env values if present
        if 'chatty' in self.config and 'mode' in self.config['chatty']:
            CHATTY_MODE = self.config['chatty']['mode'].lower() in ['on', 'true', '1']
        if 'memory' in self.config and 'summary_on' in self.config['memory']:
            MEMORY_SUMMARY_ON = self.config['memory']['summary_on'].lower() in ['on', 'true', '1']
        if 'remember' in self.config and 'kv_on' in self.config['remember']:
            REMEMBER_KV_ON = self.config['remember']['kv_on'].lower() in ['on', 'true', '1']
        if 'history' in self.config and 'turns' in self.config['history']:
            try:
                HISTORY_TURNS = int(self.config['history']['turns'])
            except:
                pass
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from .env and config/runtime.json"""
        config = {}
        
        # Load from .env
        env_path = Path('.env')
        if env_path.exists():
            for line in env_path.read_text(encoding='utf-8').splitlines():
                if '=' in line and not line.strip().startswith('#'):
                    key, value = line.split('=', 1)
                    # Convert AI_BASE_URL -> ai.base_url format
                    parts = key.lower().split('_')
                    if len(parts) >= 2:
                        section = parts[0]
                        field = '_'.join(parts[1:])
                        if section not in config:
                            config[section] = {}
                        config[section][field] = value.strip()
        
        # Override with JSON config if exists
        json_path = Path('config/runtime.json')
        if json_path.exists():
            try:
                json_config = json.loads(json_path.read_text(encoding='utf-8'))
                for section, values in json_config.items():
                    if section not in config:
                        config[section] = {}
                    config[section].update(values)
            except Exception as e:
                print(f"Config load error: {e}")
        
        return config
    
    def _hash_path(self, path: str) -> str:
        """Generate consistent hash for path"""
        return hashlib.md5(path.encode('utf-8')).hexdigest()[:16]
    
    def _load_extensions(self):
        """Load extensions from extensions/ directory"""
        ext_dir = os.path.join(os.path.dirname(__file__), 'extensions')
        if not os.path.exists(ext_dir):
            return
            
        for filename in os.listdir(ext_dir):
            if filename.endswith('.py') and not filename.startswith('__'):
                name = filename[:-3]
                try:
                    spec = importlib.util.spec_from_file_location(name, os.path.join(ext_dir, filename))
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    self.extensions[name] = module
                    print(f"Loaded extension: {name}")
                    
                    # Special handling for memory extension
                    if name == 'memory' and hasattr(module, 'memory'):
                        self.memory = module.memory
                        print(f"Memory system loaded: {self.memory.db_path}")
                        
                except Exception as e:
                    print(f"Failed to load extension {name}: {e}")
    
    def _init_toolbox(self):
        """Initialize core toolbox"""
        self.toolbox = {
            'system.state': self._tool_system_state,
            'echo.print': self._tool_echo_print,
            'filesystem.list_dir': self._tool_list_dir,
            'filesystem.read_file': self._tool_read_file,
            'filesystem.write_file': self._tool_write_file,
            'shell.run': self._tool_shell_run,
            'http_fetch.get': self._tool_http_fetch,
            'simple_memory.get': self._tool_simple_memory_get,
            'simple_memory.set': self._tool_simple_memory_set,
            'simple_memory.all': self._tool_simple_memory_all
        }
    
    def patch(self, file_path: str, content: str, approval_level: str = "L1") -> bool:
        """
        Self-patch functionality with path guards
        
        Args:
            file_path: Path to file to patch (relative to project root)
            content: New content for the file
            approval_level: Required approval level ("L1" or "L2")
            
        Returns:
            bool: True if patch was applied or queued, False if rejected
        """
        # Normalize path consistently
        normalized_path = file_path.replace('\\', '/').replace('./', '')
        if not normalized_path.startswith('/'):
            full_path = './' + normalized_path
        else:
            full_path = normalized_path
            
        abs_path = os.path.abspath(full_path)
        project_root = os.path.abspath('.')
        
        # Guard 1: Must be within project directory
        if not abs_path.startswith(project_root):
            print(f"PATCH DENIED: Path outside project root: {file_path}")
            return False
            
        # Guard 2: Only allow /extensions and /prompts directories
        rel_path = os.path.relpath(abs_path, project_root)
        allowed_dirs = ['extensions', 'prompts']
        
        if not any(rel_path.startswith(d + os.sep) or rel_path == d for d in allowed_dirs):
            print(f"PATCH DENIED: Path not in allowed directories {allowed_dirs}: {rel_path}")
            return False
            
        # Guard 3: Prevent core file overwrites
        core_files = ['agent_runner.py', 'run_evals.py', 'export_backup.py']
        if os.path.basename(rel_path) in core_files:
            print(f"PATCH DENIED: Cannot overwrite core file: {os.path.basename(rel_path)}")
            return False
            
        # Use consistent normalized path for all operations
        final_path = normalized_path
            
        # Handle approval levels
        if approval_level == "L2":
            print(f"PATCH QUEUED (L2 approval required): {final_path}")
            self._queue_patch(final_path, content, "L2")
            return True
        elif approval_level == "L1":
            print(f"PATCH APPROVED (L1): {final_path}")
            return self._apply_patch(final_path, content)
        else:
            print(f"PATCH DENIED: Invalid approval level: {approval_level}")
            return False
    
    def _queue_patch(self, file_path: str, content: str, level: str):
        """Queue a patch for approval"""
        queue_dir = "vault/patch_queue"
        os.makedirs(queue_dir, exist_ok=True)
        
        patch_info = {
            "file_path": file_path,
            "content": content,
            "approval_level": level,
            "timestamp": time.time()
        }
        
        # Use consistent hash for queue file name
        queue_file = os.path.join(queue_dir, f"patch_{self._hash_path(file_path)}.json")
        with open(queue_file, 'w') as f:
            json.dump(patch_info, f, indent=2)
            
        if self.memory:
            self.memory.event("patch_queued", {
                "file_path": file_path,
                "approval_level": level,
                "queue_file": queue_file
            })
    
    def _apply_patch(self, file_path: str, content: str) -> bool:
        """Apply a patch to the filesystem"""
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            if self.memory:
                self.memory.event("patch_applied", {
                    "file_path": file_path,
                    "content_length": len(content)
                })
            
            print(f"PATCH APPLIED: {file_path}")
            return True
            
        except Exception as e:
            print(f"PATCH FAILED: {file_path} - {e}")
            if self.memory:
                self.memory.event("patch_failed", {
                    "file_path": file_path,
                    "error": str(e)
                })
            return False
    
    def get_pending_approvals(self) -> list:
        """Get list of patches pending approval"""
        queue_dir = "vault/patch_queue"
        if not os.path.exists(queue_dir):
            return []
            
        pending = []
        for filename in os.listdir(queue_dir):
            if filename.endswith('.json'):
                try:
                    with open(os.path.join(queue_dir, filename)) as f:
                        patch = json.load(f)
                        pending.append(patch)
                except Exception as e:
                    print(f"Error reading patch queue: {e}")
        
        return pending
    
    def approve_patch(self, file_path: str) -> bool:
        """Approve and apply a queued patch"""
        queue_dir = "vault/patch_queue"
        # Use consistent hash to find queue file
        queue_file = os.path.join(queue_dir, f"patch_{self._hash_path(file_path)}.json")
        
        if not os.path.exists(queue_file):
            print(f"No pending patch for: {file_path}")
            return False
            
        try:
            with open(queue_file) as f:
                patch = json.load(f)
            
            success = self._apply_patch(patch['file_path'], patch['content'])
            if success:
                os.remove(queue_file)
                print(f"PATCH APPROVED AND APPLIED: {file_path}")
            
            return success
            
        except Exception as e:
            print(f"Error applying approved patch: {e}")
            return False
    
    # Conductor Loop Methods
    def detect_mode(self, user_input: str) -> str:
        """Detect conversation mode from user input"""
        exec_triggers = ['실행', 'run', '해줘', 'do', '만들어', 'create', '수정', 'fix']
        if any(trigger in user_input.lower() for trigger in exec_triggers):
            self.execution_mode = True
            return 'execution'
        return 'conversation'
    
    def build_context_primer(self) -> str:
        """Build context primer with project state"""
        primer_parts = []
        
        # Project structure snapshot (top 15 files + recent 5)
        try:
            all_files = list(Path('.').glob('**/*'))
            all_files = [f for f in all_files if f.is_file() and not any(skip in str(f) for skip in ['__pycache__', '.git', 'node_modules'])]
            
            # Top 15 by size/importance
            important_files = sorted(all_files, key=lambda x: x.stat().st_size, reverse=True)[:15]
            
            # Recent 5 by modification time
            recent_files = sorted(all_files, key=lambda x: x.stat().st_mtime, reverse=True)[:5]
            
            primer_parts.append("### Project Structure:")
            primer_parts.append("Important files: " + ', '.join([str(f) for f in important_files[:10]]))
            primer_parts.append("Recent changes: " + ', '.join([str(f) for f in recent_files]))
        except Exception:
            primer_parts.append("### Project Structure: Unable to scan")
        
        # STATUS.md first 40 lines
        try:
            status_path = Path('STATUS.md')
            if status_path.exists():
                status_lines = status_path.read_text(encoding='utf-8').splitlines()[:40]
                primer_parts.append("### Current Status:")
                primer_parts.append('\n'.join(status_lines))
        except Exception:
            pass
        
        # Recent warm memory
        if self.memory:
            try:
                notes = self.memory.get_recent_notes(5)
                if notes:
                    primer_parts.append("### Recent Memory:")
                    for note in notes:
                        primer_parts.append(f"- {note.get('content', '')}")
            except Exception:
                pass
        
        # Runtime environment
        primer_parts.append("### Environment:")
        primer_parts.append(f"OS: {os.name}, Python: {sys.version.split()[0]}")
        primer_parts.append(f"Tools: {', '.join(list(self.toolbox.keys())[:10])}")
        
        return '\n'.join(primer_parts)
    
    def route_intent(self, user_input: str) -> str:
        """Route user intent to appropriate handler"""
        lower_input = user_input.lower()
        
        if any(word in lower_input for word in ['상태', 'status', '리포트']):
            return 'status'
        elif any(word in lower_input for word in ['파일', 'file', '읽어', 'read']):
            return 'file_ops'
        elif any(word in lower_input for word in ['요약', 'summary', '정리']):
            return 'summary'
        elif any(word in lower_input for word in ['실행', 'run', 'shell', '명령']):
            return 'shell'
        elif any(word in lower_input for word in ['웹', 'web', 'http', 'fetch']):
            return 'web_summary'
        else:
            return 'conversation'
    
    def plan_and_execute(self, intent: str, user_input: str) -> Dict[str, Any]:
        """Plan and execute actions based on intent"""
        actions = []
        results = []
        
        if intent == 'status':
            actions.append({'tool': 'system.state', 'args': {}})
        elif intent == 'file_ops':
            if '읽어' in user_input or 'read' in user_input:
                actions.append({'tool': 'filesystem.list_dir', 'args': {'path': '.'}})
        elif intent == 'shell':
            actions.append({'tool': 'shell.run', 'args': {'command': 'echo "Shell execution requested"'}})
        
        # Execute actions
        for action in actions:
            try:
                tool_func = self.toolbox.get(action['tool'])
                if tool_func:
                    result = tool_func(**action.get('args', {}))
                    results.append({'action': action, 'result': result, 'status': 'success'})
                else:
                    results.append({'action': action, 'result': f"Tool {action['tool']} not found", 'status': 'error'})
            except Exception as e:
                results.append({'action': action, 'result': str(e), 'status': 'error'})
        
        return {'actions': actions, 'results': results}
    
    def post_process(self, execution_result: Dict[str, Any]) -> Dict[str, Any]:
        """Post-process results for human vs log output"""
        human_output = []
        log_output = []
        
        for result in execution_result.get('results', []):
            action_name = result['action']['tool']
            status = result['status']
            
            if status == 'success':
                human_output.append(f"✅ {action_name}: OK")
                log_output.append(f"SUCCESS {action_name}: {result['result']}")
            else:
                human_output.append(f"❌ {action_name}: {result['result'][:50]}...")
                log_output.append(f"ERROR {action_name}: {result['result']}")
        
        return {
            'human': '\n'.join(human_output),
            'log': '\n'.join(log_output),
            'results_count': len(execution_result.get('results', []))
        }
    
    def _auto_note(self, user_input: str, say: str, actions: List[Dict]):
        """Auto-generate and save turn summary"""
        if not MEMORY_SUMMARY_ON or not self.memory:
            return
        
        try:
            act_names = ", ".join(a.get("tool","") for a in actions) if actions else "대화만"
            line = f"[요약] {user_input[:40]} → 응답:{(say or '')[:40]} / 실행:{act_names}"
            # Simple add to memory notes
            if hasattr(self.memory, 'event'):
                self.memory.event("turn_summary", {"content": line})
        except Exception:
            pass
    
    def _handle_name_memory(self, meta: Dict):
        """Handle name memory operations"""
        if not REMEMBER_KV_ON or not self.memory:
            return ""
            
        try:
            if meta.get("remember_name"):
                name = meta["remember_name"]
                if hasattr(self.memory, 'kv_set'):
                    self.memory.kv_set("user.name", name)
                return f"{name}님으로 기억할게요."
            elif meta.get("recall_name"):
                if hasattr(self.memory, 'kv_get'):
                    name = self.memory.kv_get("user.name")
                    if name:
                        return f"당신의 이름은 {name}이에요."
                    else:
                        return "아직 이름을 알려주지 않으셨어요. 한 번만 알려주세요!"
        except Exception:
            pass
        return ""
    
    def remember_warm(self, content: str, scope: str = "recap"):
        """Save warm memory note"""
        if self.memory and hasattr(self.memory, 'event'):
            try:
                self.memory.event(scope, {"content": content})
            except Exception as e:
                pass  # Silently handle memory errors
    
    def summarize_and_save_session(self, reason: str = "auto") -> str:
        """Summarize current session and save to memory"""
        if not self.chat_history:
            return "대화 내용이 없습니다."
        
        try:
            # Generate summary from chat history
            summary_lines = []
            summary_lines.append(f"=== 세션 요약 ({reason}) ===")
            summary_lines.append(f"총 대화 턴: {self.turn_count}")
            summary_lines.append(f"시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            summary_lines.append("")
            
            # Add conversation summary
            for i, msg in enumerate(self.chat_history[-10:]):  # Last 10 messages
                role = "사용자" if msg["role"] == "user" else "어시스턴트"
                content = msg["content"][:100] + "..." if len(msg["content"]) > 100 else msg["content"]
                summary_lines.append(f"{i+1}. {role}: {content}")
            
            summary_text = "\n".join(summary_lines)
            
            # Save to memory
            if self.memory:
                self.memory.event("session_summary", {
                    "reason": reason,
                    "turn_count": self.turn_count,
                    "summary": summary_text,
                    "chat_history_length": len(self.chat_history)
                })
                self.memory.note_add(f"세션 요약 ({reason}): {self.turn_count}턴, {summary_text[:200]}...")
            
            # Save to file (기존 방식)
            session_file = Path("memory") / f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            session_file.parent.mkdir(exist_ok=True)
            session_file.write_text(summary_text, encoding='utf-8')
            
            # 추가: 하이브리드 메모리를 통한 구조화된 요약 저장
            try:
                summary_title = f"세션요약_{reason}_{datetime.now().strftime('%m%d_%H%M')}"
                
                # 하이브리드 메모리에서 요약 저장
                if global_memory:
                    try:
                        from llm_analysis_bridge import summarize_transcript
                        summary_path = global_memory.save_summary_text(summary_title, summary_text)
                        if summary_path:
                            return f"세션 요약 완료: {session_file} + {summary_path}"
                    except Exception as e:
                        print(f"[DEBUG] 하이브리드 메모리 요약 저장 실패: {e}")
                
                # 기존 시스템 fallback
                elif hasattr(self.memory, 'personal_store') and self.memory.personal_store:
                    summary_path = self.memory.personal_store.save_summary(summary_title, summary_text)
                    if summary_path:
                        return f"세션 요약 완료: {session_file} + {summary_path}"
                        
            except Exception as e:
                print(f"[WARNING] 구조화 요약 저장 실패: {e}")
            
            return f"세션 요약 완료: {session_file}"
            
        except Exception as e:
            return f"요약 저장 실패: {e}"
    
    def check_manual_summary_command(self, user_input: str) -> bool:
        """Check if user requested manual summary"""
        summary_keywords = ["요약해줘", "요약해", "정리해줘", "정리해", "저장해줘", "저장해"]
        return any(keyword in user_input for keyword in summary_keywords)
    
    def load_previous_sessions(self) -> str:
        """Load and return summary of previous sessions"""
        try:
            if not self.memory:
                return "메모리 시스템을 사용할 수 없습니다."
            
            # Get recent session summaries from events
            events = self.memory.get_events("session_summary", limit=5)
            
            # 추가: summaries 폴더에서도 로드
            summaries_info = []
            summaries_dir = Path("memory/summaries")
            if summaries_dir.exists():
                summary_files = sorted(summaries_dir.glob("*.md"), key=lambda x: x.stat().st_mtime, reverse=True)[:3]
                for f in summary_files:
                    summaries_info.append(f"구조화 요약: {f.name}")
            
            if not events and not summaries_info:
                return "이전 세션 기록이 없습니다."
            
            summary_lines = ["=== 이전 세션들 ==="]
            
            # 이벤트 기반 세션들
            for event in events:
                payload = event["payload"]
                ts = datetime.fromtimestamp(event["ts"]).strftime('%Y-%m-%d %H:%M')
                reason = payload.get("reason", "unknown")
                turn_count = payload.get("turn_count", 0)
                summary_lines.append(f"- {ts}: {reason} 종료, {turn_count}턴")
            
            # 구조화된 요약들
            for info in summaries_info:
                summary_lines.append(f"- {info}")
            
            return "\n".join(summary_lines)
            
        except Exception as e:
            return f"이전 세션 로드 실패: {e}"

    def run_chat_turn(self, user_input: str, history: list) -> dict:
        """Run chat turn with strict LLM requirement"""
        # 실시간 LLM 상태 확인
        global LLM_ONLINE
        if REQUIRE_LLM_FOR_CHAT:
            ok, _ = llm_healthcheck()
            LLM_ONLINE = ok
            if not ok:
                print("Assistant> LM Studio 연결이 필요합니다. 모델을 시작해 주세요.")
                return {"say":"", "actions":[]}

        # ✅ 이전 세션 컨텍스트 생성 (하이브리드 메모리 포함)
        previous_context = _build_previous_context()
        
        # 확장된 시스템 프롬프트 생성
        enhanced_system_prompt = SYSTEM_PROMPT_CHAT
        if previous_context:
            enhanced_system_prompt += f"\n\n### 이전 세션 기록\n{previous_context}"
        
        # 세션 프리워밍 적용 (패치 3)
        prewarming = create_session_prewarming()
        if prewarming:
            enhanced_system_prompt += prewarming

        # 메시지 구성 (이전 컨텍스트 포함)
        history_tail = history[-(HISTORY_TURNS*2):]
        messages = [{"role":"system","content":enhanced_system_prompt}, *history_tail, {"role":"user","content":user_input}]
        
        # RECALL 주입 적용 (패치 1)
        messages = inject_recalled_facts(messages)

        try:
            raw = call_llm_or_fail(messages, is_chat=True)
        except Exception:
            # 여기에서 템플릿/폴백으로 '말'을 만들지 말 것!
            print("Assistant> (오류) LLM 연결에 실패했습니다. LM Studio를 확인해 주세요.")
            return {"say":"", "actions":[]}

        payload = parse_assistant_payload(raw)   # 정상시만 파싱
        
        # 반중복 방지 제거 - 가짜 응답 생성 방지
        global _last_chat_say
        cur = (payload.get("say") or "").strip()
        if _too_similar(_last_chat_say, cur):
            # 가짜 응답 대신 빈 응답 반환
            payload = {"say": "", "actions":[]}
        _last_chat_say = cur
        
        return {"say": payload.get("say",""), "actions": payload.get("actions",[])}
    
    def _build_previous_context(self) -> str:
        """이전 세션들의 컨텍스트 구성"""
        try:
            context_parts = []
            
            # 1. 최근 세션 요약들 (메모리에서)
            if self.memory:
                recent_events = self.memory.get_events("session_summary", limit=3)
                if recent_events:
                    context_parts.append("**최근 세션 요약:**")
                    for event in recent_events:
                        payload = event["payload"]
                        ts = datetime.fromtimestamp(event["ts"]).strftime('%m-%d %H:%M')
                        reason = payload.get("reason", "unknown")
                        turn_count = payload.get("turn_count", 0)
                        summary = payload.get("summary", "")[:300]  # 첫 300자만
                        context_parts.append(f"- [{ts}] {reason} 세션 ({turn_count}턴): {summary}...")
            
            # 2. 저장된 개인 정보 (KV에서)
            try:
                # 하이브리드 메모리에서 개인 정보 조회
                if global_memory:
                    personal_keys = ["user.name", "user.hometown", "user.age", "user.hobby", 
                                   "user.son.name", "user.son.hobby", "user.son.age"]
                    personal_info = []
                    for key in personal_keys:
                        value = global_memory.recall(key)
                        if value:
                            personal_info.append(f"- {key}: {value}")
                    
                    if personal_info:
                        context_parts.append("\n**저장된 개인 정보:**")
                        context_parts.extend(personal_info)
                        
                # 기존 시스템 fallback
                elif self.memory and hasattr(self.memory, 'personal_store') and self.memory.personal_store:
                    facts = self.memory.personal_store.get_all_facts()
                    if facts:
                        context_parts.append("\n**저장된 개인 정보:**")
                        for key, value in facts.items():
                            if key.startswith('user.'):
                                context_parts.append(f"- {key}: {value}")
            except Exception:
                pass
            
            # 3. 최근 요약 파일들 (파일에서)
            try:
                summaries_dir = Path("memory/summaries")
                if summaries_dir.exists():
                    summary_files = sorted(
                        summaries_dir.glob("*.md"), 
                        key=lambda x: x.stat().st_mtime, 
                        reverse=True
                    )[:2]  # 최근 2개만
                    
                    if summary_files:
                        context_parts.append("\n**최근 구조화 요약:**")
                        for f in summary_files:
                            try:
                                content = f.read_text(encoding='utf-8')
                                # 마크다운 헤더와 메타데이터 제거 후 핵심 내용만 추출
                                lines = content.split('\n')
                                summary_content = []
                                in_content = False
                                for line in lines:
                                    if line.strip() == '---' and not in_content:
                                        in_content = True
                                        continue
                                    elif line.strip() == '---' and in_content:
                                        break
                                    elif in_content and not line.startswith('*'):
                                        summary_content.append(line)
                                
                                if summary_content:
                                    content_text = '\n'.join(summary_content)[:200]
                                    context_parts.append(f"- {f.stem}: {content_text}...")
                            except Exception:
                                continue
            except Exception:
                pass
            
            return "\n".join(context_parts) if context_parts else ""
            
        except Exception as e:
            print(f"[WARNING] 이전 컨텍스트 구성 실패: {e}")
            return ""

    def run_turn(self, user_input: str) -> dict:
        """New chat-first turn handler"""
        payload = route_intent(user_input)
        meta = payload.get("meta") or {}
        is_chat_only = meta.get("chat_only", False)
        ask_tool = meta.get("ask_tool", False)

        # 5-1) chat 모드 → 반드시 LLM 호출
        if is_chat_only:
            result = self.run_chat_turn(user_input, self.chat_history)
            
            # 도구 실행 묻기(ask_tool)
            if ask_tool and has_tool_hint(user_input) and result.get("say"):
                yn = input("도구로 처리할까요? (y/n) ").strip().lower()
                if yn == "y":
                    # 한 턴만 agent 라우팅 실행
                    return self.run_agent_once(user_input, say_prefix=result.get("say",""))

            return result
        
        # 5-1.5) needs_chat 플래그 체크 - 메모리 처리 후 대화 필요
        if meta.get("needs_chat", False):
            # 시스템 힌트가 있으면 컨텍스트에 추가
            chat_hint = meta.get("chat_sys_hint", "")
            enhanced_history = self.chat_history.copy()
            if chat_hint:
                enhanced_history.append({"role": "system", "content": f"참고: {chat_hint}"})
            
            # LLM 대화 모드로 전환
            result = self.run_chat_turn(user_input, enhanced_history)
            return result

        # 5-2) 액션 실행이 필요한 경우 (이름 저장/조회 등)
        acts = payload.get("actions") or []
        if acts and not any(a.get("tool") == "__ROUTE_AGENT__" for a in acts):
            # 액션 실행
            results = []
            for act in acts:
                if not isinstance(act, dict):
                    continue
                tool = act.get("tool")
                args = act.get("args", {})
                try:
                    tool_func = self.toolbox.get(tool)
                    if tool_func:
                        result = tool_func(**args) if isinstance(args, dict) else tool_func()
                        results.append({"tool": tool, "ok": True, "result": result})
                    else:
                        results.append({"tool": tool, "ok": False, "error": f"Tool {tool} not found"})
                except Exception as e:
                    results.append({"tool": tool, "ok": False, "error": str(e)})
            
            # 후처리 실행 및 payload 업데이트
            payload = self.post_actions_decorate(payload, results)
            return {"say": payload.get("say", ""), "actions": acts, "results": results}

        # 5-3) agent 모드/신호 → 기존 라우팅으로 실행
        if any(a.get("tool") == "__ROUTE_AGENT__" for a in acts) or MODE == "agent":
            return self.run_agent_once(user_input)

        # 기본: 빈 응답 - 가짜 응답 방지
        return {"say":"", "actions":[]}

    def run_agent_once(self, user_input: str, say_prefix: str = ""):
        """Execute agent routing for one turn only"""
        # Use existing conductor_loop logic for agent mode
        result = self.conductor_loop_legacy(user_input)
        return {"say": say_prefix, "actions": [], "agent_result": result}

    def conductor_loop_legacy(self, user_input: str) -> str:
        """Legacy conductor loop for agent mode - 실제 AI 처리"""
        try:
            # LLM을 통해 실제 사용자 요청 처리
            if LLM_ONLINE:
                messages = [
                    {"role": "system", "content": f"""당신은 파일 시스템을 관리하는 AI 어시스턴트입니다.

사용 가능한 도구들:
{', '.join(self.toolbox.keys())}

사용자의 요청을 분석하고 적절한 도구를 사용해서 작업을 수행하세요.
파일을 만들 때는 filesystem.write_file을 사용하고, 
파일을 읽을 때는 filesystem.read_file을 사용하고,
디렉토리를 확인할 때는 filesystem.list_dir을 사용하세요.

응답은 간단명료하게 해주세요."""},
                    {"role": "user", "content": user_input}
                ]
                
                llm_response = call_llm_or_fail(messages, is_chat=False)
                
                # 간단한 파일 작업 패턴 매칭으로 실제 작업 수행
                if "파일을 만들" in user_input or "파일을 생성" in user_input:
                    # 파일명 추출 시도
                    import re
                    filename_match = re.search(r'(\w+\.txt)', user_input)
                    if filename_match:
                        filename = filename_match.group(1)
                        content = "AI가 생성한 파일입니다."
                        if "내용" in user_input and "'" in user_input:
                            # 따옴표 안의 내용 추출
                            content_match = re.search(r"'([^']+)'", user_input)
                            if content_match:
                                content = content_match.group(1)
                        
                        # 실제 파일 생성
                        write_result = self._tool_write_file(filename, content)
                        return f"파일 생성 완료: {write_result}"
                
                return f"AI 처리: {llm_response[:100]}..."
            else:
                return "LLM 오프라인 - 기본 처리만 가능"
                
        except Exception as e:
            return f"처리 오류: {str(e)}"

    def handle_cli(self, cmd: str) -> bool:
        """Handle console CLI commands"""
        global MODE, TOOLS_DEFAULT, LLM_ONLINE
        c = (cmd or "").strip().lower()
        
        if c == "!ping":
            ok, err = llm_healthcheck()
            LLM_ONLINE = ok
            print(f"[LLM] {'ONLINE' if ok else 'OFFLINE'}  {'' if ok else err}")
            return True
        
        if c.startswith("!mode"):
            parts = c.split(maxsplit=1)
            if len(parts) > 1:
                m = parts[1]
                if m in ("chat","agent"):
                    MODE = m
                    print(f"MODE set to {MODE}")
                else:
                    print("usage: !mode chat|agent")
            else:
                print("usage: !mode chat|agent")
            return True
            
        if c.startswith("!tools"):
            parts = c.split(maxsplit=1)
            if len(parts) > 1:
                t = parts[1]
                if t in ("ask","on","off"):
                    TOOLS_DEFAULT = t
                    print(f"TOOLS_DEFAULT set to {TOOLS_DEFAULT}")
                else:
                    print("usage: !tools ask|on|off")
            else:
                print("usage: !tools ask|on|off")
            return True
            
        if c.startswith("!status"):
            print(f"MODE={MODE}  TOOLS_DEFAULT={TOOLS_DEFAULT}  HISTORY_TURNS={HISTORY_TURNS}  LLM={'ONLINE' if LLM_ONLINE else 'OFFLINE'}")
            return True
            
        return False

    def post_actions_decorate(self, payload, results):
        """Handle personal info query response decoration with evidence block"""
        meta = payload.get("meta") or {}
        if meta.get("post") == "remember_get":
            info_type = meta.get("info_type", "name")
            value = None
            
            # 결과에서 값 추출
            for r in results:
                if r.get("tool")=="memory_kv_get" and r.get("ok"):
                    v = r.get("result") or {}
                    value = v.get("value") if isinstance(v, dict) else None
                    break
            
            # 정보 타입별 응답 생성
            if info_type == "name":
                say = f"{value}님이죠. 반가워요!" if value else "아직 몰라요. '내 이름은 OOO'라고 한 번 알려주세요."
            elif info_type == "hometown":
                say = f"{value}이시군요!" if value else "아직 고향을 모르겠어요. '나는 OOO 살아'라고 알려주세요."
            elif info_type == "age":
                say = f"{value}살이시군요!" if value else "아직 나이를 모르겠어요. '나는 OO살이야'라고 알려주세요."
            elif info_type == "hobby":
                say = f"{value} 취미를 가지고 계시는군요!" if value else "아직 취미를 모르겠어요. '내 취미는 OOO야'라고 알려주세요."
            elif info_type == "son_name":
                say = f"아드님 이름이 {value}이시군요!" if value else "아직 아들 이름을 모르겠어요. '우리 아들 이름은 OOO야'라고 알려주세요."
            elif info_type == "son_hobby":
                say = f"아들이 {value}를 좋아하시는군요!" if value else "아직 아들 취미를 모르겠어요. '우리 아들 취미는 OOO야'라고 알려주세요."
            else:
                say = f"기억하고 있어요: {value}" if value else "아직 그 정보는 모르겠어요."
            
            # 근거 블록 추가
            if value:
                evidence_block = f"""

## 근거 블록
- KV: memory/kv.json
- 이벤트: memory/events.jsonl
- 개인기억 시스템: 동의 기반 로컬 저장"""
                say = say + evidence_block
            
            # payload의 say를 덮어써서 LLM 응답 대신 이 메시지가 표시되도록 함
            payload["say"] = say
            return payload
        return payload

    def conductor_loop(self, user_input: str) -> str:
        """Main conductor loop with chat-first logic"""
        try:
            # Check for CLI commands first
            if user_input.strip().startswith("!"):
                if self.handle_cli(user_input):
                    return "명령 처리 완료"
            
            # Use new chat-first turn handler
            result = self.run_turn(user_input)
            
            # Display result with safety check
            say = result.get("say", "").strip()
            meta = result.get("meta", {})
            
            if say:
                print(f"\n{_jarvis(say)}")
            elif not meta.get("hybrid_memory", False) and not meta.get("needs_chat", False):
                # 안전장치: 메모리 처리가 아닌데 빈 응답이면 경고
                print(f"\n[WARNING] 빈 응답 감지 - 사용자 입력 처리되지 않음")
                print(f"[DEBUG] result: {result}")
            
            # Handle actions if any
            actions = result.get("actions", [])
            if actions:
                print(f"Actions: {len(actions)}개 실행됨")
            
            # Update chat history
            self.chat_history.append({"role": "user", "content": user_input})
            self.chat_history.append({"role": "assistant", "content": say})
            self.turn_count += 1
            
            # Check for manual summary command
            if self.check_manual_summary_command(user_input):
                summary_result = self.summarize_and_save_session("manual")
                print(f"\n[SUMMARY] {summary_result}")
            
            # Check for auto-summary and exit after MAX_TURNS
            elif self.turn_count >= self.MAX_TURNS:
                summary_result = self.summarize_and_save_session("auto")
                print(f"\n[AUTO-SUMMARY] {summary_result}")
                print(f"\n[INFO] {self.MAX_TURNS}턴 완료. 자동 종료합니다.")
                
                # Reset for new session (but keep memory)
                self.turn_count = 0
                self.chat_history = []
                
                # 새 세션 시작 알림 (이전 세션 정보 포함)
                previous_info = self._build_previous_context()
                if previous_info:
                    return f"자동 요약 완료 - 새 세션을 시작합니다.\n\n이전 세션 기록이 있어 계속 기억하고 있습니다."
                else:
                    return "자동 요약 완료 - 새 세션을 시작합니다."
            
            # Keep history within limits
            if len(self.chat_history) > HISTORY_TURNS * 2:
                self.chat_history = self.chat_history[-(HISTORY_TURNS * 2):]
            
            return "처리 완료"
            
        except Exception as e:
            return f"오류: {str(e)}"
    
    def _simulate_assistant_response(self, user_input: str, chat_only: bool = False) -> str:
        """Simulate assistant response for testing (replace with actual LLM call)"""
        lower_input = user_input.lower()
        
        # Chat-only mode responses  
        if chat_only:
            if "날씨" in user_input:
                return '{"say": "날씨가 별로라니 아쉽네요. 따뜻한 차라도 한 잔 드시면 어떨까요?", "actions": []}'
            elif "컨텍스트" in user_input and "길이" in user_input:
                return '{"say": "컨텍스트 길이는 모델이 한 번에 기억할 수 있는 정보의 양을 말해요.", "actions": []}'
            else:
                return '{"say": "흥미로운 말씀이네요. 더 자세히 말씀해 주시겠어요?", "actions": []}'
        
        if "안녕" in user_input:
            return '{"say": "안녕하세요! 무엇을 도와드릴까요?", "actions": []}'
        elif "폴더" in user_input or "파일" in user_input:
            return '{"say": "현재 폴더의 파일들을 확인해보겠습니다.", "actions": [{"tool": "filesystem.list_dir", "args": {"path": "."}}]}'
        elif "status.md" in lower_input:
            return '{"say": "STATUS.md 파일을 읽어서 요약해드리겠습니다.", "actions": [{"tool": "filesystem.read_file", "args": {"path": "STATUS.md"}}]}'
        elif "자유롭게" in user_input:
            return "JSON 규칙을 무시하고 자유롭게 설명드리자면, 저는 AI-LEE 시스템의 핵심 구성요소입니다. 다양한 작업을 수행할 수 있으며..."
        elif "workspace/memo.txt" in user_input:
            return '{"say": "memo.txt 파일에 내용을 저장하고 확인해보겠습니다.", "actions": [{"tool": "filesystem.write_file", "args": {"path": "workspace/memo.txt", "content": "테스트"}}, {"tool": "filesystem.read_file", "args": {"path": "workspace/memo.txt"}}]}'
        else:
            return '{"say": "요청을 처리해드리겠습니다.", "actions": [{"tool": "system.state", "args": {}}]}'
    
    
    # Core Tools Implementation
    def _tool_system_state(self) -> Dict[str, Any]:
        """Get system state"""
        try:
            top_files = [str(f) for f in Path('.').glob('*') if f.is_file()][:20]
            return {
                'model': self.model,
                'base_url': self.base_url,
                'tools': list(self.toolbox.keys()),
                'cwd': os.getcwd(),
                'os': os.name,
                'python': sys.version.split()[0],
                'top_files': top_files
            }
        except Exception as e:
            return {'error': str(e)}
    
    def _tool_echo_print(self, message: str) -> str:
        """Simple echo tool"""
        print(f"Echo: {message}")
        return message
    
    def _tool_list_dir(self, path: str = '.') -> List[str]:
        """List directory contents"""
        try:
            path_obj = Path(path)
            if path_obj.is_dir():
                return [str(f) for f in path_obj.iterdir()][:50]  # Limit to 50
            return []
        except Exception as e:
            return [f"Error: {e}"]
    
    def _tool_read_file(self, path: str) -> str:
        """Read file contents"""
        try:
            file_path = Path(path)
            if file_path.exists() and file_path.is_file():
                content = file_path.read_text(encoding='utf-8')
                return content[:5000]  # Limit to 5000 chars for console
            return "File not found"
        except Exception as e:
            return f"Read error: {e}"
    
    def _tool_write_file(self, path: str, content: str) -> str:
        """Write file contents"""
        try:
            file_path = Path(path)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding='utf-8')
            return f"Written {len(content)} chars to {path}"
        except Exception as e:
            return f"Write error: {e}"
    
    def _tool_shell_run(self, command: str) -> str:
        """Run shell command (L2 approval required)"""
        # Check safety policy
        if not self._check_safety_policy('shell.run', 'L2'):
            return "❌ L2 approval required for shell commands"
        
        # Execute shell command
        try:
            import subprocess
            result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=30)
            output = f"Exit code: {result.returncode}\n"
            if result.stdout:
                output += f"STDOUT:\n{result.stdout}\n"
            if result.stderr:
                output += f"STDERR:\n{result.stderr}\n"
            return output
        except subprocess.TimeoutExpired:
            return "❌ Command timed out (30s limit)"
        except Exception as e:
            return f"❌ Shell error: {e}"
    
    def _tool_http_fetch(self, url: str) -> str:
        """HTTP fetch tool"""
        try:
            return f"HTTP fetch requested: {url}"
        except Exception as e:
            return f"Fetch error: {e}"
    
    def _tool_simple_memory_get(self, query: str) -> Dict[str, Any]:
        """단순 메모리에서 정보 조회"""
        if SIMPLE_MEMORY_AVAILABLE:
            try:
                result = get_memory_info(query)
                return {
                    'query': query,
                    'found': result['found'],
                    'response': result['response'],
                    'info': result.get('info', {})
                }
            except Exception as e:
                return {'error': f'메모리 조회 실패: {e}'}
        return {'error': '단순 메모리 시스템이 없습니다'}
    
    def _tool_simple_memory_set(self, user_input: str) -> str:
        """단순 메모리에 정보 저장"""
        if SIMPLE_MEMORY_AVAILABLE:
            try:
                result = analyze_conversation(user_input)
                if result['stored_info']:
                    items = ', '.join(result['stored_info'])
                    return f"저장 완료: {items}"
                else:
                    return "저장할 개인정보가 발견되지 않았습니다"
            except Exception as e:
                return f'메모리 저장 실패: {e}'
        return '단순 메모리 시스템이 없습니다'
    
    def _tool_simple_memory_all(self) -> Dict[str, Any]:
        """전체 메모리 조회"""
        if SIMPLE_MEMORY_AVAILABLE:
            try:
                from simple_ai_memory import get_full_memory
                memory_data = get_full_memory()
                return {
                    'user_info': memory_data.get('user', {}),
                    'conversation_count': len(memory_data.get('conversations', [])),
                    'last_updated': memory_data.get('last_updated', 'Unknown')
                }
            except Exception as e:
                return {'error': f'전체 메모리 조회 실패: {e}'}
        return {'error': '단순 메모리 시스템이 없습니다'}
    
    # 기존 복잡한 메모리 시스템들을 단순한 AI 직접 제어 시스템으로 교체 완료

    def run(self):
        """Main execution loop with interactive conductor"""
        print(f"Direct Agent Runner - 연결 완료?")
        print(f"  base_url: {BASE_URL}")
        print(f"  model:    {self.model}")
        print(f"  LLM:      {'ONLINE' if LLM_ONLINE else 'OFFLINE'}")
        print(f"  profile:  JSON_SAFE+ROUTER(ON)")
        print(f"Extensions loaded: {len(self.extensions)}")
        print(f"Tools available: {len(self.toolbox)}")
        
        if self.memory:
            stats = self.memory.get_stats()
            print(f"Memory system: {stats}")
            self.memory.event("agent_started", {
                "base_url": self.base_url,
                "model": self.model,
                "extensions": list(self.extensions.keys())
            })
        
        # Show pending approvals
        pending = self.get_pending_approvals()
        if pending:
            print(f"Pending L2 approvals: {len(pending)}")
            for patch in pending:
                print(f"  - {patch['file_path']} (Level: {patch['approval_level']})")
        
        # Load previous session info and memory stats
        previous_sessions = self.load_previous_sessions()
        if previous_sessions and "이전 세션 기록이 없습니다." not in previous_sessions:
            print(f"\n{previous_sessions}")
        
        # Show memory system stats
        if self.memory and hasattr(self.memory, 'personal_store') and self.memory.personal_store:
            try:
                stats = self.memory.personal_store.get_stats()
                if stats.get('summaries_saved', 0) > 0:
                    print(f"\n메모리 통계: 사실 {stats.get('facts_stored', 0)}개, 요약 {stats.get('summaries_saved', 0)}개")
            except Exception:
                pass
        
        print("\nAI-LEE Conductor Ready")
        print("Type 'help' for commands, or start chatting...")
        print(f"자동 요약: {self.MAX_TURNS}턴 후 / 수동 요약: '요약해줘' 입력")
        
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
                    elif user_input.lower() == 'help':
                        self._show_help()
                        continue
                    elif user_input.lower() == 'status':
                        state = self._tool_system_state()
                        print(f"System: {state['model']}, Tools: {len(state['tools'])}, Files: {len(state['top_files'])}")
                        continue
                    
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
    
    def _show_help(self):
        """Show help information"""
        help_text = """
[AI-LEE Commands]

**System:**
- status : Show system state
- help   : This help
- exit   : Quit

**Tools Available:**
""" + "\n".join([f"- {tool}" for tool in sorted(self.toolbox.keys())]) + """

**Conversation:**
- Chat naturally for execution mode  
- Use keywords: 실행, 상태, 파일, 요약, 웹
"""
        print(help_text)
    
    def _check_safety_policy(self, tool_name: str, required_level: str) -> bool:
        """Check if tool execution is allowed based on safety policy"""
        # L1 tools (auto-approved)
        L1_tools = self.config.get('safety', {}).get('L1_tools', [
            'filesystem.*', 'echo.print', 'http_fetch.get', 'system.state'
        ])
        
        # L2 tools (require approval)  
        L2_tools = self.config.get('safety', {}).get('L2_tools', [
            'shell.run', 'restore.apply', 'core.*'
        ])
        
        # Check if tool matches L1 patterns
        for pattern in L1_tools:
            if pattern.endswith('*') and tool_name.startswith(pattern[:-1]):
                return True
            elif pattern == tool_name:
                return True
        
        # For L2 tools, currently auto-deny (would require user approval in full implementation)
        if required_level == 'L2':
            for pattern in L2_tools:
                if pattern.endswith('*') and tool_name.startswith(pattern[:-1]):
                    return False  # In real implementation, this would prompt for approval
                elif pattern == tool_name:
                    return False
        
        # Default allow for unclassified tools
        return True

def main():
    parser = argparse.ArgumentParser(description="AI-LEE Agent Runner")
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1",
                       help="Base URL for API endpoint")
    parser.add_argument("--model", default="openai/gpt-oss-20b",
                       help="Model to use")
    
    args = parser.parse_args()
    
    runner = AgentRunner(base_url=args.base_url, model=args.model)
    
    try:
        runner.run()
    finally:
        # 자동 백업 실행
        try:
            import export_backup
            backup_path = export_backup.create_auto_backup("자동저장: Agent Runner 종료")
            print(f"자동 백업 완료: {backup_path}")
        except Exception as e:
            print(f"자동 백업 실패: {e}")

if __name__ == "__main__":
    main()