"""Prove the bundled runtime cannot silently supply old backend code."""
from pathlib import Path
import tempfile
import unittest
from scripts.finish_install import verify_installed_source
from tools.package_contract import source_entries, package_versions


class InstalledCodeTests(unittest.TestCase):
    def test_wrong_or_extra_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / 'example'
            pkg.mkdir()
            module = pkg / 'codec.py'
            entries = {'components/dop_b/src/example/codec.py': b'current'}
            for data in (None, b'old', b'current'):
                if data is not None:
                    module.write_bytes(data)
                if data == b'current':
                    verify_installed_source(pkg, 'dop_b', entries)
                    (pkg / 'unexpected.py').write_bytes(b'extra')
                with self.assertRaises(ValueError):
                    verify_installed_source(pkg, 'dop_b', entries)

    def test_stale_version_rejected(self):
        entries = source_entries()
        entries['components/dop_b/pyproject.toml'] = b'[project]\nversion="0.0.0"\n'
        with self.assertRaises(ValueError):
            package_versions(entries)
