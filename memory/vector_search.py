# memory/vector_search.py
"""
벡터 검색 모듈 - "그때 그거" 같은 애매한 질문 대응
"""
import json
import time
import hashlib
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import sqlite3
import re

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    print("[VectorSearch] numpy 없음. 벡터 검색 비활성화")

try:
    from sentence_transformers import SentenceTransformer
    EMBEDDING_AVAILABLE = True and NUMPY_AVAILABLE
except ImportError:
    EMBEDDING_AVAILABLE = False
    if NUMPY_AVAILABLE:
        print("[VectorSearch] sentence-transformers 없음. pip install sentence-transformers")

class VectorMemorySearch:
    def __init__(self, db_path: str = "memory/vector_memory.db", model_name: str = "all-MiniLM-L6-v2"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 임베딩 모델 초기화
        if EMBEDDING_AVAILABLE:
            try:
                self.model = SentenceTransformer(model_name)
                self.embedding_dim = 384  # all-MiniLM-L6-v2 차원
                print(f"[VectorSearch] 모델 로드됨: {model_name}")
            except Exception as e:
                print(f"[VectorSearch] 모델 로드 실패: {e}")
                self.model = None
        else:
            self.model = None
        
        # SQLite 초기화
        self._init_db()
    
    def _init_db(self):
        """SQLite 데이터베이스 초기화"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS memory_chunks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        chunk_hash TEXT UNIQUE,
                        entity TEXT,
                        kind TEXT,
                        text_norm TEXT,
                        original_text TEXT,
                        embedding BLOB,
                        ts REAL,
                        confidence REAL,
                        source TEXT,
                        meta TEXT,
                        created_at REAL DEFAULT (julianday('now'))
                    )
                """)
                
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_entity_kind 
                    ON memory_chunks(entity, kind)
                """)
                
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_ts 
                    ON memory_chunks(ts DESC)
                """)
                
                conn.commit()
                print("[VectorSearch] DB 초기화 완료")
        except Exception as e:
            print(f"[VectorSearch] DB 초기화 실패: {e}")
    
    def _text_to_embedding(self, text: str) -> Optional['np.ndarray']:
        """텍스트를 임베딩으로 변환"""
        if not self.model or not NUMPY_AVAILABLE:
            return None
        
        try:
            embedding = self.model.encode([text])
            return embedding[0].astype(np.float32)
        except Exception as e:
            print(f"[VectorSearch] 임베딩 생성 실패: {e}")
            return None
    
    def _normalize_text(self, text: str) -> str:
        """검색용 텍스트 정규화"""
        # 공백 정리, 소문자화, 특수문자 제거
        normalized = re.sub(r'[^\w\s가-힣]', ' ', text.lower())
        normalized = ' '.join(normalized.split())
        return normalized[:400]  # 길이 제한
    
    def _chunk_hash(self, text_norm: str, entity: str, kind: str) -> str:
        """텍스트 해시 생성 (중복 방지)"""
        content = f"{entity}:{kind}:{text_norm}"
        return hashlib.md5(content.encode()).hexdigest()[:16]
    
    def index_event(self, event: Dict[str, Any]) -> bool:
        """이벤트를 벡터 인덱스에 추가"""
        if not self.model:
            return False
        
        try:
            entity = event.get("entity", "")
            kind = event.get("kind", "")
            text = event.get("text", "")
            
            if not text or len(text) < 10:  # 너무 짧은 텍스트는 스킵
                return False
            
            # 텍스트 정규화
            text_norm = self._normalize_text(text)
            chunk_hash = self._chunk_hash(text_norm, entity, kind)
            
            # 임베딩 생성
            embedding = self._text_to_embedding(text_norm)
            if embedding is None:
                return False
            
            # DB 저장
            with sqlite3.connect(self.db_path) as conn:
                # 중복 확인
                existing = conn.execute(
                    "SELECT id FROM memory_chunks WHERE chunk_hash = ?",
                    (chunk_hash,)
                ).fetchone()
                
                if existing:
                    # 기존 것 업데이트 (최신성 반영)
                    conn.execute("""
                        UPDATE memory_chunks 
                        SET ts = ?, confidence = ?, created_at = julianday('now')
                        WHERE chunk_hash = ?
                    """, (
                        event.get("ts", time.time()),
                        event.get("conf", 1.0),
                        chunk_hash
                    ))
                    print(f"[VectorSearch] 업데이트: {text_norm[:50]}...")
                else:
                    # 새로 삽입
                    conn.execute("""
                        INSERT INTO memory_chunks 
                        (chunk_hash, entity, kind, text_norm, original_text, 
                         embedding, ts, confidence, source, meta)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        chunk_hash,
                        entity,
                        kind, 
                        text_norm,
                        text[:500],  # 원문 저장 (길이 제한)
                        embedding.tobytes(),
                        event.get("ts", time.time()),
                        event.get("conf", 1.0),
                        event.get("source", ""),
                        json.dumps(event.get("meta", {}), ensure_ascii=False)
                    ))
                    print(f"[VectorSearch] 인덱싱: {text_norm[:50]}...")
                
                conn.commit()
                return True
                
        except Exception as e:
            print(f"[VectorSearch] 인덱싱 실패: {e}")
            return False
    
    def search(self, query: str, entity_filter: str = None, kind_filter: str = None,
              days_filter: int = None, limit: int = 5) -> List[Dict[str, Any]]:
        """벡터 유사도 검색"""
        if not self.model:
            return []
        
        try:
            # 쿼리 임베딩
            query_embedding = self._text_to_embedding(query)
            if query_embedding is None:
                return []
            
            # 필터 조건 구성
            where_conditions = []
            params = []
            
            if entity_filter:
                where_conditions.append("entity = ?")
                params.append(entity_filter)
            
            if kind_filter:
                where_conditions.append("kind = ?") 
                params.append(kind_filter)
            
            if days_filter:
                cutoff_ts = time.time() - (days_filter * 86400)
                where_conditions.append("ts >= ?")
                params.append(cutoff_ts)
            
            where_clause = ""
            if where_conditions:
                where_clause = "WHERE " + " AND ".join(where_conditions)
            
            # DB에서 후보 검색
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(f"""
                    SELECT id, entity, kind, text_norm, original_text, 
                           embedding, ts, confidence, source, meta
                    FROM memory_chunks 
                    {where_clause}
                    ORDER BY ts DESC 
                    LIMIT ?
                """, params + [limit * 3])  # 필터링을 고려해 더 많이 가져옴
                
                candidates = []
                for row in cursor.fetchall():
                    try:
                        if not NUMPY_AVAILABLE:
                            continue
                        embedding = np.frombuffer(row[5], dtype=np.float32)
                        similarity = self._cosine_similarity(query_embedding, embedding)
                        
                        candidates.append({
                            "id": row[0],
                            "entity": row[1],
                            "kind": row[2],
                            "text_norm": row[3],
                            "original_text": row[4],
                            "ts": row[6],
                            "confidence": row[7],
                            "source": row[8],
                            "meta": json.loads(row[9]) if row[9] else {},
                            "similarity": similarity,
                            "score": similarity * row[7]  # 신뢰도 가중 점수
                        })
                    except Exception:
                        continue
                
                # 점수순 정렬
                candidates.sort(key=lambda x: x["score"], reverse=True)
                return candidates[:limit]
                
        except Exception as e:
            print(f"[VectorSearch] 검색 실패: {e}")
            return []
    
    def _cosine_similarity(self, a: 'np.ndarray', b: 'np.ndarray') -> float:
        """코사인 유사도 계산"""
        try:
            dot_product = np.dot(a, b)
            norm_a = np.linalg.norm(a)
            norm_b = np.linalg.norm(b)
            return dot_product / (norm_a * norm_b)
        except Exception:
            return 0.0
    
    def bulk_index_from_events(self, events_path: str) -> int:
        """events.jsonl 파일에서 일괄 인덱싱"""
        if not self.model:
            return 0
        
        try:
            indexed = 0
            events_file = Path(events_path)
            
            if not events_file.exists():
                return 0
            
            with open(events_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            event = json.loads(line)
                            if self.index_event(event):
                                indexed += 1
                        except Exception:
                            continue
            
            print(f"[VectorSearch] 일괄 인덱싱 완료: {indexed}개")
            return indexed
            
        except Exception as e:
            print(f"[VectorSearch] 일괄 인덱싱 실패: {e}")
            return 0
    
    def hybrid_search(self, query: str, **kwargs) -> List[Dict[str, Any]]:
        """하이브리드 검색: 벡터 + BM25 (간단 버전)"""
        # 벡터 검색
        vector_results = self.search(query, **kwargs)
        
        # 키워드 검색 (간단한 텍스트 매칭)
        keyword_results = self._keyword_search(query, **kwargs)
        
        # 결과 합성 (중복 제거 + 점수 재조정)
        combined = {}
        
        # 벡터 결과 (가중치 0.7)
        for result in vector_results:
            chunk_id = result["id"]
            combined[chunk_id] = result.copy()
            combined[chunk_id]["final_score"] = result["score"] * 0.7
        
        # 키워드 결과 (가중치 0.3)
        for result in keyword_results:
            chunk_id = result["id"]
            if chunk_id in combined:
                combined[chunk_id]["final_score"] += result.get("keyword_score", 0) * 0.3
            else:
                combined[chunk_id] = result.copy()
                combined[chunk_id]["final_score"] = result.get("keyword_score", 0) * 0.3
        
        # 최종 점수순 정렬
        final_results = sorted(combined.values(), key=lambda x: x["final_score"], reverse=True)
        return final_results[:kwargs.get("limit", 5)]
    
    def _keyword_search(self, query: str, **kwargs) -> List[Dict[str, Any]]:
        """키워드 기반 검색 (BM25 간소 버전)"""
        try:
            # 쿼리 키워드 추출
            keywords = set(re.findall(r'\b\w+\b', query.lower()))
            if not keywords:
                return []
            
            # 필터 조건 구성 (벡터 검색과 동일)
            where_conditions = []
            params = []
            
            entity_filter = kwargs.get("entity_filter")
            kind_filter = kwargs.get("kind_filter")
            days_filter = kwargs.get("days_filter")
            
            if entity_filter:
                where_conditions.append("entity = ?")
                params.append(entity_filter)
            
            if kind_filter:
                where_conditions.append("kind = ?")
                params.append(kind_filter)
            
            if days_filter:
                cutoff_ts = time.time() - (days_filter * 86400)
                where_conditions.append("ts >= ?")
                params.append(cutoff_ts)
            
            # 키워드 매칭 조건 추가
            keyword_conditions = []
            for keyword in keywords:
                keyword_conditions.append("text_norm LIKE ?")
                params.append(f"%{keyword}%")
            
            if keyword_conditions:
                where_conditions.append(f"({' OR '.join(keyword_conditions)})")
            
            where_clause = ""
            if where_conditions:
                where_clause = "WHERE " + " AND ".join(where_conditions)
            
            # DB 검색
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(f"""
                    SELECT id, entity, kind, text_norm, original_text, 
                           ts, confidence, source, meta
                    FROM memory_chunks 
                    {where_clause}
                    ORDER BY ts DESC 
                    LIMIT ?
                """, params + [kwargs.get("limit", 5) * 2])
                
                results = []
                for row in cursor.fetchall():
                    # 키워드 점수 계산 (간단한 매칭 수)
                    text_lower = row[3].lower()
                    matches = sum(1 for kw in keywords if kw in text_lower)
                    keyword_score = matches / len(keywords)  # 매칭 비율
                    
                    results.append({
                        "id": row[0],
                        "entity": row[1],
                        "kind": row[2],
                        "text_norm": row[3],
                        "original_text": row[4],
                        "ts": row[5],
                        "confidence": row[6],
                        "source": row[7],
                        "meta": json.loads(row[8]) if row[8] else {},
                        "keyword_score": keyword_score
                    })
                
                # 키워드 점수순 정렬
                results.sort(key=lambda x: x["keyword_score"], reverse=True)
                return results
                
        except Exception as e:
            print(f"[VectorSearch] 키워드 검색 실패: {e}")
            return []
    
    def get_stats(self) -> Dict[str, Any]:
        """인덱스 통계"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                total = conn.execute("SELECT COUNT(*) FROM memory_chunks").fetchone()[0]
                
                by_entity = {}
                cursor = conn.execute("""
                    SELECT entity, COUNT(*) 
                    FROM memory_chunks 
                    GROUP BY entity
                """)
                for entity, count in cursor.fetchall():
                    by_entity[entity] = count
                
                return {
                    "total_chunks": total,
                    "by_entity": by_entity,
                    "model_available": self.model is not None,
                    "db_path": str(self.db_path)
                }
        except Exception as e:
            return {"error": str(e)}

# 테스트
if __name__ == "__main__":
    vs = VectorMemorySearch()
    
    if vs.model:
        # 테스트 이벤트들
        test_events = [
            {
                "ts": time.time(),
                "entity": "user",
                "kind": "preference", 
                "text": "사용자가 헬다이버2 게임을 좋아한다고 말했음",
                "conf": 0.9,
                "source": "user"
            },
            {
                "ts": time.time() - 3600,
                "entity": "user.son",
                "kind": "activity",
                "text": "아들이 주말에 PC방에서 친구들과 게임한다고 함",
                "conf": 0.8,
                "source": "user"
            },
            {
                "ts": time.time() - 7200,
                "entity": "user",
                "kind": "location",
                "text": "완도에서 살고 있다고 언급함",
                "conf": 0.95,
                "source": "user"
            }
        ]
        
        # 인덱싱
        for event in test_events:
            vs.index_event(event)
        
        # 검색 테스트
        print("=== 벡터 검색 테스트 ===")
        results = vs.search("게임 좋아하는 것", limit=3)
        for i, result in enumerate(results, 1):
            print(f"{i}. [{result['entity']}] {result['original_text'][:50]}... (점수: {result['score']:.3f})")
        
        print("\n=== 하이브리드 검색 테스트 ===")
        results = vs.hybrid_search("아들이 PC방에서 뭐함?", entity_filter="user.son", limit=2)
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['original_text'][:50]}... (최종점수: {result['final_score']:.3f})")
        
        print("\n=== 통계 ===")
        stats = vs.get_stats()
        print(f"총 {stats['total_chunks']}개 인덱스됨")
        for entity, count in stats['by_entity'].items():
            print(f"  {entity}: {count}개")
    else:
        print("임베딩 모델 없음 - sentence-transformers 설치 필요")