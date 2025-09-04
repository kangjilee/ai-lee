#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
통합 메모리 관리자 (Unified Memory Manager)
- 중복 저장 방지
- 체계적 요약 관리
- 일관된 저장소 통합
"""

import os
import json
import time
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

class UnifiedMemoryManager:
    """통합 메모리 관리자"""
    
    def __init__(self, base_dir: str = "memory"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)
        
        # 통합 저장 파일들
        self.kv_file = self.base_dir / "unified_kv.json"
        self.events_file = self.base_dir / "unified_events.jsonl"
        self.summaries_dir = self.base_dir / "summaries"
        self.summaries_dir.mkdir(exist_ok=True)
        
        # 메모리 캐시
        self.kv_cache = {}
        self.last_summary_time = 0
        self.summary_cooldown = 300  # 5분 쿨다운
        
        # 초기화
        self._load_kv_cache()
        
        print(f"[UnifiedMemory] 초기화 완료")
        print(f"  KV 파일: {self.kv_file}")
        print(f"  이벤트 파일: {self.events_file}")
        print(f"  요약 디렉토리: {self.summaries_dir}")
    
    def _load_kv_cache(self):
        """KV 캐시 로드"""
        try:
            if self.kv_file.exists():
                with open(self.kv_file, 'r', encoding='utf-8') as f:
                    self.kv_cache = json.load(f)
                print(f"[UnifiedMemory] KV 캐시 로드됨: {len(self.kv_cache)}개 항목")
        except Exception as e:
            print(f"[UnifiedMemory] KV 캐시 로드 실패: {e}")
            self.kv_cache = {}
    
    def _save_kv_cache(self):
        """KV 캐시 저장 (중복 방지)"""
        try:
            with open(self.kv_file, 'w', encoding='utf-8') as f:
                json.dump(self.kv_cache, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[UnifiedMemory] KV 저장 실패: {e}")
    
    def _log_event(self, event_type: str, data: Dict[str, Any]):
        """이벤트 로그 (중복 방지)"""
        try:
            event = {
                "ts": datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "type": event_type,
                "data": data
            }
            
            with open(self.events_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
                
        except Exception as e:
            print(f"[UnifiedMemory] 이벤트 로그 실패: {e}")
    
    def set_kv(self, key: str, value: str, consent: bool = True) -> bool:
        """KV 저장 (중복 및 불일치 방지)"""
        try:
            # 기존 값과 동일한지 확인
            current_item = self.kv_cache.get(key)
            if current_item and current_item.get("value") == value:
                print(f"[UnifiedMemory] 동일한 값 - 저장 스킵: {key} = {value}")
                return True
            
            # 새 값 저장
            self.kv_cache[key] = {
                "value": value,
                "ts": datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "consent": consent
            }
            
            # 파일 저장
            self._save_kv_cache()
            
            # 이벤트 로그
            self._log_event("kv_set", {
                "key": key,
                "value": value,
                "previous": current_item.get("value") if current_item else None
            })
            
            print(f"[UnifiedMemory] KV 저장 완료: {key} = {value}")
            return True
            
        except Exception as e:
            print(f"[UnifiedMemory] KV 저장 실패: {e}")
            return False
    
    def get_kv(self, key: str) -> Optional[str]:
        """KV 조회"""
        try:
            item = self.kv_cache.get(key)
            if item:
                value = item["value"]
                print(f"[UnifiedMemory] KV 조회 성공: {key} = {value}")
                return value
            else:
                print(f"[UnifiedMemory] KV 조회 실패: {key} 없음")
                return None
                
        except Exception as e:
            print(f"[UnifiedMemory] KV 조회 오류: {e}")
            return None
    
    def get_all_kv(self) -> Dict[str, str]:
        """모든 KV 조회"""
        try:
            result = {}
            for key, item in self.kv_cache.items():
                if isinstance(item, dict) and "value" in item:
                    result[key] = item["value"]
            return result
        except Exception as e:
            print(f"[UnifiedMemory] 전체 KV 조회 오류: {e}")
            return {}
    
    def create_summary(self, title: str, content: str, force: bool = False) -> Optional[str]:
        """요약 생성 (중복 방지 로직)"""
        try:
            current_time = time.time()
            
            # 쿨다운 체크 (강제가 아닌 경우)
            if not force and (current_time - self.last_summary_time) < self.summary_cooldown:
                remaining = int(self.summary_cooldown - (current_time - self.last_summary_time))
                print(f"[UnifiedMemory] 요약 쿨다운 {remaining}초 남음 - 생성 스킵")
                return None
            
            # 파일명 생성 (타임스탬프 + 제목)
            timestamp = int(current_time)
            safe_title = "".join(c for c in title if c.isalnum() or c in "_-")[:20]
            filename = f"{timestamp}_{safe_title}.md"
            filepath = self.summaries_dir / filename
            
            # 중복 파일 확인
            if filepath.exists() and not force:
                print(f"[UnifiedMemory] 요약 파일 이미 존재 - 생성 스킵: {filename}")
                return str(filepath)
            
            # 요약 내용 생성
            summary_content = f"""# {title}
            
생성시간: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
타입: 통합 메모리 요약
길이: {len(content)}자

---

{content}

---
*통합 메모리 관리자에 의해 생성됨*
"""
            
            # 파일 저장
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(summary_content)
            
            # 쿨다운 업데이트
            self.last_summary_time = current_time
            
            # 이벤트 로그
            self._log_event("summary_created", {
                "title": title,
                "filename": filename,
                "size": len(content)
            })
            
            print(f"[UnifiedMemory] 요약 생성 완료: {filepath}")
            return str(filepath)
            
        except Exception as e:
            print(f"[UnifiedMemory] 요약 생성 실패: {e}")
            return None
    
    def get_recent_summaries(self, limit: int = 3) -> List[Dict[str, Any]]:
        """최근 요약 조회"""
        try:
            summary_files = sorted(
                self.summaries_dir.glob("*.md"),
                key=lambda x: x.stat().st_mtime,
                reverse=True
            )[:limit]
            
            summaries = []
            for file_path in summary_files:
                try:
                    content = file_path.read_text(encoding='utf-8')
                    summaries.append({
                        "filename": file_path.name,
                        "path": str(file_path),
                        "content": content[:300] + "..." if len(content) > 300 else content,
                        "mtime": file_path.stat().st_mtime
                    })
                except Exception:
                    continue
            
            return summaries
            
        except Exception as e:
            print(f"[UnifiedMemory] 최근 요약 조회 실패: {e}")
            return []
    
    def get_recent_events(self, limit: int = 10) -> List[Dict[str, Any]]:
        """최근 이벤트 조회"""
        try:
            if not self.events_file.exists():
                return []
            
            events = []
            with open(self.events_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                for line in lines[-limit:]:
                    if line.strip():
                        try:
                            event = json.loads(line)
                            events.append(event)
                        except:
                            continue
            
            return events
            
        except Exception as e:
            print(f"[UnifiedMemory] 최근 이벤트 조회 실패: {e}")
            return []
    
    def cleanup_old_data(self, days: int = 30):
        """오래된 데이터 정리"""
        try:
            cutoff_time = time.time() - (days * 86400)
            
            # 오래된 요약 파일 삭제
            deleted_count = 0
            for file_path in self.summaries_dir.glob("*.md"):
                if file_path.stat().st_mtime < cutoff_time:
                    file_path.unlink()
                    deleted_count += 1
            
            if deleted_count > 0:
                print(f"[UnifiedMemory] 오래된 요약 파일 {deleted_count}개 삭제")
                
            # 이벤트 로그 정리 (파일 크기가 큰 경우)
            if self.events_file.exists() and self.events_file.stat().st_size > 1024*1024:  # 1MB
                self._rotate_events_log()
                
        except Exception as e:
            print(f"[UnifiedMemory] 데이터 정리 실패: {e}")
    
    def _rotate_events_log(self):
        """이벤트 로그 로테이션"""
        try:
            # 기존 로그를 백업하고 새로 시작
            backup_file = self.events_file.with_suffix('.jsonl.backup')
            if self.events_file.exists():
                self.events_file.rename(backup_file)
            
            print(f"[UnifiedMemory] 이벤트 로그 로테이션 완료")
            
        except Exception as e:
            print(f"[UnifiedMemory] 이벤트 로그 로테이션 실패: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """통계 정보"""
        try:
            # KV 통계
            kv_count = len(self.kv_cache)
            
            # 요약 파일 통계
            summary_files = list(self.summaries_dir.glob("*.md"))
            summary_count = len(summary_files)
            
            # 이벤트 통계
            event_count = 0
            if self.events_file.exists():
                with open(self.events_file, 'r') as f:
                    event_count = sum(1 for _ in f)
            
            return {
                "kv_pairs": kv_count,
                "summary_files": summary_count,
                "event_logs": event_count,
                "kv_file": str(self.kv_file),
                "events_file": str(self.events_file),
                "summaries_dir": str(self.summaries_dir),
                "summary_cooldown": self.summary_cooldown,
                "last_summary_time": self.last_summary_time
            }
            
        except Exception as e:
            print(f"[UnifiedMemory] 통계 생성 실패: {e}")
            return {"error": str(e)}

# 전역 인스턴스
unified_memory = UnifiedMemoryManager()

# 편의 함수들
def set_unified_kv(key: str, value: str, consent: bool = True) -> bool:
    return unified_memory.set_kv(key, value, consent)

def get_unified_kv(key: str) -> Optional[str]:
    return unified_memory.get_kv(key)

def create_unified_summary(title: str, content: str, force: bool = False) -> Optional[str]:
    return unified_memory.create_summary(title, content, force)

def get_unified_stats() -> Dict[str, Any]:
    return unified_memory.get_stats()

# 테스트 함수
def test_unified_memory():
    """통합 메모리 관리자 테스트"""
    print("=== 통합 메모리 관리자 테스트 ===")
    
    # KV 테스트
    print("\n1. KV 저장/조회 테스트")
    unified_memory.set_kv("test.name", "테스트유저")
    result = unified_memory.get_kv("test.name")
    print(f"저장 후 조회: {result}")
    
    # 중복 저장 방지 테스트
    print("\n2. 중복 저장 방지 테스트")
    unified_memory.set_kv("test.name", "테스트유저")  # 동일한 값
    
    # 요약 생성 테스트
    print("\n3. 요약 생성 테스트")
    summary_path = unified_memory.create_summary("테스트요약", "이것은 테스트 요약입니다.")
    print(f"요약 생성: {summary_path}")
    
    # 중복 요약 방지 테스트
    print("\n4. 중복 요약 방지 테스트 (쿨다운)")
    summary_path2 = unified_memory.create_summary("테스트요약2", "또 다른 테스트")
    print(f"쿨다운 중 요약: {summary_path2}")
    
    # 통계
    print("\n5. 통계")
    stats = unified_memory.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")

if __name__ == "__main__":
    test_unified_memory()