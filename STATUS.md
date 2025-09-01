# AI-LEE Project Status

## Overview
- **Project**: AI-LEE Development Environment
- **Version**: v0.1
- **Last Updated**: 2025-09-01

## Progress Tracking

<!--AUTO:BEGIN-->
**Milestone**: v0.1 | **Progress**: 20%
**Status**: done: 1, doing: 1, todo: 3

### Recent Activity
- [2025-09-01] Created project structure and visualization system
- [2025-09-01] Set up STATUS.md auto-update system

### File Changes (Last 10)
- scripts/gen_status.py
- evals/smoke.yaml
- exports/backup-20250901-1309.zip
- STATUS.md
- RUNLOG.md
- CHANGELOG.md
- tasks.json

### Approvals Required (L2)
- None pending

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
├── exports/        (backup exports)
├── evals/          (evaluation tests)
└── scripts/        (utility scripts)
```

## Key Files
- `STATUS.md` - This status file
- `RUNLOG.md` - Execution log
- `CHANGELOG.md` - Version history
- `tasks.json` - Task management
- `scripts/gen_status.py` - Status generator
- `run_evals.py` - Smoke test runner
- `export_backup.py` - Backup system