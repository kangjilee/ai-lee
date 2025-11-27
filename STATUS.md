# AI-LEE Project Status

## Overview
- **Project**: AI-LEE Development Environment
- **Version**: v0.4
- **Last Updated**: 2025-09-04
- **Repository Size**: 25MB
- **Total Commits**: 27

## Progress Tracking

<!--AUTO:BEGIN-->
**Milestone**: v0.2 | **Progress**: 100%
**Status**: done: 8, doing: 0, todo: 0

### Recent Activity
- [2025-11-27] Implemented persistent memory system (SQLite)
- [2025-11-27] Added self.patch system with L2 approval guards
- [2025-11-27] Created direct runner scripts for quick launch

### System Status
- **Latest Backup**: backup-50-20250904-0035-시스템 테스트.zip (0.1MB, 2025-09-04 00:35)
- **Memory System**: KV: 9, Notes: 30, Events: 276
- **Approvals Pending**: 1 L2 items

### File Changes (Last 10)
- extensions/http_fetch.py
- extensions/memory.py
- extensions/test.py
- extensions\__pycache__/http_fetch.cpython-312.pyc
- extensions\__pycache__/memory.cpython-312.pyc
- extensions\__pycache__/test.cpython-312.pyc
- STATUS.md
- RUNLOG.md
- CHANGELOG.md
- tasks.json

### Approvals Required (L2)
- prompts/system.md (L2)

<!--AUTO:END-->

## Manual Updates Section
Add your manual notes and updates here. This section is not auto-generated.

## Directory Structure
```
ai-lee/
├── agent_runner.py (core - do not modify)
├── workspace/       (main development area)
├── memory/         (persistent storage)
├── vault/          (secure storage)
├── prompts/        (prompt templates)
├── extensions/     (custom extensions)
├── exports/        (backup exports with 1-50 slot system)
├── evals/          (evaluation tests)
└── scripts/        (utility scripts)
```

## Ready Commands

### Quick Launch (Direct Runner)
```bash
# Windows
scripts\run_runner.bat

# Linux/macOS  
./scripts/run_runner.sh
```

### Development Commands
```bash
# Test memory system
python scripts/test_memory.py

# Test patch system
python scripts/test_patch.py

# Run all evaluations
python run_evals.py

# Generate status update
python scripts/gen_status.py

# Create backup
python export_backup.py

# Advanced backup operations
python export_backup.py --status
python export_backup.py --list
```

## Key Files
- `STATUS.md` - This status file
- `RUNLOG.md` - Execution log (updated with v0.3 records)
- `CHANGELOG.md` - Version history (v0.3 added)
- `tasks.json` - Task management
- `scripts/gen_status.py` - Status generator
- `run_evals.py` - Smoke test runner
- `export_backup.py` - Advanced backup and restore system
- `agent_runner.py` - Core agent with self-patch system