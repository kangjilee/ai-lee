#!/usr/bin/env python3
"""
AI-LEE Agent Runner - Core execution engine
DO NOT MODIFY - Core file protected by patch guards
"""

import argparse
import sys
import os
import json
import time
import hashlib
from typing import Dict, Any, Optional
import importlib.util

class AgentRunner:
    """Core agent runner with self-modification capabilities"""
    
    def __init__(self, base_url: str = "http://127.0.0.1:1234/v1", model: str = "openai/gpt-oss-20b"):
        self.base_url = base_url
        self.model = model
        self.extensions = {}
        self.memory = None
        self._load_extensions()
    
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
    
    def run(self):
        """Main execution loop"""
        print("AI-LEE Agent Runner v0.2 - Ready")
        print(f"Base URL: {self.base_url}")
        print(f"Model: {self.model}")
        print(f"Extensions loaded: {len(self.extensions)}")
        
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
        
        print("\nAgent runner initialized. Use extensions for functionality.")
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