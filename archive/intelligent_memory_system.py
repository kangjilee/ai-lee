#!/usr/bin/env python3
"""
지능형 메모리 시스템
LM Studio(두뇌) + 기억/요약 시스템(몸통) 통합

베스트프랙티스 기반:
- LlamaIndex 슬라이딩 윈도우 메모리
- Generative Agents 메모리 검색 모델  
- Reflexion 리플렉션 기법
- 계층적 요약 (Hierarchical Summarization)
"""

import json
import time
import sqlite3
import hashlib
import re
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
import math

@dataclass
class MemoryItem:
    """메모리 항목"""
    id: str
    content: str
    category: str  # fact, profile, task, progress, environment, evidence, event
    timestamp: float
    importance: float  # 0.0-1.0
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = None

class IntelligentMemorySystem:
    """지능형 메모리 시스템"""
    
    def __init__(self, db_path: str = "memory/intelligent_memory.sqlite"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 설정
        self.max_short_term = 20  # 단기 메모리 턴 수
        self.episode_summary_threshold = 50  # 에피소드 요약 임계값
        self.memory_search_limit = 8  # 검색 결과 제한
        self.token_limit = 1024  # 메모리 토큰 제한
        
        # 자동 트리거 키워드
        self.trigger_keywords = {
            "fact": ["내 이름은", "기억해", "저장해", "내가", "나는"],
            "task": ["하자", "하지 말자", "해줘", "만들어", "수정해"],
            "decision": ["합의", "결정", "보류", "완료", "실패"],
            "progress": ["완성", "진행", "다음", "현재", "상태"],
            "environment": ["환경", "설정", "모델", "서버", "폴더"],
            "deadline": ["데드라인", "마감", "언제", "시간", "일정"]
        }
        
        self._init_database()
        self.conversation_buffer = []  # 단기 대화 버퍼
        self.query_cache = {}  # 검색 캐시
        
    def _init_database(self):
        """데이터베이스 초기화"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    category TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    importance REAL DEFAULT 0.5,
                    embedding TEXT,  -- JSON 직렬화된 벡터
                    metadata TEXT,   -- JSON 메타데이터
                    archived BOOLEAN DEFAULT 0
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS episodes (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    start_time REAL NOT NULL,
                    end_time REAL NOT NULL,
                    turn_count INTEGER NOT NULL,
                    importance REAL DEFAULT 0.5
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS kv_store (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    timestamp REAL NOT NULL
                )
            """)
            
            # 인덱스 생성
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_timestamp ON memories(timestamp)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_category ON memories(category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_importance ON memories(importance)")
    
    def detect_triggers(self, text: str) -> List[str]:
        """자동 트리거 감지"""
        triggered_categories = []
        text_lower = text.lower()
        
        for category, keywords in self.trigger_keywords.items():
            if any(keyword.lower() in text_lower for keyword in keywords):
                triggered_categories.append(category)
        
        return triggered_categories
    
    def auto_store(self, user_input: str, assistant_response: str) -> Dict[str, Any]:
        """자동 저장 로직"""
        storage_actions = []
        
        # 1. 대화 버퍼에 추가
        turn = {
            "user": user_input,
            "assistant": assistant_response,
            "timestamp": time.time()
        }
        self.conversation_buffer.append(turn)
        
        # 2. 트리거 감지
        triggers = self.detect_triggers(user_input)
        
        # 3. 카테고리별 자동 저장
        for trigger in triggers:
            if trigger == "fact":
                extracted_facts = self._extract_facts(user_input)
                for fact in extracted_facts:
                    self.store_kv(fact["key"], fact["value"], "profile")
                    storage_actions.append(f"사실 저장: {fact['key']}")
            
            elif trigger == "task":
                task_info = self._extract_task(user_input)
                if task_info:
                    memory_id = self.store_memory(
                        content=task_info["description"],
                        category="task",
                        importance=task_info["importance"],
                        metadata={"deadline": task_info.get("deadline")}
                    )
                    storage_actions.append(f"할 일 저장: {task_info['description'][:30]}...")
            
            elif trigger == "decision":
                decision = self._extract_decision(user_input)
                if decision:
                    memory_id = self.store_memory(
                        content=decision,
                        category="decision",
                        importance=0.8
                    )
                    storage_actions.append(f"결정사항 저장: {decision[:30]}...")
        
        # 4. 에피소드 요약 확인
        if len(self.conversation_buffer) >= self.episode_summary_threshold:
            summary_id = self._create_episode_summary()
            if summary_id:
                storage_actions.append(f"에피소드 요약 생성: {summary_id}")
        
        # 5. 단기 메모리 관리
        if len(self.conversation_buffer) > self.max_short_term:
            self.conversation_buffer = self.conversation_buffer[-self.max_short_term:]
            storage_actions.append("단기 메모리 정리")
        
        return {
            "triggers_detected": triggers,
            "storage_actions": storage_actions,
            "buffer_size": len(self.conversation_buffer)
        }
    
    def _extract_facts(self, text: str) -> List[Dict[str, str]]:
        """사실 정보 추출"""
        facts = []
        
        # 이름 패턴
        name_patterns = [
            r"내\s*이름(?:은|이)\s*([가-힣A-Za-z0-9._-]{2,})",
            r"([가-힣A-Za-z0-9._-]{2,})\s*(?:이야|야|입니다|이다).*(?:내\s*이름|나\s*이름)"
        ]
        
        for pattern in name_patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                if match not in ["뭐야", "뭐지", "어디"]:
                    facts.append({"key": "user.name", "value": match})
        
        # 기타 패턴들 추가 가능
        return facts
    
    def _extract_task(self, text: str) -> Optional[Dict[str, Any]]:
        """할 일 정보 추출"""
        task_indicators = ["하자", "해줘", "만들어", "수정해", "구현해"]
        
        if any(indicator in text for indicator in task_indicators):
            # 중요도 계산 (키워드 기반)
            importance = 0.5
            if any(word in text for word in ["중요", "급", "빨리"]):
                importance = 0.8
            if any(word in text for word in ["나중에", "천천히"]):
                importance = 0.3
            
            return {
                "description": text[:200],  # 처음 200자
                "importance": importance,
                "deadline": self._extract_deadline(text)
            }
        
        return None
    
    def _extract_decision(self, text: str) -> Optional[str]:
        """결정사항 추출"""
        decision_keywords = ["결정", "합의", "완료", "실패", "보류"]
        
        if any(keyword in text for keyword in decision_keywords):
            return text[:200]
        
        return None
    
    def _extract_deadline(self, text: str) -> Optional[str]:
        """데드라인 추출"""
        deadline_patterns = [
            r"(\d+)일?\s*(?:후|뒤|안에|까지)",
            r"(\d+)시간?\s*(?:후|뒤|안에|까지)",
            r"(오늘|내일|모레)(?:\s*까지)?",
            r"(\d+월\s*\d+일)",
        ]
        
        for pattern in deadline_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        
        return None
    
    def store_memory(self, content: str, category: str, 
                    importance: float = 0.5, metadata: Dict = None) -> str:
        """메모리 저장"""
        memory_id = hashlib.md5(f"{content}{time.time()}".encode()).hexdigest()[:16]
        
        item = MemoryItem(
            id=memory_id,
            content=content,
            category=category,
            timestamp=time.time(),
            importance=importance,
            metadata=metadata or {}
        )
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO memories (id, content, category, timestamp, importance, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                item.id, item.content, item.category, item.timestamp,
                item.importance, json.dumps(item.metadata)
            ))
        
        return memory_id
    
    def store_kv(self, key: str, value: str, category: str = "general"):
        """Key-Value 저장"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO kv_store (key, value, category, timestamp)
                VALUES (?, ?, ?, ?)
            """, (key, value, category, time.time()))
    
    def get_kv(self, key: str) -> Optional[str]:
        """Key-Value 조회"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT value FROM kv_store WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else None
    
    def search_memories(self, query: str, limit: int = None) -> List[MemoryItem]:
        """메모리 검색 (관련도 + 최신성 + 중요도)"""
        limit = limit or self.memory_search_limit
        
        # 캐시 확인
        query_hash = hashlib.md5(query.encode()).hexdigest()[:16]
        if query_hash in self.query_cache:
            return self.query_cache[query_hash]
        
        # 단순 텍스트 기반 검색 (임베딩 없이)
        query_lower = query.lower()
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT id, content, category, timestamp, importance, metadata
                FROM memories
                WHERE archived = 0
                ORDER BY importance DESC, timestamp DESC
                LIMIT 50
            """)
            
            candidates = []
            for row in cursor.fetchall():
                memory_id, content, category, timestamp, importance, metadata_str = row
                
                # 관련도 계산 (단순 키워드 매칭)
                relevance = self._calculate_relevance(query_lower, content.lower())
                
                # 최신성 계산 (최근일수록 높음)
                age_days = (time.time() - timestamp) / 86400
                recency = max(0, 1 - (age_days / 30))  # 30일 기준
                
                # 종합 점수
                total_score = (relevance * 0.4) + (recency * 0.3) + (importance * 0.3)
                
                if relevance > 0:  # 최소 관련도 있는 것만
                    metadata = json.loads(metadata_str) if metadata_str else {}
                    candidates.append((
                        MemoryItem(
                            id=memory_id,
                            content=content,
                            category=category,
                            timestamp=timestamp,
                            importance=importance,
                            metadata=metadata
                        ),
                        total_score
                    ))
            
            # 점수순 정렬 및 제한
            candidates.sort(key=lambda x: x[1], reverse=True)
            results = [item for item, score in candidates[:limit]]
            
            # 캐시에 저장
            self.query_cache[query_hash] = results
            
            return results
    
    def _calculate_relevance(self, query: str, content: str) -> float:
        """관련도 계산 (단순 텍스트 기반)"""
        query_words = set(query.split())
        content_words = set(content.split())
        
        if not query_words:
            return 0.0
        
        # Jaccard 유사도
        intersection = len(query_words & content_words)
        union = len(query_words | content_words)
        
        return intersection / union if union > 0 else 0.0
    
    def _create_episode_summary(self) -> Optional[str]:
        """에피소드 요약 생성"""
        if len(self.conversation_buffer) < 10:
            return None
        
        # 최근 대화들을 요약
        conversations = self.conversation_buffer[-30:]  # 최근 30턴
        
        # 핵심 내용 추출
        key_points = []
        facts = []
        actions = []
        
        for turn in conversations:
            user_text = turn["user"]
            
            # 중요한 키워드가 있는 턴 식별
            if any(keyword in user_text.lower() for keyword in 
                  ["중요", "결정", "완료", "문제", "해결", "다음"]):
                key_points.append(user_text[:100])
            
            # 사실 정보 수집
            if any(keyword in user_text.lower() for keyword in 
                  ["내 이름", "기억", "저장"]):
                facts.append(user_text[:80])
            
            # 액션 수집
            if any(keyword in user_text.lower() for keyword in 
                  ["하자", "해줘", "만들어"]):
                actions.append(user_text[:80])
        
        # 요약 생성
        summary_parts = []
        if key_points:
            summary_parts.append(f"핵심 내용: {'; '.join(key_points[:3])}")
        if facts:
            summary_parts.append(f"사실 정보: {'; '.join(facts[:2])}")
        if actions:
            summary_parts.append(f"액션 항목: {'; '.join(actions[:3])}")
        
        if not summary_parts:
            return None
        
        summary = " | ".join(summary_parts)
        
        # 에피소드 DB에 저장
        episode_id = hashlib.md5(f"{summary}{time.time()}".encode()).hexdigest()[:16]
        
        start_time = conversations[0]["timestamp"]
        end_time = conversations[-1]["timestamp"]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO episodes (id, title, summary, start_time, end_time, turn_count, importance)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                episode_id,
                f"대화 에피소드 {datetime.fromtimestamp(start_time).strftime('%m-%d %H:%M')}",
                summary,
                start_time,
                end_time,
                len(conversations),
                0.6  # 기본 중요도
            ))
        
        # 버퍼 클리어 (요약했으므로)
        self.conversation_buffer = []
        
        return episode_id
    
    def get_context_for_llm(self, query: str) -> Dict[str, Any]:
        """LLM에 제공할 컨텍스트 생성"""
        
        # 1. 관련 메모리 검색
        relevant_memories = self.search_memories(query)
        
        # 2. 최근 대화 (단기 메모리)
        recent_conversations = self.conversation_buffer[-5:]  # 최근 5턴
        
        # 3. 관련 KV 데이터
        relevant_kvs = {}
        common_keys = ["user.name", "user.preference", "current.project", "environment.model"]
        for key in common_keys:
            value = self.get_kv(key)
            if value:
                relevant_kvs[key] = value
        
        # 4. 토큰 제한 내에서 컨텍스트 구성
        context = {
            "facts": relevant_kvs,
            "recent_conversations": recent_conversations,
            "relevant_memories": [],
            "evidence_paths": []
        }
        
        # 토큰 사용량 추정하며 메모리 추가
        current_tokens = self._estimate_tokens(json.dumps(context))
        
        for memory in relevant_memories:
            memory_tokens = self._estimate_tokens(memory.content)
            if current_tokens + memory_tokens <= self.token_limit:
                context["relevant_memories"].append({
                    "content": memory.content,
                    "category": memory.category,
                    "importance": memory.importance,
                    "timestamp": memory.timestamp
                })
                current_tokens += memory_tokens
                
                # 증거 경로 추가
                if memory.metadata and "file_path" in memory.metadata:
                    context["evidence_paths"].append(memory.metadata["file_path"])
            else:
                break
        
        return context
    
    def _estimate_tokens(self, text: str) -> int:
        """토큰 수 추정 (대략적)"""
        return len(text) // 4  # 영어 기준 4문자당 1토큰 (한글은 더 높음)
    
    def generate_evidence_block(self, context: Dict[str, Any]) -> str:
        """근거 블록 생성"""
        evidence_lines = ["", "### 🔍 근거 (메모리 시스템)", ""]
        
        # KV 사실들
        if context.get("facts"):
            evidence_lines.append("**저장된 사실:**")
            for key, value in context["facts"].items():
                evidence_lines.append(f"- {key}: {value}")
            evidence_lines.append("")
        
        # 관련 메모리
        if context.get("relevant_memories"):
            evidence_lines.append("**관련 기억:**")
            for memory in context["relevant_memories"][:3]:  # 최대 3개만
                category = memory["category"]
                content = memory["content"][:100] + ("..." if len(memory["content"]) > 100 else "")
                evidence_lines.append(f"- [{category}] {content}")
            evidence_lines.append("")
        
        # 증거 파일들
        if context.get("evidence_paths"):
            evidence_lines.append("**참조 파일:**")
            for path in context["evidence_paths"][:3]:  # 최대 3개만
                evidence_lines.append(f"- {path}")
            evidence_lines.append("")
        
        return "\n".join(evidence_lines)
    
    def cleanup_old_memories(self, days: int = 60):
        """오래된 메모리 정리"""
        cutoff_time = time.time() - (days * 86400)
        
        with sqlite3.connect(self.db_path) as conn:
            # 중요도 낮은 오래된 메모리 아카이브
            conn.execute("""
                UPDATE memories 
                SET archived = 1 
                WHERE timestamp < ? AND importance < 0.5
            """, (cutoff_time,))
            
            # 90일 이상 된 것은 완전 삭제
            old_cutoff = time.time() - (90 * 86400)
            conn.execute("DELETE FROM memories WHERE timestamp < ? AND archived = 1", (old_cutoff,))
            
            # 캐시 클리어
            self.query_cache.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """시스템 통계"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM memories WHERE archived = 0")
            active_memories = cursor.fetchone()[0]
            
            cursor = conn.execute("SELECT COUNT(*) FROM memories WHERE archived = 1")
            archived_memories = cursor.fetchone()[0]
            
            cursor = conn.execute("SELECT COUNT(*) FROM episodes")
            episodes = cursor.fetchone()[0]
            
            cursor = conn.execute("SELECT COUNT(*) FROM kv_store")
            kv_pairs = cursor.fetchone()[0]
        
        return {
            "active_memories": active_memories,
            "archived_memories": archived_memories,
            "episodes": episodes,
            "kv_pairs": kv_pairs,
            "conversation_buffer": len(self.conversation_buffer),
            "query_cache_size": len(self.query_cache)
        }

# 테스트 함수
def test_intelligent_memory():
    """지능형 메모리 시스템 테스트"""
    
    print("=== 지능형 메모리 시스템 테스트 ===")
    
    memory = IntelligentMemorySystem()
    
    # 1. 자동 저장 테스트
    test_conversations = [
        ("내 이름은 김철수야", "안녕하세요 김철수님!"),
        ("AI-LEE 프로젝트를 만들어줘", "프로젝트 생성을 도와드리겠습니다."),
        ("이 작업은 중요해, 내일까지 완료하자", "네, 중요한 작업으로 기억하겠습니다."),
        ("환경 설정을 업데이트했어", "환경 설정 변경사항을 기록했습니다."),
        ("결정: LM Studio를 메인 모델로 사용하기로 합의", "결정사항을 저장했습니다.")
    ]
    
    for user_input, assistant_response in test_conversations:
        print(f"\n사용자: {user_input}")
        print(f"어시스턴트: {assistant_response}")
        
        result = memory.auto_store(user_input, assistant_response)
        print(f"저장 결과: {result}")
    
    # 2. 검색 테스트
    print(f"\n=== 검색 테스트 ===")
    
    search_queries = [
        "내 이름이 뭐야?",
        "AI-LEE 프로젝트 관련해서",
        "중요한 작업이 뭐가 있나?",
        "환경 설정"
    ]
    
    for query in search_queries:
        print(f"\n질문: {query}")
        results = memory.search_memories(query)
        print(f"검색 결과: {len(results)}개")
        for result in results:
            print(f"  - [{result.category}] {result.content[:50]}...")
    
    # 3. 컨텍스트 생성 테스트
    print(f"\n=== 컨텍스트 생성 테스트 ===")
    
    context = memory.get_context_for_llm("AI-LEE 프로젝트 상황을 알려줘")
    print(f"생성된 컨텍스트:")
    print(f"  사실: {len(context['facts'])}개")
    print(f"  최근 대화: {len(context['recent_conversations'])}개")
    print(f"  관련 메모리: {len(context['relevant_memories'])}개")
    
    # 근거 블록 생성
    evidence_block = memory.generate_evidence_block(context)
    print(f"\n근거 블록:\n{evidence_block}")
    
    # 4. 통계
    print(f"\n=== 시스템 통계 ===")
    stats = memory.get_stats()
    for key, value in stats.items():
        print(f"{key}: {value}")

if __name__ == "__main__":
    test_intelligent_memory()