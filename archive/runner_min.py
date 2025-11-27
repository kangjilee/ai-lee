#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Direct Agent Runner — LM Studio 로컬 LLM과 직접 대화하며, 내 PC에서 작업을 실행하는
미니멀(표준 라이브러리만) 러너입니다. Claude Code 없이 단독 사용 가능.

[사용법]
1) LM Studio Local Server를 켜고 모델을 로드하세요.
   예) base URL: http://127.0.0.1:1234/v1
      모델명  : openai/gpt-oss-20b (LM Studio에 표시되는 정확한 이름)
2) 이 파일을 프로젝트 루트에 runner_min.py 라는 이름으로 저장.
3) 실행:
   py runner_min.py --base-url http://127.0.0.1:1234/v1 --model openai/gpt-oss-20b
4) 프롬프트(You>)에 자연어로 지시하세요. L2(위험) 단계는 실행 전 승인(y/N)을 묻습니다.

[디자인]
- ReAct 스타일 루프, 외부 의존성 없음.
- LLM 응답은 반드시 하나의 JSON 객체를 코드블록 안에 반환해야 함(엄격).
- 제공 도구: filesystem(read/write/list), shell(run), echo(print)
- 안전 레벨: L0(읽기), L1(./workspace 쓰기 허용), L2(위험: shell 등 → 승인 필요)

[확장 팁]
- TOOLBOX 에 도구를 추가하여 HTTP, 브라우저, GUI 자동화 등 확장 가능.
- pip 설치가 필요하면:  "{sys.executable} -m pip install <패키지>" 형태 권장.
"""

import json
import sys
import subprocess
import urllib.request
import argparse
from pathlib import Path
from typing import List, Dict, Any

# ====================== LLM 시스템 프롬프트 ======================

SYSTEM_PROMPT = """직접 터미널에서 작업하는 AI assistant입니다. LM Studio 로컬 LLM이 PC 상에서 파일/폴더 관리, 간단한 shell 실행 등을 처리합니다.

[도구 목록]
- filesystem.read_file: {"path": "경로"} → 파일 읽기 (L0: 안전)
- filesystem.write_file: {"path": "./workspace/파일", "content": "내용", "mode": "w|a"} → workspace 에만 기록 (L1: 제한적 쓰기)
- filesystem.list_dir: {"path": "디렉토리경로"} → 목록 조회 (L0: 안전)
- shell.run: {"cmd": "명령어", "timeout": 120} → 시스템 명령 실행 (L2: 위험 → 승인 필요)
- echo.print: {"message": "메시지"} → 단순 출력용 (L0: 안전)

[중요 규칙]
- filesystem.write_file 은 **반드시 ./workspace 하위 경로에만** 기록.
- shell.run 은 짧고 안전한 명령만. 백그라운드 데몬/장시간 작업 금지.
- actions 수는 최대 5개. 실패 시 다음 계획을 조정.
- 실행에 앞서 사용자가 승인해야 할 작업은 level=L2 로 남겨두기.

[응답 JSON 스키마(엄격)]
{
  "say": "사용자에게 보여줄 짧은 메시지(한국어 OK)",
  "actions": [
    {
      "tool": "filesystem.read_file|filesystem.write_file|filesystem.list_dir|shell.run|echo.print",
      "args": { ... },
      "level": "L0|L1|L2",
      "explain": "이 단계가 필요한 이유(짧게)"
    }
  ]
}

[출력 형식 강제]
- 전체 응답은 **단 하나의 코드블록** 속 **유효한 JSON** 이어야 합니다.
- 코드펜스는 ```json 을 사용하세요.
- 만약 실행할 액션이 없다면 아래처럼 출력하세요:
```json
{"say":"ok","actions":[]}
```"""

# 포맷이 잘못 나왔을 때 1회 재시도용 메시지
FORMAT_REPAIR_PROMPT = (
    "형식만 수정: 스키마에 맞는 **단 하나의** `json 코드블록` 으로만 답하세요. "
    "추가 텍스트 금지. 액션이 없으면 {\"say\":\"ok\",\"actions\":[]} 를 반환."
)

# ============================== LM Studio 호출 ==============================

def call_llm(base_url: str, model: str, messages: List[Dict[str, Any]], temperature: float = 0.0) -> str:
    url = base_url.rstrip('/') + "/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = resp.read().decode("utf-8")
        j = json.loads(body)
        return j["choices"][0]["message"]["content"]

# ============================== 도구 구현 ===================================

WORKSPACE = Path("workspace").resolve()
WORKSPACE.mkdir(exist_ok=True, parents=True)

def fs_read_file(args: Dict[str, Any]) -> Dict[str, Any]:
    path = Path(args.get("path", "")).expanduser().resolve()
    if not path.exists() or not path.is_file():
        return {"ok": False, "error": f"no such file: {path}"}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        return {"ok": True, "content": text[:20000]}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def fs_write_file(args: Dict[str, Any]) -> Dict[str, Any]:
    path = Path(args.get("path", "")).expanduser().resolve()
    if not str(path).startswith(str(WORKSPACE)):
        return {"ok": False, "error": f"writes restricted to workspace: {WORKSPACE}"}
    mode = args.get("mode", "w")
    content = args.get("content", "")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if mode not in ("w", "a"):
            return {"ok": False, "error": "mode must be 'w' or 'a'"}
        with open(path, mode, encoding="utf-8") as f:
            f.write(content)
        return {"ok": True, "path": str(path)}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def fs_list_dir(args: Dict[str, Any]) -> Dict[str, Any]:
    path = Path(args.get("path", ".")).expanduser().resolve()
    if not path.exists() or not path.is_dir():
        return {"ok": False, "error": f"no such dir: {path}"}
    entries = []
    for p in sorted(path.iterdir()):
        typ = "dir" if p.is_dir() else "file"
        entries.append({"name": p.name, "type": typ})
    return {"ok": True, "entries": entries[:500]}

def shell_run(args: Dict[str, Any]) -> Dict[str, Any]:
    cmd = args.get("cmd", "")
    timeout = int(args.get("timeout", 120))
    if not cmd:
        return {"ok": False, "error": "missing cmd"}
    try:
        proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return {
            "ok": proc.returncode == 0,
            "code": proc.returncode,
            "stdout": proc.stdout[-10000:],
            "stderr": proc.stderr[-10000:],
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"timeout after {timeout}s"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def echo_print(args: Dict[str, Any]) -> Dict[str, Any]:
    return {"ok": True, "echo": args}

TOOLBOX = {
    "filesystem.read_file": (fs_read_file, "L0"),
    "filesystem.write_file": (fs_write_file, "L1"),
    "filesystem.list_dir": (fs_list_dir, "L0"),
    "shell.run": (shell_run, "L2"),
    "echo.print": (echo_print, "L0"),
}

# ============================== JSON 파싱 ===================================

# `json {...}` 또는 단순 `{...}` 모두 허용
import re as _re
JSON_BLOCK = _re.compile(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", _re.IGNORECASE)

def extract_json_block(text: str) -> Dict[str, Any]:
    txt = (text or "").strip()
    m = JSON_BLOCK.search(txt)
    raw = m.group(1).strip() if m else txt
    try:
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError("assistant returned non-object JSON")
        obj.setdefault("say", "")
        obj.setdefault("actions", [])
        return {"ok": True, "obj": obj}
    except Exception as e:
        return {"ok": False, "error": f"LLM output parsing error: {e}"}

# ============================== 메인 루프 ===================================

def pretty(d: Any) -> str:
    return json.dumps(d, ensure_ascii=False, indent=2)

def need_approval(level: str, tool: str) -> bool:
    if level.upper() == "L2":
        return True
    if tool == "shell.run":
        return True
    return False

def run_turn(base_url: str, model: str, history: List[Dict[str, Any]], user_text: str) -> Dict[str, Any]:
    history.append({"role": "user", "content": user_text})
    resp = call_llm(base_url, model, history)
    parsed = extract_json_block(resp)

    if not parsed["ok"]:
        history.append({"role": "user", "content": FORMAT_REPAIR_PROMPT})
        resp = call_llm(base_url, model, history)
        parsed = extract_json_block(resp)

    if not parsed["ok"]:
        summary = {"say": parsed["error"], "results": []}
        history.append({"role": "assistant", "content": pretty(summary)})
        return summary

    obj = parsed["obj"]
    say = obj.get("say", "")
    actions = obj.get("actions", [])
    if not isinstance(actions, list):
        actions = []

    results = []
    for i, a in enumerate(actions, 1):
        tool = a.get("tool")
        args = a.get("args", {})
        level = (a.get("level") or "").upper() or TOOLBOX.get(tool, (None, "L0"))[1]

        if tool not in TOOLBOX:
            results.append({"i": i, "tool": tool, "ok": False, "error": "unknown tool"})
            continue

        fn, default_level = TOOLBOX[tool]
        if not level:
            level = default_level

        if need_approval(level, tool):
            print(f"\n[L2 승인 필요] {tool} {args}")
            ans = input("Approve? (y/N): ").strip().lower()
            if ans != "y":
                results.append({"i": i, "tool": tool, "ok": False, "error": "user denied"})
                continue

        out = fn(args)
        results.append({"i": i, "tool": tool, "level": level, **out})

    summary = {"say": say, "results": results}
    history.append({"role": "assistant", "content": pretty(summary)})
    return summary

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True, help="예: http://127.0.0.1:1234/v1")
    ap.add_argument("--model", required=True, help="LM Studio에 표시되는 모델명(정확히)")
    args = ap.parse_args()

    print("Direct Agent Runner - 연결 완료:")
    print(f"  base_url: {args.base_url}\n  model:    {args.model}")

    history = [{"role": "system", "content": SYSTEM_PROMPT}]

    print("\n요청을 입력하세요. 예) '현재 폴더 목록 보여줘.' 또는 'workspace/memo.txt에 메모 저장해.'")
    while True:
        try:
            user_text = input("\nYou> ").strip()
            if user_text.lower() in {"quit", "exit"}:
                print("bye!")
                break
            summary = run_turn(args.base_url, args.model, history, user_text)
            print("\nAssistant>", summary.get("say", ""))
            print(pretty({"actions_results": summary.get("results", [])}))
        except KeyboardInterrupt:
            print("\n^C - 중단. 종료하려면 'exit' 입력.")
        except Exception as e:
            print("Error:", e)

if __name__ == "__main__":
    main()