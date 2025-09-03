import sqlite3
import json
import time
import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, List

# Import consent-based memory system
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from memory.memory_store import MemoryStore
except ImportError:
    # Fallback: direct import from file
    memory_store_path = project_root / "memory" / "memory_store.py"
    if memory_store_path.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("memory_store", memory_store_path)
        memory_store_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(memory_store_module)
        MemoryStore = memory_store_module.MemoryStore
    else:
        MemoryStore = None

class PersistentMemory:
    """SQLite-based persistent memory for AI-LEE agent with consent-based personal storage"""
    
    def __init__(self, db_path: str = "memory/long_term.sqlite"):
        self.db_path = db_path
        self._ensure_db_directory()
        self._init_database()
        
        # Initialize consent-based personal memory
        if MemoryStore is not None:
            try:
                # Load settings from config/runtime.json
                config_path = Path(__file__).parent.parent / "config" / "runtime.json"
                settings = {}
                if config_path.exists():
                    with open(config_path, 'r', encoding='utf-8') as f:
                        settings = json.load(f)
                
                self.personal_store = MemoryStore(settings)
                print("[Memory] 동의 기반 개인기억 시스템 연결됨")
            except Exception as e:
                print(f"[Memory] 개인기억 시스템 연결 실패: {e}")
                self.personal_store = None
        else:
            print("[Memory] MemoryStore 클래스를 찾을 수 없음")
            self.personal_store = None
    
    def _ensure_db_directory(self):
        """Create memory directory if it doesn't exist"""
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir)
    
    def _init_database(self):
        """Initialize database tables if they don't exist"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS kv (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    text TEXT NOT NULL
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    type TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
            """)
            
            conn.commit()
    
    def kv_get(self, key: str) -> Optional[str]:
        """Get value by key from key-value store with personal memory support"""
        # First check personal memory store for allowed keys
        if self.personal_store and key in ["user.name", "user.son.name", "user.son.hobby", "user.hometown", "user.age", "user.hobby"]:
            result = self.personal_store.recall(key)
            if result:
                return result
        
        # Fall back to SQLite storage for general data
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT value FROM kv WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else None
    
    def kv_set(self, key: str, value: str) -> None:
        """Set key-value pair with consent-based personal memory routing"""
        # Check if this is a personal information key
        personal_keys = ["user.name", "user.son.name", "user.son.hobby", "user.hometown", "user.age", "user.hobby"]
        
        if self.personal_store and key in personal_keys:
            # Use consent-based storage (user already gave consent via "기억해" pattern)
            success = self.personal_store.remember(key, value, consent=True)
            if success:
                print(f"[Memory] 개인정보 저장: {key} = {value}")
                return
            else:
                print(f"[Memory] 개인정보 저장 실패: {key}")
        
        # Fall back to SQLite for general data
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO kv (key, value, updated_at)
                VALUES (?, ?, ?)
            """, (key, value, time.time()))
            conn.commit()
    
    def note_add(self, text: str) -> int:
        """Add a note and return its ID"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                INSERT INTO notes (ts, text) VALUES (?, ?)
            """, (time.time(), text))
            conn.commit()
            return cursor.lastrowid
    
    def event(self, event_type: str, payload: Dict[str, Any]) -> int:
        """Add an event and return its ID"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                INSERT INTO events (ts, type, payload) VALUES (?, ?, ?)
            """, (time.time(), event_type, json.dumps(payload)))
            conn.commit()
            return cursor.lastrowid
    
    def get_notes(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent notes"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT id, ts, text FROM notes 
                ORDER BY ts DESC LIMIT ?
            """, (limit,))
            return [{"id": row[0], "ts": row[1], "text": row[2]} 
                   for row in cursor.fetchall()]
    
    def get_events(self, event_type: str = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent events, optionally filtered by type"""
        with sqlite3.connect(self.db_path) as conn:
            if event_type:
                cursor = conn.execute("""
                    SELECT id, ts, type, payload FROM events 
                    WHERE type = ? ORDER BY ts DESC LIMIT ?
                """, (event_type, limit))
            else:
                cursor = conn.execute("""
                    SELECT id, ts, type, payload FROM events 
                    ORDER BY ts DESC LIMIT ?
                """, (limit,))
            
            return [{"id": row[0], "ts": row[1], "type": row[2], 
                    "payload": json.loads(row[3])} 
                   for row in cursor.fetchall()]
    
    def get_stats(self) -> Dict[str, int]:
        """Get memory statistics"""
        with sqlite3.connect(self.db_path) as conn:
            kv_count = conn.execute("SELECT COUNT(*) FROM kv").fetchone()[0]
            notes_count = conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
            events_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            
            return {
                "kv_pairs": kv_count,
                "notes": notes_count,
                "events": events_count
            }


# Global memory instance
memory = PersistentMemory()

# Convenience functions
def kv_get(key: str) -> Optional[str]:
    return memory.kv_get(key)

def kv_set(key: str, value: str) -> None:
    memory.kv_set(key, value)

def note_add(text: str) -> int:
    return memory.note_add(text)

def event(event_type: str, payload: Dict[str, Any]) -> int:
    return memory.event(event_type, payload)