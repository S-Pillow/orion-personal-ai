"""Exercise the staging boundary without a vendor install or a running service."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[2] / "scripts/iai/stage_wake_330.py"
spec = importlib.util.spec_from_file_location("stage_wake_330", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

DOCTOR = b'''def signal():
    try:
        tmp = path.with_name(path.name + ".doctor.tmp")
        tmp.rename(path)
    except OSError as e:
        return False, f"wake.signal write failed: {e}"

def _wake_parked_engine():
    while True:
        if socket_path.exists():
            return True

def unrelated():
    return socket_path.exists()
'''.replace(b"\n", b"\r\n")
WRAPPER = b"function defaultSocketReachable(socketPath) {\n  return original;\n}\n"


class StagingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.package = self.root / "source"
        self.dest = self.root / "stage"
        self.original = {mod.DOCTOR: DOCTOR, mod.WRAPPER: WRAPPER}
        for name, data in self.original.items():
            path = self.package / name
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
        self.fixture = {k: hashlib.sha256(v).hexdigest() for k, v in self.original.items()}

    def test_exact_sources_only(self):
        with self.assertRaises(ValueError):
            mod.stage(self.package, self.dest)
        with patch.dict(mod.BASE, self.fixture):
            (self.package / mod.WRAPPER).write_bytes(WRAPPER + b"// drift")
            with self.assertRaises(ValueError):
                mod.stage(self.package, self.dest)
        self.assertFalse(self.dest.exists())

    def test_unique_anchors(self):
        for text in ("absent", "target target"):
            with self.assertRaises(ValueError):
                mod.change_once(text, "target", "candidate")

    def test_stage_only_and_no_overwrite(self):
        with patch.dict(mod.BASE, self.fixture):
            with self.assertRaises(ValueError):
                mod.stage(self.package, self.package / "nested")
            mod.stage(self.package, self.dest)
            with self.assertRaises(FileExistsError):
                mod.stage(self.package, self.dest)
        for name, data in self.original.items():
            self.assertEqual((self.package / name).read_bytes(), data)
        doctor = (self.dest / mod.DOCTOR).read_bytes()
        self.assertIn(b"tmp.replace(path)", doctor)
        self.assertIn(b"_socket_status_probe", doctor)
        self.assertTrue(doctor.endswith(b"return socket_path.exists()\r\n"))
        self.assertNotIn(b"\n", doctor.replace(b"\r\n", b""))
        wrapper = (self.dest / mod.WRAPPER).read_bytes()
        self.assertIn(b"authenticateConnection(socket, target)", wrapper)
        self.assertIn(b"return original;", wrapper)
        self.assertNotIn(b"\r", wrapper)
