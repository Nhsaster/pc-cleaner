"""Restore a quarantined pc-cleaner run from its manifest.json."""

import argparse
import json
import shutil
from pathlib import Path


def win_long(path_str: str) -> str:
    p = str(Path(path_str).resolve())
    if len(p) >= 240 and not p.startswith("\\\\?\\"):
        return "\\\\?\\" + p
    return p


def list_runs(quarantine_dir: Path) -> None:
    if not quarantine_dir.exists():
        print(f"Quarantine folder not found: {quarantine_dir}")
        return
    runs = sorted(p.name for p in quarantine_dir.iterdir() if p.is_dir() and (p / "manifest.json").exists())
    if not runs:
        print("No applied runs with manifest.json found.")
        return
    print("Available runs to restore:")
    for r in runs:
        print(f"  - {r}")


def restore_run(quarantine_dir: Path, run_id: str) -> int:
    run_dir = quarantine_dir / run_id
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"Manifest not found: {manifest_path}")
        return 1

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    items = data.get("items", [])
    created_dirs = data.get("created_dirs", [])
    restored, failed = 0, 0

    for item in reversed(items):
        orig = Path(item["original_path"])
        moved_to = Path(item.get("destination_path") or item["quarantine_path"])
        if not moved_to.exists():
            print(f"[SKIP] Missing at destination: {moved_to}")
            failed += 1
            continue
        if orig.exists():
            print(f"[SKIP] Original path already exists: {orig}")
            failed += 1
            continue
        try:
            orig.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(win_long(str(moved_to)), win_long(str(orig)))
            if item.get("paired_original") and item.get("paired_destination"):
                p_orig = Path(item["paired_original"])
                p_dst = Path(item["paired_destination"])
                if p_dst.exists() and not p_orig.exists():
                    p_orig.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(win_long(str(p_dst)), win_long(str(p_orig)))
            restored += 1
        except OSError as exc:
            print(f"[ERR] Failed to restore {moved_to} -> {orig}: {exc}")
            failed += 1

    # Remove empty directories that were created by this run (deepest first)
    removed_dirs = 0
    for d_str in reversed(created_dirs):
        d = Path(d_str)
        try:
            if d.exists() and d.is_dir() and not any(d.iterdir()):
                d.rmdir()
                removed_dirs += 1
        except OSError:
            pass

    print(f"Restore complete for {run_id}: {restored} restored, {removed_dirs} empty folders removed, {failed} skipped/failed.")
    return 0 if failed == 0 else 2


def main() -> int:
    parser = argparse.ArgumentParser(description="Undo a pc-cleaner quarantine run.")
    parser.add_argument("run_id", nargs="?", help="Run ID to restore (e.g. 20261219_200000)")
    parser.add_argument("--list", action="store_true", help="List available runs")
    parser.add_argument("--config", default=str(Path(__file__).with_name("config.json")), help="Path to config.json")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    qdir = Path(cfg.get("quarantine_dir", "C:\\_ToDelete"))

    if args.list or not args.run_id:
        list_runs(qdir)
        return 0
    return restore_run(qdir, args.run_id)


if __name__ == "__main__":
    raise SystemExit(main())
