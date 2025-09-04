# AI-LEE Project Status

## Overview
- **Project**: AI-LEE Development Environment
- **Version**: v0.4
- **Last Updated**: 2025-09-04
- **Repository Size**: 25MB
- **Total Commits**: 27

## Progress Tracking

<!--AUTO:BEGIN-->
**Milestone**: v0.4 | **Progress**: 100%
**Status**: Repository Cleanup v2 Complete | Snapshot System Active

### Recent Major Updates (2025-09-04)
- [21:37] **백업 & 상세 요약 생성** - backup-20250904-213651.tgz 생성
- [21:28] **릴리즈/스냅샷 오퍼레이터 완료** - 3개 URL 업로드 성공
- [20:04] **대청소 v2 완료** - exports 정리, 자동화 스크립트 8개 추가
- [20:04] **테스트 시스템 정리** - 8개 파일 아카이브, 스모크 테스트 중심화

### 현재 릴리즈 정보
- **스냅샷 브랜치**: https://github.com/kangjilee/ai-lee-code-snapshots/tree/snap-20250904-212845
- **전체 코드 Gist**: https://gist.github.com/kangjilee/22dfb429e91e96f5a62a559e7a0d46a6
- **최근 패치 Gist**: https://gist.github.com/kangjilee/a94bf68ae8967f5da2f83061c16195aa

### System Status
- **최신 백업**: backup-20250904-213651.tgz (2025-09-04 21:36)
- **Git Hook 시스템**: 트리거 기반 전환 완료 (자동 실행 → 태그 기반)
- **exports 정리**: 100+ 파일 → 10개 백업만 보존
- **Memory System**: KV: 7, Notes: 3, Events: 168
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