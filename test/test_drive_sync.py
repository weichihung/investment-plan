import importlib.util
import io
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("drive_sync", ROOT / "scripts/sync-drive-workbook.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class DriveSyncTests(unittest.TestCase):
    def item(self, name, modified, mime=None):
        return {
            "id": name,
            "name": name,
            "modifiedTime": modified,
            "mimeType": mime or MODULE.EXCEL_MIME,
        }

    def test_selects_latest_matching_excel_only(self):
        items = [
            self.item("投資試算表_old.xlsx", "2026-12-01T00:00:00Z"),
            self.item("投資試算表_new.xlsx", "2026-12-03T00:00:00Z"),
            self.item("other.xlsx", "2026-12-04T00:00:00Z"),
            self.item("投資試算表_fake.xlsx", "2026-12-05T00:00:00Z", "text/plain"),
        ]
        self.assertEqual(MODULE.select_workbook(items)["name"], "投資試算表_new.xlsx")

    def test_rejects_ambiguous_latest_files(self):
        items = [
            self.item("投資試算表_a.xlsx", "2026-12-03T00:00:00Z"),
            self.item("投資試算表_b.xlsx", "2026-12-03T00:00:00Z"),
        ]
        with self.assertRaisesRegex(ValueError, "share the latest"):
            MODULE.select_workbook(items)

    def test_rejects_missing_matching_file(self):
        with self.assertRaisesRegex(ValueError, "No matching"):
            MODULE.select_workbook([self.item("other.xlsx", "2026-12-03T00:00:00Z")])

    def test_reads_last_imported_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            core = Path(directory) / "core.js"
            core.write_text('"sourceSha256": "' + "a" * 64 + '"', encoding="utf-8")
            self.assertEqual(MODULE.imported_sha256(core), "a" * 64)

    def test_rejects_non_excel_and_expanded_archive(self):
        with self.assertRaises(zipfile.BadZipFile):
            MODULE.validate_xlsx(b"not a workbook")
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", b"<Types/>")
            archive.writestr("xl/worksheets/sheet1.xml", b"x" * 2048)
        previous_limit = MODULE.MAX_UNCOMPRESSED_BYTES
        try:
            MODULE.MAX_UNCOMPRESSED_BYTES = 1024
            with self.assertRaisesRegex(ValueError, "expands beyond"):
                MODULE.validate_xlsx(stream.getvalue())
        finally:
            MODULE.MAX_UNCOMPRESSED_BYTES = previous_limit


if __name__ == "__main__":
    unittest.main()
