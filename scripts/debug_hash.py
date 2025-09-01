#!/usr/bin/env python3
"""Debug hash computation"""

path = 'prompts\\system.md'
normalized = path.replace('\\', '/').replace('./', '')
print(f'Original: {path}')
print(f'Normalized: {normalized}')
print(f'Hash: {hash(normalized)}')

# Check actual filename
import os
queue_dir = "vault/patch_queue"
for filename in os.listdir(queue_dir):
    if filename.endswith('.json'):
        print(f'Queue file: {filename}')
        expected_hash = hash(normalized)
        expected_name = f"patch_{expected_hash}.json"
        print(f'Expected: {expected_name}')
        print(f'Match: {filename == expected_name}')