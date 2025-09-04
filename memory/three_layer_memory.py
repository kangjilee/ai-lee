# memory/three_layer_memory.py
"""
3-Layer 메모리 시스템: Episodic -> Semantic -> Rolling Summary
"""
import json
import time
import math
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from .normalize import normalize_value, get_sensitivity, categorize_preference, extract_entity_from_key

# 설정
DECAY_HALFLIFE_DAYS = 30  # 30일 반감기
PROMOTION_THRESHOLD = 0.5  # 승격 임계치
TOP_K_LIMIT = 3  # 카테고리별 상위 K개 유지

class ThreeLayerMemory:
    def __init__(self, events_path: str, kv_path: str):
        self.events_path = Path(events_path)
        self.kv_path = Path(kv_path)
        
        # 디렉토리 생성
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        self.kv_path.parent.mkdir(parents=True, exist_ok=True)
        
        # KV 로드
        self.kv = self._load_kv()
        
    def _load_kv(self) -> dict:
        """KV 파일 로드"""
        try:
            if self.kv_path.exists():
                with open(self.kv_path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {
            "profile": {},
            "preferences": {},
            "routines": {},
            "facts_top": [],
            "summary": ""
        }
    
    def _save_kv(self):
        """KV 파일 저장"""
        with open(self.kv_path, "w", encoding="utf-8") as f:
            json.dump(self.kv, f, ensure_ascii=False, indent=2)
    
    def _now_epoch(self) -> float:
        """현재 epoch 시간"""
        return time.time()
    
    def _days_ago(self, ts: float) -> float:
        """며칠 전인지 계산"""
        return (self._now_epoch() - ts) / 86400.0
    
    def record_event(self, entity: str, kind: str, value: str, 
                    confidence: float = 1.0, source: str = "user", text: str = "") -> bool:
        """
        Episodic 이벤트 기록 (3-Layer 스키마)
        
        Args:
            entity: 누구에 관한 것인가 (user, user.son 등)
            kind: preference|activity|location|note|delete|save  
            value: 관측 값
            confidence: 신뢰도 (0~1)
            source: user|system|inferred
            text: 자연어 설명 (선택)
        """
        try:
            # 정규화
            norm_value, category = normalize_value(value, f"{entity}.{kind}")
            sensitivity = get_sensitivity(f"{entity}.{kind}", value)
            
            # 이벤트 구성
            event = {
                "ts": self._now_epoch(),
                "entity": entity,
                "kind": kind,
                "value": value,
                "norm": norm_value,
                "source": source,
                "conf": confidence,
                "text": text or f"{entity} {kind}: {value}",
                "meta": {
                    "sensitivity": sensitivity,
                    "category": category,
                    "agent": "AI-LEE/0.1"
                }
            }
            
            # Episodic 저장
            with open(self.events_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
            
            # 승격 처리
            self._try_promote(entity, kind, norm_value, confidence, category)
            
            return True
        except Exception as e:
            print(f"[3LayerMemory] 이벤트 기록 실패: {e}")
            return False
    
    def _try_promote(self, entity: str, kind: str, norm_value: str, 
                    confidence: float, category: str = None):
        """승격 처리"""
        try:
            # salience 점수 계산
            salience = self._calculate_salience(entity, kind, norm_value, confidence)
            
            if salience >= PROMOTION_THRESHOLD:
                if kind == "preference" and category:
                    self._promote_preference(entity, category, norm_value, salience)
                elif kind in ["activity", "location"]:
                    self._promote_routine(entity, kind, norm_value, salience)
                else:
                    self._promote_fact(f"{entity}.{kind}", norm_value, salience)
                
                # KV 저장
                self._save_kv()
        except Exception as e:
            print(f"[3LayerMemory] 승격 처리 실패: {e}")
    
    def _calculate_salience(self, entity: str, kind: str, norm_value: str, 
                           confidence: float) -> float:
        """salience 점수 계산"""
        try:
            # 최근성 점수 (지수 감쇠)
            recency_score = 1.0  # 현재 이벤트는 1.0
            
            # 빈도 점수 (같은 norm_value 반복도)
            frequency_score = self._get_frequency_score(entity, kind, norm_value)
            
            # 출처 가중치
            source_weight = 1.0  # 기본값
            
            # 최종 점수
            salience = recency_score * confidence * source_weight * frequency_score
            
            return salience
        except Exception:
            return confidence
    
    def _get_frequency_score(self, entity: str, kind: str, norm_value: str) -> float:
        """빈도 점수 계산 (최근 이벤트들을 읽어서 같은 값의 빈도 계산)"""
        try:
            count = 0
            if self.events_path.exists():
                with open(self.events_path, "r", encoding="utf-8") as f:
                    # 최근 100개만 체크 (성능 최적화)
                    lines = f.readlines()[-100:]
                    for line in lines:
                        if line.strip():
                            event = json.loads(line)
                            if (event.get("entity") == entity and
                                event.get("kind") == kind and
                                event.get("norm") == norm_value):
                                count += 1
            
            # 빈도 점수 (로그 스케일)
            return 1.0 + math.log(1 + count) * 0.3
        except Exception:
            return 1.0
    
    def _promote_preference(self, entity: str, category: str, norm_value: str, salience: float):
        """선호도 승격"""
        prefs = self.kv.setdefault("preferences", {})
        
        # 카테고리별 점수 업데이트
        category_key = f"{entity}/{category}"
        current_score = prefs.get(category_key, 0.0)
        new_score = min(1.0, current_score + salience * 0.2)  # 점진적 증가
        prefs[category_key] = new_score
        
        # Top-K 유지 (카테고리별)
        self._maintain_topk(prefs, f"{entity}/")
        
        print(f"[3LayerMemory] 선호도 승격: {category_key} = {new_score:.2f}")
    
    def _promote_routine(self, entity: str, kind: str, norm_value: str, salience: float):
        """루틴 승격"""
        routines = self.kv.setdefault("routines", {})
        entity_routines = routines.setdefault(entity, [])
        
        # 중복 제거하고 추가
        routine_text = f"{norm_value}(빈도:{salience:.1f})"
        entity_routines = [r for r in entity_routines if not r.startswith(norm_value)]
        entity_routines.append(routine_text)
        
        # 최대 5개 유지
        routines[entity] = entity_routines[-5:]
        
        print(f"[3LayerMemory] 루틴 승격: {entity} += {routine_text}")
    
    def _promote_fact(self, key: str, norm_value: str, salience: float):
        """사실 승격 (facts_top 리스트에 추가)"""
        facts_top = self.kv.setdefault("facts_top", [])
        
        # 중복 제거
        facts_top = [f for f in facts_top if not f.startswith(f"{key} =")]
        
        # 새 사실 추가
        fact_text = f"{key} = {norm_value} (신뢰도:{salience:.1f})"
        facts_top.append(fact_text)
        
        # 최대 10개 유지
        self.kv["facts_top"] = facts_top[-10:]
        
        print(f"[3LayerMemory] 사실 승격: {fact_text}")
    
    def _maintain_topk(self, prefs: dict, prefix: str):
        """카테고리별 Top-K 유지"""
        # 해당 entity의 선호도들만 추출
        entity_prefs = {k: v for k, v in prefs.items() if k.startswith(prefix)}
        
        if len(entity_prefs) > TOP_K_LIMIT:
            # 점수순 정렬하여 상위 K개만 남기기
            sorted_prefs = sorted(entity_prefs.items(), key=lambda x: x[1], reverse=True)
            
            # 하위 항목들 제거
            for key, _ in sorted_prefs[TOP_K_LIMIT:]:
                del prefs[key]
    
    def update_rolling_summary(self, new_content: str, max_length: int = 600):
        """Rolling Summary 업데이트"""
        try:
            # 기존 요약과 병합
            current_summary = self.kv.get("summary", "")
            
            if current_summary:
                # 기존 요약을 압축하고 새 내용 추가
                combined = f"{current_summary[:300]}...\n\n최근: {new_content}"
            else:
                combined = new_content
            
            # 길이 제한
            if len(combined) > max_length:
                combined = combined[:max_length] + "..."
            
            self.kv["summary"] = combined
            self._save_kv()
            
            print(f"[3LayerMemory] 롤링 요약 업데이트: {len(combined)}자")
        except Exception as e:
            print(f"[3LayerMemory] 롤링 요약 실패: {e}")
    
    def get_context(self, token_limit: int = 600) -> str:
        """3-Layer 통합 컨텍스트 생성"""
        try:
            blocks = []
            
            # [SUMMARY]
            summary = self.kv.get("summary", "")
            if summary:
                blocks.append(f"[SUMMARY]\n{summary}")
            
            # [PROFILE] - 기본 정보
            profile = self.kv.get("profile", {})
            if profile:
                profile_text = json.dumps(profile, ensure_ascii=False)
                blocks.append(f"[PROFILE]\n{profile_text}")
            
            # [PREFERENCES] - 상위 선호도들
            prefs = self.kv.get("preferences", {})
            if prefs:
                pref_lines = []
                for key, score in sorted(prefs.items(), key=lambda x: x[1], reverse=True):
                    pref_lines.append(f"- {key}: {score:.2f}")
                blocks.append("[PREFERENCES]\n" + "\n".join(pref_lines[:8]))
            
            # [FACTS] - 상위 사실들
            facts_top = self.kv.get("facts_top", [])
            if facts_top:
                blocks.append("[FACTS]\n" + "\n".join(f"- {f}" for f in facts_top[-8:]))
            
            # [ROUTINES] - 루틴들
            routines = self.kv.get("routines", {})
            if routines:
                routine_lines = []
                for entity, entity_routines in routines.items():
                    routine_lines.append(f"{entity}: {', '.join(entity_routines)}")
                blocks.append("[ROUTINES]\n" + "\n".join(routine_lines))
            
            context = "\n\n".join(blocks)
            
            # 토큰 제한 적용
            if len(context) > token_limit * 4:
                # 우선순위: SUMMARY > PROFILE > FACTS > PREFERENCES > ROUTINES
                context = "\n\n".join(blocks[:3])  # 상위 3개 블록만
            
            return context
        except Exception as e:
            print(f"[3LayerMemory] 컨텍스트 생성 실패: {e}")
            return ""
    
    def decay_scores(self):
        """점수 감쇠 (주기적 호출)"""
        try:
            # 선호도 감쇠
            prefs = self.kv.get("preferences", {})
            for key in list(prefs.keys()):
                current_score = prefs[key]
                # 간단한 선형 감쇠 (실제로는 더 복잡한 로직 필요)
                prefs[key] = max(0.0, current_score - 0.01)
                
                # 0에 가까우면 제거
                if prefs[key] < 0.05:
                    del prefs[key]
            
            self._save_kv()
            print(f"[3LayerMemory] 점수 감쇠 완료: {len(prefs)}개 항목")
        except Exception as e:
            print(f"[3LayerMemory] 점수 감쇠 실패: {e}")
    
    def search_episodes(self, entity: str = None, kind: str = None, 
                       days: int = 30, limit: int = 10) -> List[dict]:
        """Episodic 검색 (Evidence 용)"""
        try:
            cutoff_ts = self._now_epoch() - (days * 86400)
            results = []
            
            if self.events_path.exists():
                with open(self.events_path, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            event = json.loads(line)
                            
                            # 필터링 (timestamp 타입 안전)
                            ts = event.get("ts", 0)
                            if isinstance(ts, str):
                                continue  # 문자열 timestamp는 스킵 (기존 레거시)
                            if ts < cutoff_ts:
                                continue
                            if entity and event.get("entity") != entity:
                                continue
                            if kind and event.get("kind") != kind:
                                continue
                            
                            results.append(event)
                            
                            if len(results) >= limit:
                                break
            
            # 최신순 정렬 (타입 안전)
            results.sort(key=lambda x: x.get("ts", 0) if isinstance(x.get("ts", 0), (int, float)) else 0, reverse=True)
            return results[:limit]
        except Exception as e:
            print(f"[3LayerMemory] 에피소드 검색 실패: {e}")
            return []

# 테스트
if __name__ == "__main__":
    mem = ThreeLayerMemory("memory/events.jsonl", "memory/kv.json")
    
    # 테스트 이벤트들
    mem.record_event("user", "preference", "Helldivers 2", 0.9, "user", "사용자가 헬다이버2 좋아한다고 함")
    mem.record_event("user.son", "preference", "Helldivers 2", 0.8, "user", "아들도 헬다이버2 좋아함")
    mem.record_event("user", "activity", "PC방 방문", 0.7, "inferred", "주말에 PC방 간다고 함")
    
    # 여러 번 반복으로 빈도 증가
    mem.record_event("user", "preference", "Helldivers 2", 0.9)
    mem.record_event("user", "preference", "Helldivers 2", 0.95)
    
    # 컨텍스트 확인
    print("=== 3-Layer 컨텍스트 ===")
    context = mem.get_context()
    print(context)
    
    # 검색 테스트
    print("\n=== 에피소드 검색 ===")
    episodes = mem.search_episodes(entity="user", kind="preference")
    for ep in episodes:
        print(f"- {ep['text']} (신뢰도: {ep['conf']})")