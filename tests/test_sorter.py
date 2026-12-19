"""Isolated edge-case tests for sorter.py and undo.py (uses only temporary folders)."""

import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sorter  # noqa: E402
import undo  # noqa: E402


class TestSorterAndUndo(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="pcclean_unit_"))
        self.desk = self.tmp / "Desktop"
        self.docs = self.tmp / "Documents"
        self.pics = self.tmp / "Pictures"
        self.dl = self.tmp / "Downloads"
        self.vids = self.tmp / "Videos"
        self.mus = self.tmp / "Music"
        self.quar = self.tmp / "_ToDelete"
        for d in (self.desk, self.docs, self.pics, self.dl, self.vids, self.mus, self.quar):
            d.mkdir()
        self.old_ts = time.time() - 3 * 86400

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_old_file(self, path: Path, content: str = "x") -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        os.utime(path, (self.old_ts, self.old_ts))
        return path

    def base_cfg(self, keep_list: list[str] | None = None) -> dict:
        return {
            "dry_run": True,
            "quarantine_dir": str(self.quar),
            "keep_list": keep_list or [],
            "hard_exclusions": [],
            "sort": {
                "enabled": True,
                "min_cluster_size": 4,
                "min_age_days": 1,
                "sort_sources": [str(self.desk), str(self.dl)],
                "main_folders": {
                    "documents": str(self.docs),
                    "pictures": str(self.pics),
                    "videos": str(self.vids),
                    "music": str(self.mus),
                    "archives": str(self.dl / "Archives"),
                    "installers": str(self.dl / "Installers"),
                },
                "sort_desktop_shortcuts": False,
                "read_local_content": True,
                "skip_files": ["desktop.ini"],
                "topics": {},
            },
        }

    def test_clustering_collision_html_pair_and_undo(self) -> None:
        # 4 files sharing dynamic keyword 'rocket' (>3 -> creates Documents/Rocket/)
        for i in range(4):
            self.make_old_file(self.dl / f"rocket_calc_{i}.txt", "propulsion")
        # 2 files sharing keyword 'recipe' (<=3 -> placed directly in Documents/)
        self.make_old_file(self.dl / "recipe_pasta.txt", "flour")
        self.make_old_file(self.dl / "recipe_soup.txt", "salt")
        # Paired HTML + _files dir on Desktop
        self.make_old_file(self.desk / "saved_page.html", "<html><head><title>Portal</title></head></html>")
        self.make_old_file(self.desk / "saved_page_files" / "style.css", "body{}")
        # Existing file causing collision in Documents/
        self.make_old_file(self.docs / "recipe_pasta.txt", "existing pasta")
        # Protected/skipped files
        kept = self.make_old_file(self.dl / "keepme_file.txt", "precious")
        (self.dl / "fresh_today.txt").write_text("editing", encoding="utf-8")
        self.make_old_file(self.dl / "movie.mp4.crdownload", "partial")

        cfg = self.base_cfg(keep_list=[str(kept)])
        plan, _warnings, _summary = sorter.plan_sorting(cfg, time.time())
        self.assertEqual(len(plan), 7)

        moved, errors, created = sorter.execute_sorting(plan, cfg, "testrun")
        self.assertEqual(errors, [])
        self.assertEqual(len(moved), 7)
        self.assertTrue((self.docs / "Rocket").is_dir())
        self.assertEqual(len(list((self.docs / "Rocket").iterdir())), 4)
        self.assertEqual((self.docs / "recipe_pasta.txt").read_text(encoding="utf-8"), "existing pasta")
        self.assertEqual((self.docs / "recipe_pasta_2.txt").read_text(encoding="utf-8"), "flour")
        self.assertTrue((self.docs / "saved_page.html").exists())
        self.assertTrue((self.docs / "saved_page_files" / "style.css").exists())
        self.assertTrue(kept.exists())
        self.assertTrue((self.dl / "fresh_today.txt").exists())
        self.assertTrue((self.dl / "movie.mp4.crdownload").exists())

        run_dir = self.quar / "testrun"
        run_dir.mkdir(parents=True)
        (run_dir / "manifest.json").write_text(
            json.dumps({"run_id": "testrun", "items": moved, "created_dirs": created}),
            encoding="utf-8",
        )
        rc = undo.restore_run(self.quar, "testrun")
        self.assertEqual(rc, 0)
        self.assertFalse((self.docs / "Rocket").exists())
        self.assertTrue((self.dl / "rocket_calc_0.txt").exists())
        self.assertTrue((self.desk / "saved_page.html").exists())
        self.assertTrue((self.desk / "saved_page_files" / "style.css").exists())
        self.assertEqual((self.docs / "recipe_pasta.txt").read_text(encoding="utf-8"), "existing pasta")
        self.assertFalse((self.docs / "recipe_pasta_2.txt").exists())

    def test_sanitize_folder_name_blocks_traversal(self) -> None:
        self.assertNotIn("..", sorter.sanitize_folder_name("../../Windows/System32"))
        self.assertNotIn("/", sorter.sanitize_folder_name("a/b\\c:d*e?f"))


if __name__ == "__main__":
    unittest.main()
