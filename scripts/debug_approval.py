#!/usr/bin/env python3
"""Debug approval system"""

import sys
import os
import json

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agent_runner import AgentRunner

def debug_approval():
    runner = AgentRunner()
    
    # Check what's in the queue
    queue_dir = "vault/patch_queue"
    print("=== Queue Contents ===")
    for filename in os.listdir(queue_dir):
        if filename.endswith('.json'):
            print(f"Queue file: {filename}")
            with open(os.path.join(queue_dir, filename)) as f:
                patch = json.load(f)
            
            file_path = patch['file_path']
            print(f"Stored path: {file_path}")
            print(f"Hash of stored path: {hash(file_path)}")
            print(f"Expected filename: patch_{hash(file_path)}.json")
            print(f"Actual filename: {filename}")
            print(f"Match: {filename == f'patch_{hash(file_path)}.json'}")
            
            # Test approval
            print(f"\n--- Testing Approval ---")
            queue_file_expected = os.path.join(queue_dir, f"patch_{hash(file_path)}.json")
            print(f"Expected queue file: {queue_file_expected}")
            print(f"Queue file exists: {os.path.exists(queue_file_expected)}")
            
            if os.path.exists(queue_file_expected):
                success = runner.approve_patch(file_path)
                print(f"Approval result: {success}")
                
if __name__ == "__main__":
    debug_approval()