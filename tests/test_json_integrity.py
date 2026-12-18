import unittest
from tempfile import TemporaryDirectory

from services.file_manager import FileManager


class RegistryJSONTests(unittest.TestCase):
    def test_ambiguous_records_are_rejected_without_rewriting(self):
        with TemporaryDirectory() as folder:
            manager = FileManager(folder)
            path = manager.data_dir / "orbitops.json"
            for record in ('{"fuel":20,"fuel":70}', '{"fuel":NaN}',
                           '{"fuel":Infinity}', '{"fuel":-Infinity}', '{"fuel":1e999}'):
                with self.subTest(record=record):
                    source = f'[{record}]'
                    path.write_text(source, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        manager.load_json(path.name)
                    self.assertEqual(path.read_text(encoding="utf-8"), source)

    def test_fields_can_repeat_in_separate_records(self):
        with TemporaryDirectory() as folder:
            manager = FileManager(folder)
            rows = [{"fuel": 12.5}, {"fuel": 70}]
            manager.save_json("registry.json", rows)
            self.assertEqual(manager.load_json("registry.json"), rows)
