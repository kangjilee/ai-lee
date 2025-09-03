#!/usr/bin/env python3
"""Test runner_min.py without connecting to LM Studio"""

import sys
import os
import json
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

def test_imports():
    """Test all imports used in runner_min.py"""
    try:
        import json
        import sys
        import subprocess
        import urllib.request
        import argparse
        from pathlib import Path
        from typing import List, Dict, Any
        print("[OK] All imports successful")
        return True
    except ImportError as e:
        print(f"[ERROR] Import failed: {e}")
        return False

def test_file_exists():
    """Test that runner_min.py exists and is readable"""
    runner_path = Path("runner_min.py")
    if not runner_path.exists():
        print("[ERROR] runner_min.py not found in project root")
        return False
    
    try:
        content = runner_path.read_text(encoding='utf-8')
        if "Direct Agent Runner" in content:
            print("[OK] runner_min.py exists and contains expected content")
            return True
        else:
            print("[ERROR] runner_min.py does not contain expected content")
            return False
    except Exception as e:
        print(f"[ERROR] Cannot read runner_min.py: {e}")
        return False

def test_workspace_setup():
    """Test workspace directory creation"""
    workspace = Path("workspace").resolve()
    workspace.mkdir(exist_ok=True, parents=True)
    if workspace.exists() and workspace.is_dir():
        print(f"[OK] Workspace directory ready: {workspace}")
        return True
    else:
        print(f"[ERROR] Cannot create workspace directory: {workspace}")
        return False

def test_basic_syntax():
    """Test basic Python syntax of runner_min.py"""
    try:
        with open("runner_min.py", 'r', encoding='utf-8') as f:
            code = f.read()
        compile(code, "runner_min.py", "exec")
        print("[OK] runner_min.py syntax is valid")
        return True
    except SyntaxError as e:
        print(f"[ERROR] Syntax error in runner_min.py: {e}")
        return False
    except Exception as e:
        print(f"[ERROR] Cannot compile runner_min.py: {e}")
        return False

def run_tests():
    """Run all tests"""
    print("=== Runner Min Test Suite ===")
    
    tests = [
        ("Import Test", test_imports),
        ("File Existence Test", test_file_exists), 
        ("Workspace Setup Test", test_workspace_setup),
        ("Syntax Validation Test", test_basic_syntax),
    ]
    
    passed = 0
    total = len(tests)
    
    for name, test_func in tests:
        print(f"\n{name}:")
        try:
            if test_func():
                passed += 1
            else:
                print(f"  [FAILED] {name}")
        except Exception as e:
            print(f"  [ERROR] {name}: {e}")
    
    print(f"\n=== Test Results: {passed}/{total} passed ===")
    
    if passed == total:
        print("[SUCCESS] runner_min.py is ready for use!")
        print("\nNext steps:")
        print("1. Start LM Studio Local Server")
        print("2. Load a model (e.g., openai/gpt-oss-20b)")
        print("3. Run: py runner_min.py --base-url http://127.0.0.1:1234/v1 --model openai/gpt-oss-20b")
        return True
    else:
        print("[FAILED] Some tests failed. Please check the errors above.")
        return False

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)