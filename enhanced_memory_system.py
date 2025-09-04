# enhanced_memory_system.py
"""
향상된 3-Layer 메모리 시스템 - 메인 인터페이스
기존 memory_store.py와 호환성 유지하면서 3-Layer 기능 추가
"""

import json
import time
import os
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from memory.memory_store import MemoryStore
from memory.normalize import normalize_value, get_sensitivity, extract_entity_from_key

# 3-Layer Memory 방어적 import
try:
    from memory.three_layer_memory import ThreeLayerMemory  
except Exception as e:
    logging.warning(f"[EnhancedMemory] three_layer fallback: {e}")
    class ThreeLayerMemory:
        def __init__(self, events_path, kv_path): 
            self.kv = {"profile": {}, "preferences": {}, "routines": {}, "facts_top": [], "summary": ""}
        def record_event(self, **kwargs): pass
        def get_context(self, token_limit=600): return ""
        def decay_scores(self): pass
        def update_rolling_summary(self, *args, **kwargs): pass
        def search_episodes(self, **kwargs): return []

# Vector Search 방어적 import
try:
    from memory.vector_search import VectorMemorySearch
except Exception as e:
    logging.warning(f"[EnhancedMemory] vector disabled: {e}")
    VectorMemorySearch = None

# 로깅 설정
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("EnhancedMemory")

class EnhancedMemorySystem:
    """3-Layer 메모리 시스템 + 벡터 검색 통합"""
    
    def __init__(self, settings: dict = None):
        self.settings = settings or {}
        
        # 기존 MemoryStore (호환성)
        self.store = MemoryStore(settings)
        
        # 3-Layer 메모리
        self.three_layer = ThreeLayerMemory(
            str(self.store.events_path),
            str(self.store.kv_path)
        )
        
        # 벡터 검색 (선택적)
        self.vector_search = None
        vector_enabled = os.getenv("ENABLE_VECTOR_SEARCH", "false").lower() in {"1", "true", "yes", "on"}
        if vector_enabled and VectorMemorySearch:
            try:
                self.vector_search = VectorMemorySearch()
                log.info("벡터 검색 활성화")
            except Exception as e:
                log.error(f"벡터 검색 초기화 실패: {e}")
        
        # 통계 
        self.turn_count = 0
        log.info("3-Layer 메모리 시스템 초기화 완료")
    
    # =============================================================================
    # 기존 인터페이스 호환성 (memory_store.py 래핑)
    # =============================================================================
    
    def remember(self, key: str, value: str, consent: bool = True) -> bool:
        """기존 remember 인터페이스 + 3-Layer 업그레이드"""
        # 기존 저장 로직
        success = self.store.remember(key, value, consent)
        
        if success:
            # 3-Layer 이벤트 기록
            entity = extract_entity_from_key(key)
            kind = self._infer_kind_from_key(key)
            
            self.three_layer.record_event(
                entity=entity,
                kind=kind, 
                value=value,
                confidence=0.9,
                source="user",
                text=f"사용자 입력: {key}={value}"
            )
            
            # 벡터 인덱싱
            if self.vector_search:
                event = {
                    "ts": time.time(),
                    "entity": entity,
                    "kind": kind,
                    "text": f"{key}: {value}",
                    "conf": 0.9,
                    "source": "user"
                }
                self.vector_search.index_event(event)
        
        return success
    
    def recall(self, key: str) -> Optional[str]:
        """기존 recall 인터페이스"""
        return self.store.recall(key)
    
    def verified_save(self, key: str, value: str) -> Dict[str, Any]:
        """기존 verified_save + 3-Layer"""
        result = self.store.verified_save(key, value)
        
        if result.get("ok"):
            # 3-Layer 기록
            entity = extract_entity_from_key(key)
            kind = self._infer_kind_from_key(key)
            
            self.three_layer.record_event(
                entity=entity,
                kind=kind,
                value=value,
                confidence=0.95,
                source="system",
                text=f"시스템 저장: {key}={value}"
            )
            
            # 벡터 인덱싱
            if self.vector_search:
                event = {
                    "ts": time.time(),
                    "entity": entity, 
                    "kind": kind,
                    "text": f"확인 저장: {key}={value}",
                    "conf": 0.95,
                    "source": "system"
                }
                self.vector_search.index_event(event)
        
        return result
    
    def verified_delete(self, key: str) -> Dict[str, Any]:
        """기존 verified_delete + 3-Layer (삭제 전 값 Evidence 포함)"""
        # 삭제 전 값 읽기 (Evidence용)
        old_value = self.recall(key)
        
        result = self.store.verified_delete(key)
        
        if result.get("ok"):
            # 삭제 이벤트 기록 (삭제된 값 포함)
            entity = extract_entity_from_key(key)
            delete_text = f"삭제: {key}={old_value}" if old_value else f"삭제: {key}"
            
            self.three_layer.record_event(
                entity=entity,
                kind="delete",
                value=old_value or key,
                confidence=1.0,
                source="system",
                text=delete_text
            )
        
        return result
    
    def get_all_facts(self) -> Dict[str, str]:
        """기존 get_all_facts"""
        return self.store.get_all_facts()
    
    def get_stats(self) -> Dict[str, Any]:
        """통합 통계"""
        base_stats = self.store.get_stats()
        
        # 벡터 검색 통계 추가
        if self.vector_search:
            vector_stats = self.vector_search.get_stats()
            base_stats["vector_search"] = vector_stats
        
        # 3-Layer 통계 추가
        base_stats["three_layer"] = {
            "turn_count": self.turn_count,
            "kv_keys": len(self.three_layer.kv),
            "preferences": len(self.three_layer.kv.get("preferences", {})),
            "facts_top": len(self.three_layer.kv.get("facts_top", []))
        }
        
        return base_stats
    
    # =============================================================================
    # 3-Layer 새 기능들  
    # =============================================================================
    
    def auto_extract_and_save(self, text: str, confidence: float = 0.8) -> List[Dict[str, Any]]:
        """자동 정보 추출 및 저장 (지능형)"""
        extracted = []
        
        # 간단한 패턴 매칭 (실제로는 LLM이 할 일)
        patterns = [
            (r"아들.*?([가-힣]{2,4}).*?좋아", "user.son.hobby"),
            (r"고향.*?([가-힣]{2,10})", "user.hometown"),  
            (r"이름.*?([가-힣]{2,4})", "user.name"),
            (r"([가-힣]{2,10})\s*살고", "user.hometown"),
            (r"취미.*?([^.\s]{2,20})", "user.hobby")
        ]
        
        import re
        for pattern, key_template in patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                if isinstance(match, tuple):
                    match = match[0] 
                
                match = match.strip()
                if len(match) >= 2:
                    # 관계/이름 충돌 검사 (user.son.name == user.name)
                    if key_template.endswith(".name") and key_template.startswith("user.son"):
                        parent_name = self.recall("user.name")
                        if parent_name and match.strip() == parent_name.strip():
                            extracted.append({
                                "key": key_template,
                                "value": match,
                                "confidence": confidence,
                                "sensitivity": "medium",
                                "auto_saved": False,
                                "reason": "관계-이름 충돌"
                            })
                            continue
                    
                    # 민감도 확인
                    sensitivity = get_sensitivity(key_template, match)
                    
                    # 민감정보 게이팅: high/medium은 항상 승인 필요
                    if sensitivity in ("high", "medium"):
                        # 승인 대기
                        extracted.append({
                            "key": key_template, 
                            "value": match,
                            "confidence": confidence,
                            "sensitivity": sensitivity,
                            "auto_saved": False,
                            "reason": "민감정보-승인필요"
                        })
                    else:
                        # low만 자동저장 허용 (confidence 체크)
                        if confidence >= 0.9:
                            result = self.verified_save(key_template, match)
                            if result.get("ok"):
                                extracted.append({
                                    "key": key_template,
                                    "value": match,
                                    "confidence": confidence,
                                    "sensitivity": sensitivity,
                                    "auto_saved": True
                                })
                            else:
                                extracted.append({
                                    "key": key_template,
                                    "value": match,
                                    "confidence": confidence,
                                    "sensitivity": sensitivity,
                                    "auto_saved": False,
                                    "reason": "저장실패"
                                })
                        else:
                            # 신뢰도 부족
                            extracted.append({
                                "key": key_template,
                                "value": match,
                                "confidence": confidence,
                                "sensitivity": sensitivity,
                                "auto_saved": False,
                                "reason": "신뢰도부족"
                            })
        
        return extracted
    
    def smart_search(self, query: str, search_type: str = "auto") -> Dict[str, Any]:
        """통합 스마트 검색"""
        results = {
            "query": query,
            "search_type": search_type,
            "semantic_facts": [],
            "episodic_evidence": [], 
            "vector_matches": [],
            "summary": ""
        }
        
        # 1. Semantic 검색 (요약된 사실)
        all_facts = self.get_all_facts()
        for key, value in all_facts.items():
            if any(word in value.lower() for word in query.lower().split()):
                results["semantic_facts"].append({"key": key, "value": value})
        
        # 2. Episodic 검색 (Evidence)  
        if hasattr(self.three_layer, 'search_episodes'):
            episodes = self.three_layer.search_episodes(days=30, limit=5)
            for ep in episodes:
                if any(word in ep.get("text", "").lower() for word in query.lower().split()):
                    results["episodic_evidence"].append({
                        "text": ep.get("text", "")[:100],
                        "entity": ep.get("entity"),
                        "ts": ep.get("ts"),
                        "confidence": ep.get("conf", 0)
                    })
        
        # 3. 벡터 검색 (애매한 쿼리)
        if self.vector_search:
            try:
                vector_results = self.vector_search.hybrid_search(query, limit=3)
                for vr in vector_results:
                    results["vector_matches"].append({
                        "text": vr.get("original_text", "")[:100],
                        "entity": vr.get("entity"),
                        "similarity": vr.get("similarity", 0),
                        "score": vr.get("final_score", 0)
                    })
            except Exception as e:
                log.error(f"벡터 검색 실패: {e}")
        
        # 4. 요약 생성
        total_matches = len(results["semantic_facts"]) + len(results["episodic_evidence"]) + len(results["vector_matches"])
        if total_matches > 0:
            results["summary"] = f"{query}에 대해 {total_matches}개 관련 정보를 찾았습니다."
        else:
            results["summary"] = f"{query}에 대한 구체적인 정보를 찾지 못했습니다."
        
        return results
    
    def get_enhanced_context(self, token_limit: int = 600) -> str:
        """향상된 컨텍스트 (3-Layer + 기존 정보 통합)"""
        context = self.three_layer.get_context(token_limit)
        
        # 턴 카운트 증가 및 자동 유지보수
        self.turn_count += 1
        if self.turn_count % 10 == 0:
            self.three_layer.decay_scores()
        
        return context
    
    def record_conversation_turn(self, user_message: str, assistant_response: str):
        """대화 턴 기록 (자동 정보 추출)"""
        try:
            # 사용자 메시지에서 정보 추출
            extracted = self.auto_extract_and_save(user_message, confidence=0.7)
            
            # 추출된 정보가 있으면 요약에 반영
            if extracted:
                auto_saved = [e for e in extracted if e.get('auto_saved')]
                if auto_saved:
                    summary_text = f"대화에서 추출: " + ", ".join([f"{e['key']}={e['value']}" for e in auto_saved])
                    self.three_layer.update_rolling_summary(summary_text)
            
            # 벡터 인덱싱 (대화 전체)
            if self.vector_search:
                conv_event = {
                    "ts": time.time(),
                    "entity": "conversation", 
                    "kind": "dialogue",
                    "text": f"사용자: {user_message[:200]} | 어시스턴트: {assistant_response[:200]}",
                    "conf": 0.6,
                    "source": "system"
                }
                self.vector_search.index_event(conv_event)
            
            if extracted:
                log.info(f"대화 턴 기록: {len(extracted)}개 정보 추출")
            return extracted
        except Exception as e:
            log.error(f"대화 기록 실패: {e}")
            return []
    
    def _infer_kind_from_key(self, key: str) -> str:
        """키에서 kind 추론"""
        key_lower = key.lower()
        if "hobby" in key_lower or "취미" in key_lower:
            return "preference"
        elif "name" in key_lower or "이름" in key_lower:
            return "profile"
        elif "location" in key_lower or "hometown" in key_lower or "고향" in key_lower:
            return "location"
        elif "activity" in key_lower or "활동" in key_lower:
            return "activity"
        else:
            return "note"

# 기존 시스템과의 호환성을 위한 팩토리 함수
def create_enhanced_memory(settings: dict = None) -> EnhancedMemorySystem:
    """향상된 메모리 시스템 생성"""
    return EnhancedMemorySystem(settings)

# 테스트
if __name__ == "__main__":
    # 환경변수 설정 (벡터 검색 활성화)
    os.environ["ENABLE_VECTOR_SEARCH"] = "true"
    
    mem = create_enhanced_memory()
    
    print("=== 기본 저장/조회 테스트 ===")
    mem.remember("user.name", "김철수", True)
    mem.remember("user.son.hobby", "Helldivers 2", True)
    print(f"이름 조회: {mem.recall('user.name')}")
    
    print("\n=== 자동 추출 테스트 ===")
    text = "우리 아들 이름은 김민수고, 코딩을 좋아해요. 고향은 부산이에요."
    extracted = mem.auto_extract_and_save(text)
    for item in extracted:
        print(f"- {item['key']}: {item['value']} (자동저장: {item['auto_saved']})")
    
    print("\n=== 스마트 검색 테스트 ===")
    search_result = mem.smart_search("아들이 좋아하는 게임")
    print(f"검색 요약: {search_result['summary']}")
    for fact in search_result['semantic_facts']:
        print(f"- 사실: {fact['key']} = {fact['value']}")
    
    print("\n=== 향상된 컨텍스트 ===")
    context = mem.get_enhanced_context()
    print(context[:300] + "..." if len(context) > 300 else context)
    
    print("\n=== 통계 ===")
    stats = mem.get_stats()
    print(f"저장된 사실: {stats.get('facts_stored', 0)}개")
    if 'three_layer' in stats:
        tl_stats = stats['three_layer']
        print(f"3-Layer 선호도: {tl_stats['preferences']}개")
        print(f"상위 사실: {tl_stats['facts_top']}개")