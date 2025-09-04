# memory/memory_store.py
import os
import json
import time
import base64
import tempfile
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List

# Import SSOT paths
try:
    from config.paths import KV_PATH, EVENTS_PATH, NOTES_PATH
except ImportError:
    # Fallback if config doesn't exist
    KV_PATH = "memory/kv.json"
    EVENTS_PATH = "memory/events.jsonl"
    NOTES_PATH = "memory/notes.jsonl"

# Memory path isolation patch
import os
from pathlib import Path

def get_memory_root():
    """메모리 루트 경로 반환 (테스트 격리 지원)"""
    root = os.environ.get('AI_LEE_MEMORY_ROOT')
    if root:
        Path(root).mkdir(parents=True, exist_ok=True)
        return root
    return 'memory'


logging.basicConfig(level=logging.INFO)
log = logging.getLogger("MemoryStore")

# SSOT 스위치
SSOT = (os.getenv("AI_LEE_SSOT") or "unified").lower()  # "unified" | "kv"

def _kv_path():
    return Path(KV_PATH)

def _events_path():
    return Path(EVENTS_PATH)

# 디버그 모드 설정
DEBUG_MEMORY = os.getenv("DEBUG_MEMORY", "false").lower() == "true"

MEM_DIR = get_memory_root()
SUM_DIR = os.path.join(MEM_DIR, "summaries")

# 디렉토리 생성
os.makedirs(MEM_DIR, exist_ok=True)
os.makedirs(SUM_DIR, exist_ok=True)

def _atomic_write_text(path: Path, text: str, encoding="utf-8"):
    """원자적 파일 쓰기"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", delete=False, dir=str(path.parent), encoding=encoding) as tmp:
        tmp.write(text)
        tmp.flush()
        os.fsync(tmp.fileno())
        tmp_name = tmp.name
    os.replace(tmp_name, path)

def _atomic_write_json(path: Path, data: dict):
    """원자적 JSON 파일 쓰기"""
    json_text = json.dumps(data, ensure_ascii=False, indent=2)
    _atomic_write_text(path, json_text)

def now():
    """현재 시간 UTC 포맷"""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

def _load_kv():
    """KV 저장소 로드"""
    try:
        kv_path = _kv_path()
        with open(kv_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _load_kv_from_disk():
    """디스크에서 직접 KV 로드 (검증용)"""
    return _load_kv()

def _save_kv(kv: dict):
    """KV 저장소 저장 (원자적 연산)"""
    _atomic_write_json(_kv_path(), kv)

class MemoryStore:
    """동의 기반 개인기억 저장소"""
    
    def __init__(self, settings: dict = None):
        self.settings = settings or {}
        
        # SSOT 경로 설정
        self.kv_path = _kv_path()
        self.events_path = _events_path()
        self.notes_path = Path(NOTES_PATH)
        self.kv_path.parent.mkdir(parents=True, exist_ok=True)
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        self.notes_path.parent.mkdir(parents=True, exist_ok=True)
        
        memory_config = self.settings.get(get_memory_root(), {})
        self.allowed = set(memory_config.get("allowed_keys", []))
        self.personal_enabled = memory_config.get("personal_enabled", True)
        self.scope = memory_config.get("scope", "local-only")
        
        print(f"[MemoryStore] 초기화 완료 - SSOT: {self.kv_path}")
        print(f"  개인기억 활성화: {self.personal_enabled}")
        print(f"  허용된 키: {list(self.allowed)}")
        print(f"  저장 범위: {self.scope}")
        print(f"  ENTER_HYBRID")
        
        # KV 로드
        self.kv = self._load_kv_from_disk()
    
    def kv_file_path(self) -> str:
        """KV 파일 경로 게터"""
        return str(self.kv_path)
    
    def events_file_path(self):
        """이벤트 파일 경로 게터"""
        return self.events_path
    
    def log_event(self, role: str, text: str):
        """이벤트 로그 기록"""
        try:
            with open(self.events_path, "a", encoding="utf-8") as f:
                event = {
                    "ts": now(),
                    "role": role,
                    "text": text[:500]  # 길이 제한
                }
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        except Exception as e:
            log.error(f"이벤트 로그 실패: {e}")
    
    def _load_kv_from_disk(self) -> dict:
        """KV 파일에서 로드"""
        try:
            if self.kv_path.exists():
                with open(self.kv_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            return {}
        except Exception as e:
            log.error(f"KV 로드 실패: {e}")
            return {}
    
    def remember(self, key: str, value: str, consent: bool) -> bool:
        """개인정보 기억 (동의 기반) - DEPRECATED: verified_save() 사용 권장"""
        
        # 금지 경로 검증
        forbidden_paths = ["user_info.json", "users.json", "profile.json"]
        if any(path in str(key).lower() for path in forbidden_paths):
            print(f"[MemoryStore] FORBIDDEN_PATH 저장 거부: {key}")
            return False
        
        # 동의 확인
        if not consent:
            print(f"[MemoryStore] 동의 없음 - 저장 거부: {key}")
            return False
        
        # 기능 활성화 확인
        if not self.personal_enabled:
            print(f"[MemoryStore] 개인기억 비활성화 - 저장 불가")
            return False
        
        # 허용된 키 확인
        if self.allowed and key not in self.allowed:
            print(f"[MemoryStore] 허용되지 않은 키 - 저장 거부: {key}")
            print(f"  허용된 키: {list(self.allowed)}")
            return False
        
        # 저장 실행
        try:
            self.kv[key] = {
                "value": value,
                "ts": now(),
                "consent": True
            }
            _save_kv(self.kv)
            
            # 이벤트 로그
            self.log_event(get_memory_root(), f"CALL_REMEMBER key={key} value={value}")
            
            print(f"[MemoryStore] 저장 완료: {key} = {value}")
            return True
            
        except Exception as e:
            print(f"[MemoryStore] MEMORY_WRITE_FAIL: {e}")
            return False
    
    def recall(self, key: str) -> Optional[str]:
        """개인정보 조회"""
        try:
            item = self.kv.get(key)
            if item:
                value = item["value"]
                if DEBUG_MEMORY:
                    print(f"[MemoryStore] 조회 성공: {key} = {value}")
                return value
            else:
                if DEBUG_MEMORY:
                    print(f"[MemoryStore] 조회 실패: {key} 없음")
                return None
        except Exception as e:
            print(f"[MemoryStore] 조회 오류: {e}")
            return None
    
    def save_summary(self, title: str, text: str) -> str:
        """요약 파일 저장"""
        try:
            # 파일명 생성 (타임스탬프 + 제목)
            timestamp = int(time.time())
            safe_title = "".join(c for c in title if c.isalnum() or c in "_-")[:30]
            filename = f"{timestamp}_{safe_title}.md"
            filepath = os.path.join(SUM_DIR, filename)
            
            # 메타데이터 포함 저장
            content = f"""# {title}

생성시간: {now()}
범위: {self.scope}

---

{text}

---
*동의 기반 개인기억 시스템에 의해 로컬 저장됨*
"""
            
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            
            # 이벤트 로그
            self.log_event("summary", f"[SUMMARY] {title} -> {filepath}")
            
            print(f"[MemoryStore] 요약 저장 완료: {filepath}")
            return filepath
            
        except Exception as e:
            print(f"[MemoryStore] 요약 저장 실패: {e}")
            return ""
    
    def get_all_facts(self) -> Dict[str, str]:
        """저장된 모든 사실 조회"""
        try:
            facts = {}
            for key, item in self.kv.items():
                if isinstance(item, dict) and "value" in item:
                    facts[key] = item["value"]
            return facts
        except Exception as e:
            print(f"[MemoryStore] 전체 조회 오류: {e}")
            return {}
    
    def delete_fact(self, key: str) -> bool:
        """사실 삭제 (사용자 요청시)"""
        try:
            if key in self.kv:
                del self.kv[key]
                _save_kv(self.kv)
                self.log_event(get_memory_root(), f"[DELETE] {key}")
                print(f"[MemoryStore] 삭제 완료: {key}")
                return True
            else:
                print(f"[MemoryStore] 삭제 실패: {key} 없음")
                return False
        except Exception as e:
            print(f"[MemoryStore] 삭제 오류: {e}")
            return False
    
    def verified_delete(self, key: str) -> Dict[str, Any]:
        """검증된 삭제 (원자적 연산)"""
        try:
            # 삭제 전 상태 확인
            kv_path = self.kv_path
            before_data = _load_kv_from_disk()
            key_existed = key in before_data
            
            if not key_existed:
                return {
                    "ok": True,
                    "path": str(kv_path),
                    "key_existed": False,
                    "verification": "pass"
                }
            
            # 원자적 삭제 실행
            updated_kv = before_data.copy()
            del updated_kv[key]
            
            # 원자적 파일 쓰기
            _atomic_write_json(kv_path, updated_kv)
            
            # 메모리 상태 업데이트
            self.kv = updated_kv
            
            # 삭제 후 검증
            after_data = _load_kv_from_disk()
            verification_ok = key not in after_data
            
            # 검증 로그
            self.log_event("verified_delete", f"CALL_VERIFIED_DELETE key={key} existed={key_existed} ok={verification_ok}")
            
            return {
                "ok": verification_ok,
                "path": str(kv_path),
                "key_existed": key_existed,
                "verification": "pass" if verification_ok else "fail"
            }
            
        except Exception as e:
            self.log_event("failure", f"VERIFIED_DELETE_FAIL key={key}: {e}")
            return {
                "ok": False,
                "path": str(self.kv_path),
                "key_existed": False,
                "verification": "error",
                "error": str(e)
            }
    
    def get_recent_events(self, limit: int = 10) -> list:
        """최근 이벤트 조회"""
        try:
            events = []
            if os.path.exists(EV_PATH):
                with open(EV_PATH, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                    for line in lines[-limit:]:
                        if line.strip():
                            events.append(json.loads(line))
            return events
        except Exception as e:
            print(f"[MemoryStore] 이벤트 조회 오류: {e}")
            return []
    
    def verified_save(self, key: str, value: str) -> Dict[str, Any]:
        """
        검증된 저장: 원자적 저장 + 디스크 재확인
        
        Args:
            key: 저장할 키
            value: 저장할 값
            
        Returns:
            Dict: 저장 결과 및 검증 정보
        """
        # 저장 전 상태 스냅샷
        before = self._load_kv_from_disk()
        
        # 원자적 저장
        current_kv = before.copy()
        current_kv[key] = {
            "value": value,
            "ts": now(),
            "consent": True
        }
        
        try:
            # 원자적 쓰기
            _atomic_write_text(self.kv_path, json.dumps(current_kv, ensure_ascii=False, indent=2))
            
            # 저장 후 상태 재확인
            after = self._load_kv_from_disk()
            
            # 검증: 키가 존재하고 값이 일치하는지 확인
            verification_ok = (
                key in after and 
                str(after[key].get("value", "")) == str(value)
            )
            
            # 로깅
            self.log_event("verified_save", f"CALL_VERIFIED_SAVE key={key} ok={verification_ok}")
            
            # 메모리 상태도 갱신
            self.kv = after
            
            return {
                "ok": verification_ok,
                "path": str(self.kv_path),
                "before_has_key": key in before,
                "after_value": after.get(key, {}).get("value") if key in after else None,
                "verification": "pass" if verification_ok else "fail"
            }
        except Exception as e:
            self.log_event("failure", f"VERIFIED_SAVE_FAIL key={key}: {e}")
            return {
                "ok": False,
                "path": str(self.kv_path),
                "before_has_key": key in before,
                "after_value": None,
                "verification": "error",
                "error": str(e)
            }
    
    def save_summary_text(self, title: str, text: str) -> str:
        """
        요약 텍스트 저장 (save_summary의 간소화 버전)
        
        Returns:
            str: 저장된 파일 경로
        """
        return self.save_summary(title, text)
    
    def read_last_events(self, limit: int = 60) -> str:
        """
        최근 이벤트들을 문자열로 읽어서 반환
        
        Args:
            limit: 읽을 이벤트 수
            
        Returns:
            str: 이벤트 로그 텍스트
        """
        try:
            events = self.get_recent_events(limit)
            if not events:
                return "이벤트 로그가 비어있습니다."
            
            lines = []
            for event in events:
                ts = event.get("ts", "")
                role = event.get("role", "")
                text = event.get("text", "")
                lines.append(f"[{ts}] {role}: {text}")
            
            return "\n".join(lines)
            
        except Exception as e:
            return f"이벤트 로그 읽기 실패: {e}"

    def get_stats(self) -> Dict[str, Any]:
        """저장소 통계"""
        try:
            facts_count = len(self.kv)
            events_count = 0
            summaries_count = 0
            
            # 이벤트 수 계산 (패치 4: EV_PATH 버그 픽스)
            events_path = self.events_file_path()
            if events_path.exists():
                with open(events_path, "r", encoding="utf-8") as f:
                    events_count = sum(1 for _ in f)
            
            # 요약 파일 수 계산
            if os.path.exists(SUM_DIR):
                summaries_count = len([f for f in os.listdir(SUM_DIR) if f.endswith('.md')])
            
            return {
                "personal_enabled": self.personal_enabled,
                "scope": self.scope,
                "facts_stored": facts_count,
                "events_logged": events_count,
                "summaries_saved": summaries_count,
                "allowed_keys": list(self.allowed),
                "kv_file": str(self.kv_path),
                "events_file": str(self.events_path),
                "summaries_dir": SUM_DIR
            }
            
        except Exception as e:
            print(f"[MemoryStore] 통계 계산 오류: {e}")
            return {"error": str(e)}
    
    def topk_facts(self, limit: int = 8, priority_keys: List[str] = None) -> List[tuple]:
        """우선순위 기반 상위 K개 사실 조회"""
        try:
            # 우선순위 키 (사용자 정보 우선)
            if priority_keys is None:
                priority_keys = ["user.name", "user.hometown", "user.hobby", "user.son.name", "user.son.hobby", "user.joint_activities", "user.son.joint_activities"]
            
            facts = []
            
            # 우선순위 키 먼저 추가
            for key in priority_keys:
                if key in self.kv:
                    facts.append((key, self.kv[key].get("value", "")))
                    if len(facts) >= limit:
                        break
            
            # 나머지 키 추가 (우선순위 키가 아닌 것들)
            if len(facts) < limit:
                for key, item in self.kv.items():
                    if key not in priority_keys and len(facts) < limit:
                        facts.append((key, item.get("value", "")))
            
            return facts[:limit]
        except Exception as e:
            log.error(f"topk_facts 조회 오류: {e}")
            return []
    
    def recent_events(self, n: int = 20, include: List[str] = None) -> List[Dict[str, Any]]:
        """최근 이벤트 조회 (필터링 지원)"""
        try:
            if include is None:
                include = ["save", "confirm", "summary"]
            
            events = []
            if self.events_path.exists():
                with open(self.events_path, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                    for line in lines[-n*2:]:  # 필터링을 고려해 2배수로 읽기
                        if line.strip():
                            try:
                                event = json.loads(line)
                                # 필터링
                                event_type = event.get("role", "")
                                if any(keyword in event_type for keyword in include):
                                    events.append({
                                        "t": event.get("ts", "")[:19],  # 간소화
                                        "k": event_type,
                                        "v": event.get("text", "")[:50]  # 짧게
                                    })
                                    if len(events) >= n:
                                        break
                            except json.JSONDecodeError:
                                continue
            
            return events[-n:]  # 최신 n개
        except Exception as e:
            log.error(f"recent_events 조회 오류: {e}")
            return []
    
    def save_kv(self, data: dict):
        """KV 데이터 저장 (SSOT)"""
        try:
            _atomic_write_json(self.kv_path, data)
        except Exception as e:
            log.error(f"KV 저장 실패: {e}")
    
    def append_event(self, ev: dict):
        """이벤트 추가 (SSOT)"""
        try:
            with open(self.events_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        except Exception as e:
            log.error(f"이벤트 추가 실패: {e}")
    
    def append_note(self, note: dict):
        """노트 추가 (SSOT)"""
        try:
            with open(self.notes_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(note, ensure_ascii=False) + "\n")
        except Exception as e:
            log.error(f"노트 추가 실패: {e}")

# 테스트 함수
def test_memory_store():
    """메모리 저장소 테스트"""
    print("=== 메모리 저장소 테스트 ===")
    
    # 테스트 설정
    test_settings = {
        get_memory_root(): {
            "personal_enabled": True,
            "allowed_keys": ["user.name", "user.son.name", "test.key"],
            "scope": "local-only"
        }
    }
    
    store = MemoryStore(test_settings)
    
    # 1. 동의 기반 저장 테스트
    print("\n1. 동의 기반 저장 테스트")
    result1 = store.remember("user.name", "김철수", consent=True)
    print(f"결과: {result1}")
    
    # 2. 동의 없는 저장 테스트
    print("\n2. 동의 없는 저장 테스트")
    result2 = store.remember("user.age", "30", consent=False)
    print(f"결과: {result2}")
    
    # 3. 조회 테스트
    print("\n3. 조회 테스트")
    name = store.recall("user.name")
    print(f"조회된 이름: {name}")
    
    # 4. 요약 저장 테스트
    print("\n4. 요약 저장 테스트")
    summary_path = store.save_summary("테스트_요약", "이것은 테스트 요약입니다.")
    print(f"요약 파일: {summary_path}")
    
    # 5. 통계 확인
    print("\n5. 통계 확인")
    stats = store.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")

if __name__ == "__main__":
    test_memory_store()