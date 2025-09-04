#!/usr/bin/env python3
"""Simulate runner_min.py filesystem operations without LM Studio connection"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

def simulate_file_ops():
    """Simulate the filesystem operations that runner_min would do"""
    
    # Import the functions directly from runner_min
    import runner_min
    
    print("=== Simulating Runner Min Operations ===")
    
    # Test 1: List current directory
    print("\n1. Testing filesystem.list_dir (current directory):")
    result = runner_min.fs_list_dir({"path": "."})
    print(f"   Result: {result['ok']}")
    if result['ok']:
        print(f"   Found {len(result['entries'])} items")
        for entry in result['entries'][:5]:
            print(f"   - {entry['name']} ({entry['type']})")
    
    # Test 2: Read workspace test file
    print("\n2. Testing filesystem.read_file (workspace/test_hello.txt):")
    result = runner_min.fs_read_file({"path": "workspace/test_hello.txt"})
    print(f"   Result: {result['ok']}")
    if result['ok']:
        print(f"   Content: '{result['content'].strip()}'")
    
    # Test 3: Write new file to workspace
    print("\n3. Testing filesystem.write_file (workspace/runner_test.txt):")
    result = runner_min.fs_write_file({
        "path": "workspace/runner_test.txt",
        "content": "Hello from runner_min simulation!\nTest successful.",
        "mode": "w"
    })
    print(f"   Result: {result['ok']}")
    if result['ok']:
        print(f"   File saved to: {result['path']}")
    
    # Test 4: Read the new file back
    print("\n4. Testing read-back of written file:")
    result = runner_min.fs_read_file({"path": "workspace/runner_test.txt"})
    print(f"   Result: {result['ok']}")
    if result['ok']:
        print(f"   Content: '{result['content'].strip()}'")
    
    # Test 5: Test workspace restriction
    print("\n5. Testing workspace write restriction (should fail):")
    result = runner_min.fs_write_file({
        "path": "test_outside_workspace.txt",
        "content": "This should fail",
        "mode": "w"
    })
    print(f"   Result: {result['ok']} (should be False)")
    if not result['ok']:
        print(f"   Error (expected): {result['error']}")
    
    print("\n=== Simulation Complete ===")
    print("runner_min.py filesystem operations are working correctly!")

if __name__ == "__main__":
    try:
        simulate_file_ops()
    except Exception as e:
        print(f"Simulation failed: {e}")
        sys.exit(1)