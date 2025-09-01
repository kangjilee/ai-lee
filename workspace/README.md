# AI-LEE Agent Workspace

Welcome to the AI-LEE intelligent agent development environment.

## Quick Start

### Direct Runner Usage

The fastest way to run AI-LEE is using the direct runner scripts:

#### Windows
```batch
# From project root
scripts\run_runner.bat
```

#### Linux/macOS
```bash
# From project root
./scripts/run_runner.sh
```

These scripts will launch the agent runner with the following default settings:
- **Base URL**: `http://127.0.0.1:1234/v1`
- **Model**: `openai/gpt-oss-20b`

### Manual Usage

You can also run the agent directly with custom parameters:

```bash
python agent_runner.py --base-url http://127.0.0.1:1234/v1 --model openai/gpt-oss-20b
```

#### Available Options

- `--base-url`: API endpoint URL (default: http://127.0.0.1:1234/v1)
- `--model`: Model to use (default: openai/gpt-oss-20b)

## Features

### Persistent Memory System
- SQLite-based long-term memory storage
- Key-value storage: `kv_get(key)`, `kv_set(key, value)`
- Notes system: `note_add(text)`
- Event logging: `event(type, payload)`

### Self-Modification System
- Controlled patch system with approval levels
- Path guards protecting core files
- Only `/extensions` and `/prompts` directories allowed
- L2 approval required for sensitive changes

### Extension Architecture
- Modular extension system in `/extensions/` directory
- Auto-loading of Python extensions
- Memory extension pre-loaded

## Development

### Testing
```bash
# Test memory functionality
python scripts/test_memory.py

# Test patch system
python scripts/test_patch.py

# Run smoke tests
python run_evals.py
```

### Backup & Export
```bash
# Create backup
python export_backup.py
```

### Status Monitoring
```bash
# Generate status report
python scripts/gen_status.py
```

## Security

- Core files (`agent_runner.py`, `run_evals.py`, `export_backup.py`) are protected from patches
- Path traversal protection
- Approval system for sensitive modifications
- All patch operations logged in memory system

## Prerequisites

- Python 3.7+
- SQLite (included with Python)
- API server running at configured endpoint

## Project Structure

```
ai-lee/
├── agent_runner.py          # Core agent runner
├── extensions/              # Extension modules
│   └── memory.py           # Persistent memory system
├── prompts/                # System prompts
├── scripts/                # Utility scripts
│   ├── run_runner.bat      # Windows runner
│   ├── run_runner.sh       # Unix runner
│   └── test_*.py          # Test scripts
├── memory/                 # Memory database storage
├── vault/                  # Patch queue and sensitive data
└── workspace/              # Development workspace
```

## Support

For issues or questions, refer to the project documentation or check system status with `python scripts/gen_status.py`.