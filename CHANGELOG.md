# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0] - 2026-12-19
### Added
- `cleaner.py`: Rules-first Windows PC cleaner with dry-run default, SHA-256 duplicate detection, empty-folder and temp cleanup, 30+ day installer quarantine, idle clean-git project junk scan, OneDrive cloud-placeholder skipping, Windows reparse-point skipping, Antigravity path `--discover` and running-check archiving, dedicated Telegram Downloads review section, circuit breakers, Markdown reports, toast notifications, and optional metadata-only AI classification (Ollama / Anthropic env var).
- `sorter.py`: Local smart file sorter targeting Windows main folders (`Documents`, `Pictures`, `Videos`, `Music`, `Downloads/Archives`, `Downloads/Installers`), with optional local-only content peeking (PDF via PyMuPDF, text/markdown/HTML/notebooks/OOXML via stdlib), named topic matching, dynamic keyword clustering that only creates a new subfolder when `> 3` items (`min_cluster_size: 4`), paired HTML + `_files/` moves, collision-safe renaming, and partial/lock file skipping.
- `undo.py`: Full reversible restore from `manifest.json` for both quarantine and sort runs (including paired HTML `_files/` directories and cleanup of newly created empty folders).
- `integrations/antigravity/sidecar.example.json`: Sanitized scheduled automation template for Antigravity (weekly Sunday 20:00 run).
- `config.example.json`: Sanitized template with no personal paths or API keys.
- `tests/test_sorter.py`: Temporary-directory edge-case test suite.
