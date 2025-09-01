#!/usr/bin/env python3
"""
STATUS.md Auto-Update Generator
Automatically updates the <!--AUTO:BEGIN--> to <!--AUTO:END--> section in STATUS.md
"""

import json
import os
import sys
import glob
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
    """Get pending L2 approvals from patch queue"""
    approvals = []
    queue_dir = "vault/patch_queue"
    
    if not os.path.exists(queue_dir):
        return approvals
        
    try:
        for filename in os.listdir(queue_dir):
            if filename.endswith('.json'):
                with open(os.path.join(queue_dir, filename)) as f:
                    patch = json.load(f)
                    if patch.get('approval_level') == 'L2':
                        approvals.append(f"{patch['file_path']} (L2)")
    except Exception as e:
        print(f"Warning: Error reading patch queue: {e}")
    
    return approvals

def get_latest_backup():
    """Get latest backup information"""
    backup_pattern = "exports/backup-*.zip"
    backups = glob.glob(backup_pattern)
    
    if not backups:
        return "No backups found"
    
    # Sort by filename (includes timestamp)
    latest = sorted(backups)[-1]
    try:
        stat = os.stat(latest)
        size_mb = stat.st_size / (1024 * 1024)
        mod_time = datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M')
        return f"{os.path.basename(latest)} ({size_mb:.1f}MB, {mod_time})"
    except:
        return os.path.basename(latest)

def get_memory_stats():
    """Get memory system statistics"""
    try:
        # Try to import and get stats from memory system
        sys.path.insert(0, 'extensions')
        from memory import memory
        stats = memory.get_stats()
        return f"KV: {stats['kv_pairs']}, Notes: {stats['notes']}, Events: {stats['events']}"
    except Exception:
        # Fallback to checking if DB exists
        if os.path.exists('memory/long_term.sqlite'):
            stat = os.stat('memory/long_term.sqlite')
            return f"DB exists ({stat.st_size} bytes)"
        return "Not initialized"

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
    latest_backup = get_latest_backup()
    memory_stats = get_memory_stats()
    
    today = datetime.now().strftime('%Y-%m-%d')
    
    auto_section = f"""<!--AUTO:BEGIN-->
**Milestone**: v0.2 | **Progress**: {progress}%
**Status**: done: {completed}, doing: {in_progress}, todo: {pending}

### Recent Activity
- [{today}] Implemented persistent memory system (SQLite)
- [{today}] Added self.patch system with L2 approval guards
- [{today}] Created direct runner scripts for quick launch

### System Status
- **Latest Backup**: {latest_backup}
- **Memory System**: {memory_stats}
- **Approvals Pending**: {len(approvals)} L2 items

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