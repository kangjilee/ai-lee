#!/usr/bin/env python3
"""Test script for self.patch functionality"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agent_runner import AgentRunner

def test_patch_guards():
    print("=== Testing Patch Guards ===")
    
    runner = AgentRunner()
    
    # Test 1: Valid path (should be queued for L2 approval)
    print("\n1. Testing valid path with L2 approval:")
    system_content = """# AI-LEE System Prompt v0.2

You are AI-LEE, an intelligent agent with persistent memory and self-modification capabilities.

## Core Capabilities
- Persistent memory via SQLite database
- Self-modification through controlled patch system
- Extension-based architecture
- Event logging and analytics

## Memory System
- Key-value storage: kv_get(key), kv_set(key, value)
- Notes: note_add(text)
- Events: event(type, payload)

## Patch System
- Only /extensions and /prompts directories allowed
- L2 approval required for sensitive changes
- Core files are protected from modification

Stay focused, efficient, and maintain system integrity.
"""
    
    result = runner.patch("prompts/system.md", system_content, "L2")
    print(f"   Result: {result} (should be True - queued)")
    
    # Test 2: Invalid path (should be denied)
    print("\n2. Testing invalid path (should be denied):")
    result = runner.patch("agent_runner.py", "# malicious code", "L1")
    print(f"   Result: {result} (should be False - denied)")
    
    # Test 3: Path outside allowed directories
    print("\n3. Testing path outside allowed directories:")
    result = runner.patch("scripts/malicious.py", "# bad code", "L1")
    print(f"   Result: {result} (should be False - denied)")
    
    # Test 4: Valid extension path with L1
    print("\n4. Testing valid extension path with L1:")
    test_ext = """# Test extension
def test_function():
    return "Hello from test extension"
"""
    result = runner.patch("extensions/test.py", test_ext, "L1")
    print(f"   Result: {result} (should be True - applied)")
    
    # Check pending approvals
    print("\n5. Checking pending L2 approvals:")
    pending = runner.get_pending_approvals()
    print(f"   Pending approvals: {len(pending)}")
    for patch in pending:
        print(f"   - {patch['file_path']} (Level: {patch['approval_level']})")
    
    print("\n=== Patch Guard Tests Complete ===")

if __name__ == "__main__":
    test_patch_guards()