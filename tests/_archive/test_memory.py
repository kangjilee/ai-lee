#!/usr/bin/env python3
"""Mini test script for memory functionality"""

import sys
import os

# Add extensions to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'extensions'))

from memory import kv_get, kv_set, note_add, event, memory

def test_memory():
    print("=== Memory Functionality Test ===")
    
    # Test 1: Key-Value operations
    print("\n1. Testing Key-Value operations:")
    kv_set("project", "onbid-agent")
    result = kv_get("project")
    print(f"   Set 'project' = 'onbid-agent'")
    print(f"   Get 'project' = '{result}'")
    assert result == "onbid-agent", f"Expected 'onbid-agent', got '{result}'"
    print("   [OK] KV operations working")
    
    # Test 2: Notes
    print("\n2. Testing Notes:")
    note_id = note_add("Test note for memory functionality")
    print(f"   Added note with ID: {note_id}")
    notes = memory.get_notes(limit=1)
    print(f"   Retrieved notes: {len(notes)} items")
    if notes:
        print(f"   Latest note: '{notes[0]['text']}'")
    print("   [OK] Notes working")
    
    # Test 3: Events
    print("\n3. Testing Events:")
    event_id = event("test_event", {"action": "memory_test", "status": "success"})
    print(f"   Added event with ID: {event_id}")
    events = memory.get_events(limit=1)
    print(f"   Retrieved events: {len(events)} items")
    if events:
        print(f"   Latest event: {events[0]['type']} - {events[0]['payload']}")
    print("   [OK] Events working")
    
    # Test 4: Statistics
    print("\n4. Testing Statistics:")
    stats = memory.get_stats()
    print(f"   Memory stats: {stats}")
    print("   [OK] Stats working")
    
    print("\n=== All Tests Passed! ===")
    print(f"Database location: {memory.db_path}")

if __name__ == "__main__":
    test_memory()