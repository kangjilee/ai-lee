#!/usr/bin/env python3
"""
STATUS.md Auto-Update Generator
Automatically updates the <!--AUTO:BEGIN--> to <!--AUTO:END--> section in STATUS.md
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

def load_tasks():
    """Load tasks from tasks.json"""
    try:
        with open('tasks.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"tasks": [], "stats": {"total": 0, "completed": 0, "in_progress": 0, "pending": 0}}

def get_recent_changes():
    """Get recent file changes (simplified version)"""
    changes = []
    
    # Check for recent files in key directories
    dirs_to_check = ['workspace', 'scripts', 'evals', 'exports', 'prompts', 'extensions']
    for dir_name in dirs_to_check:
        if os.path.exists(dir_name):
            for root, dirs, files in os.walk(dir_name):
                for file in files[-5:]:  # Last 5 files per directory
                    changes.append(f"{root}/{file}")
    
    # Add main files
    main_files = ['STATUS.md', 'RUNLOG.md', 'CHANGELOG.md', 'tasks.json']
    for file in main_files:
        if os.path.exists(file):
            changes.append(file)
    
    return changes[-10:]  # Return last 10 changes

def get_pending_approvals():
    """Get pending L2 approvals (placeholder)"""
    # This would check for any L2 approval requests
    return []

def generate_auto_section():
    """Generate the auto-update section content"""
    tasks_data = load_tasks()
    stats = tasks_data.get('stats', {})
    
    total = stats.get('total', 0)
    completed = stats.get('completed', 0)
    in_progress = stats.get('in_progress', 0)
    pending = stats.get('pending', 0)
    
    progress = int((completed / total * 100)) if total > 0 else 0
    
    recent_changes = get_recent_changes()
    approvals = get_pending_approvals()
    
    today = datetime.now().strftime('%Y-%m-%d')
    
    auto_section = f"""<!--AUTO:BEGIN-->
**Milestone**: v0.1 | **Progress**: {progress}%
**Status**: done: {completed}, doing: {in_progress}, todo: {pending}

### Recent Activity
- [{today}] Created project structure and visualization system
- [{today}] Set up STATUS.md auto-update system

### File Changes (Last 10)
"""
    
    for change in recent_changes:
        auto_section += f"- {change}\n"
    
    auto_section += f"""
### Approvals Required (L2)
"""
    if approvals:
        for approval in approvals:
            auto_section += f"- {approval}\n"
    else:
        auto_section += "- None pending\n"
    
    auto_section += "\n<!--AUTO:END-->"
    
    return auto_section

def update_status_file():
    """Update the STATUS.md file with new auto-generated content"""
    try:
        with open('STATUS.md', 'r', encoding='utf-8') as f:
            content = f.read()
    except FileNotFoundError:
        print("ERROR: STATUS.md not found")
        return False
    
    # Find the auto-update section
    start_marker = "<!--AUTO:BEGIN-->"
    end_marker = "<!--AUTO:END-->"
    
    start_idx = content.find(start_marker)
    end_idx = content.find(end_marker)
    
    if start_idx == -1 or end_idx == -1:
        print("ERROR: Auto-update markers not found in STATUS.md")
        return False
    
    # Replace the auto-update section
    new_auto_section = generate_auto_section()
    new_content = content[:start_idx] + new_auto_section + content[end_idx + len(end_marker):]
    
    # Write back to file
    with open('STATUS.md', 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print("STATUS.md auto-section updated successfully")
    return True

def update_runlog(message):
    """Add entry to RUNLOG.md"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_entry = f"[{timestamp}] UPDATE: {message}\n"
    
    try:
        with open('RUNLOG.md', 'a', encoding='utf-8') as f:
            f.write(log_entry)
        print(f"Added to RUNLOG: {message}")
    except Exception as e:
        print(f"ERROR writing to RUNLOG: {e}")

def main():
    """Main function"""
    if len(sys.argv) > 1 and sys.argv[1] == '--update':
        if update_status_file():
            update_runlog("STATUS.md auto-section updated via gen_status.py --update")
        else:
            sys.exit(1)
    else:
        print("STATUS Generator")
        print("Usage: python gen_status.py --update")
        print("This will update the auto-generated section of STATUS.md")

if __name__ == '__main__':
    main()