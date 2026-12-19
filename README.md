# Safe Weekly PC Cleaner & Smart Sorter

A paranoid, **reversible**, rules-first Windows PC cleaner and smart file organizer with built-in **Antigravity** scheduled automation support.

Nothing is ever permanently deleted. Every quarantined file goes to a same-drive quarantine folder (`_ToDelete\<run_id>\`), every sort move targets standard Windows main folders (`Documents`, `Pictures`, `Videos`, `Music`, `Downloads\Archives`, `Downloads\Installers`), and **every move is recorded in `manifest.json`** so `undo.py <run_id>` can reverse an entire run cleanly.

---

## Table of Contents
- [Architecture & Safety Pipeline](#architecture--safety-pipeline)
- [Features](#features)
- [Repository Layout](#repository-layout)
- [Quick Start](#quick-start)
- [Configuration (`config.json`)](#configuration-configjson)
- [Usage](#usage)
- [Antigravity Integration](#antigravity-integration)
- [Windows Task Scheduler Alternative](#windows-task-scheduler-alternative)
- [Privacy & Security](#privacy--security)
- [Testing & Updating](#testing--updating)
- [Troubleshooting](#troubleshooting)

---

## Architecture & Safety Pipeline

Filenames are treated as **untrusted input** (to prevent prompt injection from malicious filenames). An AI model never moves or deletes files directly:

1. **SCAN (plain Python)**: Collects metadata only (`path`, `size`, `mtime`, `ext`, `parent`, `git status`). Uses modified date (`st_mtime`), never NTFS access date. Skips symlinks, Windows junctions/reparse points (e.g. `My Music` / `Ma musique`), OneDrive cloud-only placeholders, `hard_exclusions`, and `keep_list`.
2. **RULES (plain Python)**:
   - Installers/ISOs (`.exe`, `.msi`, `.iso`) older than `installer_age_days` (default `30` days) → quarantine candidate
   - Exact duplicates (grouped by size first, then SHA-256) → quarantine candidate (keeps oldest/shortest path)
   - Empty folders and temp/backup files (`.tmp`, `.temp`, `.bak`, `.old`, `~$*`) older than `min_age_days` (default `14` days) → quarantine candidate
   - Regenerable project junk (`node_modules`, `.venv`, `venv`, `__pycache__`, `dist`, `build`) in projects under `project_roots` idle for `project_idle_days` (default `60` days) with clean `git status` and no unpushed commits → quarantine candidate
3. **OPTIONAL AI CLASSIFY (metadata only)**: Disabled by default. When `ai_backend.enabled` is `true`, sends only metadata (never file contents) in batches to Ollama or Anthropic (`ANTHROPIC_API_KEY` env var). Low-confidence (`< 0.8`) or failed calls fall back safely to `review`.
4. **VALIDATE (plain Python, final authority)**: Enforces `hard_exclusions`, `keep_list`, `min_age_days`, and circuit breakers (`max_files`, `max_gb`, `max_sort_files`).
5. **SORT (`sorter.py`)**: Organizes loose files (not queued for quarantine) from `Desktop`, `Downloads`, and `Telegram Desktop` into Windows main folders using local-only content peeking and `> 3`-item clustering.
6. **EXECUTE & MANIFEST**: Moves files only when `--apply` is passed or `"dry_run": false`. Writes a single `manifest.json` under `<quarantine_dir>\<run_id>\` tracking both quarantine and sort moves plus `created_dirs`.
7. **REPORT & NOTIFY**: Writes a Markdown report under `report_dir` (including a dedicated `Telegram Downloads (>14d)` section, Top 20 largest files, and report-only Top 25 installed apps by size) and shows a Windows notification on applied runs.

---

## Features

- **Dry-run by default** — inspects and writes full Markdown plans without moving anything.
- **Quarantine, never delete** — instant same-drive moves to `C:\_ToDelete\<run_id>\`; purging is always manual.
- **Full Undo (`undo.py`)** — restores both quarantine and sort moves (including paired `.html` + `_files/` folders) and removes newly created empty directories left behind.
- **Smart local folder sorting (`sorter.py`)**:
  - Routes files into Windows main folders: `~/Documents`, `~/Pictures` (`Screenshots` auto-detected), `~/Videos` (`Screen Recordings` auto-detected), `~/Music`, `~/Downloads/Archives`, and `~/Downloads/Installers`.
  - **Local content peeking** (nothing leaves your PC): reads page 1/metadata of PDFs (optional `PyMuPDF`), `<title>` of HTML files, markdown cells of `.ipynb`, first ~2.5 KB of `.txt`/`.md`/`.csv`/code, and XML headers of `.docx`/`.xlsx`/`.pptx`.
  - **Topic + dynamic `> 3` clustering rule**: matches named topics in `config.json`, then dynamically clusters remaining files sharing a meaningful filename keyword. A **new specific subfolder is only created when `>= min_cluster_size` items (default `4`, i.e. more than 3)** match; smaller groups stay directly in their main Windows folder (or an already-existing subfolder).
  - **Paired webpage safety**: moves `page.html` and `page_files/` together atomically.
  - **Safe skips**: leaves `.lnk`/`.url` Desktop shortcuts alone by default (`sort_desktop_shortcuts: false`), skips active downloads (`.crdownload`, `.part`, `.opdownload`), skips lock files (`~$*`, `.~lock.*`), skips files modified within `sort.min_age_days` (default `1` day), and renames on collision (`_2`, `_3`, …) instead of overwriting.
- **Telegram Downloads support** — explicitly scans `~/Downloads/Telegram Desktop` for sorting and prints a dedicated `Telegram Downloads (>14d)` review section.
- **Antigravity-aware** — `--discover` lists candidate Antigravity data folders without guessing; configured `antigravity_paths` are archived as `.zip` (never moved) and only when `Antigravity.exe` is not running.
- **Installed apps (report-only)** — lists the top 25 largest installed apps from the Windows Uninstall registry; never uninstalls anything.

---

## Repository Layout

```text
pc-cleaner/
├── cleaner.py                                   # Main scan/rules/quarantine/report entry point
├── sorter.py                                    # Standalone & integrated smart folder sorter
├── undo.py                                      # Manifest-based undo for quarantine & sort runs
├── config.example.json                          # Sanitized config template (safe to commit)
├── requirements.txt                             # Optional PyMuPDF dependency
├── integrations/
│   └── antigravity/
│       └── sidecar.example.json                 # Sanitized Antigravity weekly automation template
├── tests/
│   └── test_sorter.py                           # Isolated temp-dir tests (zero personal data)
├── CHANGELOG.md
├── .gitignore
├── .gitattributes
└── README.md
```

Local-only files ignored by Git (never commit these):
- `config.json` (your personal paths, `keep_list`, and custom topics)
- `reports/` (contains your filenames and installed apps)
- `_ToDelete/` / `manifest.json` (contains your local paths)
- `sidecar.json` / `.env` / `__pycache__/`

---

## Quick Start

1. **Clone the repo** and create your private local config:
   ```powershell
   Copy-Item config.example.json config.json
   ```
2. *(Optional)* Install `PyMuPDF` for local PDF text peeking:
   ```powershell
   python -m pip install -r requirements.txt
   ```
   *(All other functionality uses only the Python standard library.)*
3. **Edit `config.json`**:
   - Add folders/files you never want touched to `keep_list`.
   - Adjust `sort.topics` to match your own projects or coursework.
   - Keep `"dry_run": true` until you are happy with the generated reports.
4. **Run discovery and a dry-run scan**:
   ```powershell
   python cleaner.py --discover
   python cleaner.py
   ```
5. **Inspect the generated Markdown report** in `./reports/`.

> **Note:** If `python` is not on your `PATH`, use the full path to your interpreter (for example: `C:\Users\<USER>\AppData\Local\Programs\Python\Python313\python.exe`).

---

## Configuration (`config.json`)

Key settings in `config.example.json`:

| Key | Default | Purpose |
| --- | --- | --- |
| `dry_run` | `true` | Report only when `true`. Moving requires `--apply` or `false`. |
| `scan_paths` | Downloads, Documents, Desktop | Directories scanned for cleanup candidates. |
| `project_roots` | `["~/Projects"]` | Roots scanned only for idle clean-git regenerable folders (`node_modules`, `.venv`, etc.). |
| `telegram_downloads_path` | `~/Downloads/Telegram Desktop` | Highlighted in its own report section and included in sorting. |
| `quarantine_dir` | `C:\_ToDelete` | Same-drive destination for quarantined items and `manifest.json`. |
| `antigravity_paths` | `[]` | Populate manually after `--discover` if you want closed-app zip archiving. |
| `keep_list` | `[]` | Substring/path exclusions that neither cleaner nor sorter may touch. |
| `hard_exclusions` | Windows, Program Files, AppData, `.git`, `\Desktop\Projects\` | Non-negotiable protected paths. |
| `min_age_days` | `14` | Minimum file age for quarantine rules. |
| `installer_age_days` | `30` | Minimum age for `.exe`/`.msi`/`.iso` quarantine. |
| `project_idle_days` | `60` | Minimum idle age before cleaning regenerable project folders. |
| `circuit_breaker.max_files` / `max_gb` | `300` / `10` | Aborts quarantine if exceeded. |
| `circuit_breaker.max_sort_files` | `600` | Aborts sorting if exceeded. |
| `sort.min_cluster_size` | `4` | Creates a new subfolder only when `>= 4` items (`> 3`). |
| `sort.min_age_days` | `1` | Leaves brand-new files from today alone unless `--sort-all` is passed. |
| `sort.read_local_content` | `true` | Local-only content inspection (never sent to any API). |
| `sort.sort_desktop_shortcuts` | `false` | Keeps `.lnk`/`.url` icons on Desktop when `false`. |
| `ai_backend.enabled` | `false` | Set `true` for optional metadata-only Ollama or Anthropic classification. |

For Anthropic, set the API key in your environment — **never** paste keys into `config.json`:
```powershell
$env:ANTHROPIC_API_KEY = "your-key-here"
```

---

## Usage

```powershell
# 1. Discover candidate Antigravity data folders (read-only)
python cleaner.py --discover

# 2. Full dry-run (quarantine plan + smart sorting plan + report)
python cleaner.py

# 3. Apply quarantine + smart sorting (writes manifest.json)
python cleaner.py --apply

# 4. Run cleaner without sorting / include files modified today
python cleaner.py --no-sort --apply
python cleaner.py --sort-all --apply

# 5. Run the smart sorter standalone
python sorter.py
python sorter.py --apply
python sorter.py --sort-all --apply

# 6. List and undo past runs (restores quarantined AND sorted files)
python undo.py --list
python undo.py <run_id>
```

---

## Antigravity Integration

This project integrates with Antigravity's built-in **Automations** scheduler so the cleaner runs automatically once a week when Antigravity is open:

1. Copy `integrations/antigravity/sidecar.example.json` to:
   ```text
   %USERPROFILE%\.gemini\config\sidecars\weekly-pc-cleanup\sidecar.json
   ```
2. Replace the placeholders with your own values:
   - `<IANA_TIMEZONE>` — e.g. `Africa/Algiers`, `Africa/Casablanca`, `Europe/Paris`, `UTC`
   - `<PYTHON_EXE>` — full path to `python.exe` (JSON-escaped `\\`)
   - `<REPO_DIR>` — full path to this repo (JSON-escaped `\\`)
   - `<REPO_DIR_FORWARD_SLASHES>` — same path using `/` for the `file:///` URI
3. Open Antigravity's **Automations** dashboard and enable **Weekly PC Cleanup**.
4. Verify the pre-scoped permissions match only:
   - `command(<PYTHON_EXE> <REPO_DIR>\cleaner.py)`
   - `read_file(<REPO_DIR>\reports)`
   Any other non-approved command is auto-denied by Antigravity.

The default cron (`0 20 * * 0`) triggers every **Sunday at 8:00 PM** when Antigravity is open. Keep `"dry_run": true` in `config.json` for your first few weekly runs, review the generated summary in the conversation, and only switch to `"dry_run": false` once you trust the rules.

---

## Windows Task Scheduler Alternative

If you prefer running without Antigravity open (including missed-start catch-up):

```powershell
$python = (Get-Command python).Source
$script = "C:\path\to\pc-cleaner\cleaner.py"
$action = New-ScheduledTaskAction -Execute $python -Argument "`"$script`""
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 20:00
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive
Register-ScheduledTask -TaskName "Weekly-PC-Cleaner" -Action $action -Trigger $trigger -Settings $settings -Principal $principal
```

Test it immediately with:
```powershell
Start-ScheduledTask -TaskName "Weekly-PC-Cleaner"
```

---

## Privacy & Security

- **No personal data in Git**: `config.json`, `reports/`, `_ToDelete/`, `manifest.json`, `.env`, and active `sidecar.json` are gitignored. Commit only sanitized templates (`*.example.json`).
- **No content exfiltration**: Local content peeking (`fitz`, text/HTML/notebook/OOXML readers) runs strictly offline. If `ai_backend.enabled` is turned on, only file metadata (`path`, `size`, `modified`, `ext`, `parent`) is sent.
- **Prompt-injection mitigation**: The AI prompt explicitly treats filenames as untrusted data, and deterministic Python validation rejects any suggestion that violates safety rules.
- **Before every push**, run a quick secret/PII check:
  ```powershell
  git diff --cached
  git status
  ```

---

## Testing & Updating

Run the isolated edge-case test suite after any edit (uses a temporary directory; never touches your real files):

```powershell
python -m unittest discover -s tests -v
```

Recommended update workflow:
1. Edit code or `config.example.json` (keep personal rules in gitignored `config.json`).
2. Run `python -m unittest discover -s tests -v`.
3. Run `python cleaner.py` (dry-run) and inspect the new report in `reports/`.
4. Update `CHANGELOG.md` and commit with a clear message.

---

## Troubleshooting

- **`python` is not recognized**: Use the full path to `python.exe` (e.g. under `%LOCALAPPDATA%\Programs\Python\Python3xx\python.exe`).
- **Circuit breaker tripped**: Expected when a folder like `Desktop\Projects` contains many compiled binaries or build artifacts. Add it to `hard_exclusions` or `keep_list` in `config.json`.
- **PDF content peeking not working**: Install optional `PyMuPDF` (`pip install -r requirements.txt`). Without it, `sorter.py` falls back smoothly to filename + text/HTML/notebook/OOXML hints.
- **Undo says destination already exists**: A newer file now occupies the original path; `undo.py` skips it instead of overwriting so nothing is lost.
- **GitHub email privacy**: Before pushing to a public GitHub repo, consider setting a repo-local noreply author email:
  ```powershell
  git config user.email "<id>+<username>@users.noreply.github.com"
  ```
