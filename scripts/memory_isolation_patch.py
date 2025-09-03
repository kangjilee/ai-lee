#!/usr/bin/env python3
"""
메모리 경로 격리 패치
AI_LEE_MEMORY_ROOT 환경변수 지원으로 테스트 시 실제 메모리 오염 방지
"""

import os
from pathlib import Path

def apply_memory_isolation_patch():
    """메모리 격리 패치 적용"""
    
    # 1. MemoryStore 패치
    memory_store_patch = '''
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
'''
    
    # memory/memory_store.py 읽기
    memory_store_path = "memory/memory_store.py"
    if os.path.exists(memory_store_path):
        with open(memory_store_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 패치가 이미 적용되었는지 확인
        if "AI_LEE_MEMORY_ROOT" not in content:
            # 파일 시작 부분에 패치 추가
            lines = content.split('\n')
            insert_idx = 1
            for i, line in enumerate(lines[:10]):
                if line.startswith('import ') or line.startswith('from '):
                    insert_idx = i + 1
                    
            lines.insert(insert_idx, memory_store_patch)
            
            # memory 경로 참조를 get_memory_root()로 변경
            patched_content = '\n'.join(lines)
            patched_content = patched_content.replace(
                'self.memory_dir = "memory"',
                'self.memory_dir = get_memory_root()'
            )
            patched_content = patched_content.replace(
                '"memory"',
                'get_memory_root()'
            )
            
            with open(memory_store_path, 'w', encoding='utf-8') as f:
                f.write(patched_content)
            print(f"[OK] Patched {memory_store_path}")
    
    # 2. hybrid_memory_handler.py 패치 
    hybrid_handler_path = "hybrid_memory_handler.py"
    if os.path.exists(hybrid_handler_path):
        with open(hybrid_handler_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        if "AI_LEE_MEMORY_ROOT" not in content:
            # get_memory_store 함수 수정
            patched_content = content.replace(
                'def get_memory_store(settings: Dict = None) -> MemoryStore:',
                '''def get_memory_store(settings: Dict = None) -> MemoryStore:
    """메모리 저장소 싱글톤 인스턴스 반환 (격리 지원)"""
    global _memory_store
    if _memory_store is None:
        # 테스트 격리 지원
        if os.environ.get('AI_LEE_MEMORY_ROOT'):
            settings = settings or {}
            settings['memory_root'] = os.environ.get('AI_LEE_MEMORY_ROOT')
        _memory_store = MemoryStore(settings or {})'''
            )
            
            with open(hybrid_handler_path, 'w', encoding='utf-8') as f:
                f.write(patched_content)
            print(f"[OK] Patched {hybrid_handler_path}")
    
    # 3. agent_runner.py 보완 패치
    agent_runner_path = "agent_runner.py"
    if os.path.exists(agent_runner_path):
        with open(agent_runner_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        if "memory isolation" not in content.lower():
            # 빈 응답 가드 강화
            guard_patch = '''
# Memory isolation and response guard patch
import os

def ensure_response_quality(response: str, user_input: str) -> str:
    """응답 품질 보장 (빈 응답 방지)"""
    if not response or len(response.strip()) < 3:
        return f"[ERROR: Empty response generated for input: {user_input[:50]}...]"
    return response
'''
            
            # 파일 시작 부분에 패치 추가
            lines = content.split('\n')
            lines.insert(10, guard_patch)
            
            patched_content = '\n'.join(lines)
            
            with open(agent_runner_path, 'w', encoding='utf-8') as f:
                f.write(patched_content)
            print(f"[OK] Patched {agent_runner_path}")
    
    print("[SUCCESS] Memory isolation patches applied successfully!")

if __name__ == '__main__':
    apply_memory_isolation_patch()