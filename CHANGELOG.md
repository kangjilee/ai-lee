# AI-LEE Changelog

All notable changes to this project will be documented in this file in append-only format.

## [Unreleased]

## [v0.3] - 2025-09-01
### Added
- **Advanced Backup System**: 1-50 slot rotation system with automatic numbering
- **3-Stage Restore System**: preview, extract, and apply modes for safe backup restoration
- **Auto-Backup with Work Summary**: Automatic backup creation with descriptive work messages
- **Backup Index System**: INDEX.md for comprehensive backup tracking and management
- **Safe Restore Patterns**: Protected directories (exports/, memory/, vault/) from accidental overwrites
- **Intelligent Backup Management**: Automatic cleanup and slot rotation for efficient storage

### Technical Improvements
- Enhanced export_backup.py with comprehensive restore functionality
- Automatic backup metadata generation and tracking
- Smart file filtering and selective restore capabilities
- Integration with existing memory and event logging systems

## [v0.2] - 2025-09-01
### Added
- **Persistent Memory System**: SQLite-based long-term memory with kv_get/kv_set/note_add/event functions
- **Self.Patch Guard System**: L2 approval workflow with path restrictions to /extensions and /prompts only
- **Direct Runner Scripts**: Quick launch via scripts/run_runner.bat/sh with complete documentation
- **Enhanced Smoke Tests**: 8/8 tests including memory and patch system verification
- **Advanced Status Dashboard**: Real-time monitoring with backup info, memory stats, and L2 approval tracking
- **Core Protection**: agent_runner.py with controlled self-modification capabilities

## [v0.1] - 2025-09-01
### Added
- Initial project structure setup
- Standard directory tree (workspace/, memory/, vault/, prompts/, extensions/, exports/, evals/, scripts/)
- STATUS.md for progress tracking with auto-update sections
- RUNLOG.md for operation logging
- CHANGELOG.md for version history
- Basic visualization and tracking system foundation