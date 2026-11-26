"""Synthetic regression cases for thumbnail-less DPS and unchanged-source save."""
import gzip
import hashlib
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from test_native import synthetic_file
from universal_hmi.errors import HmiError
from universal_hmi.native import NativeAdapter
from universal_hmi.native.codec import Envelope
from universal_hmi.native.records import Document
from universal_hmi.native.resources import ResourceTables
from universal_hmi.service import FileService

FAMILY = "delta_dopsoft2"
# Original fixtures only. The marker and size field are native format constants.
MARKER = b"Delta-HMI Screen Editor DOP V1010\t   "


def bare_file(body, *, marker=MARKER, size=None):
    prefix = marker + struct.pack("<I", len(body) if size is None else size)
    return gzip.compress(prefix + bytes(byte ^ 0x64 for byte in body), mtime=0)


class ThumbnailLessDpsTests(unittest.TestCase):
    def test_preserves_length_framed_logo_and_emits_same_container_kind(self):
        existing = Envelope.decode(synthetic_file(FAMILY), FAMILY)
        blob = b"\0\n\r\n[Screen]\r\n\xff"
        logo = b"CustomerLogoSize=" + str(len(blob)).encode() + b"\r\n" + blob + b"\r\n"
        body = existing.body.replace(b"[Application]\r\n", b"[Application]\r\n" + logo, 1)
        original = bare_file(body)
        adapter = NativeAdapter(original, FAMILY)
        record = adapter.application.one("CustomerLogoSize")
        self.assertEqual(record.blob, blob)
        self.assertEqual(record.raw, logo)
        self.assertEqual(len(adapter.inspect()["screens"]), 1)
        self.assertEqual(adapter.document.bytes(), body)
        self.assertEqual(adapter.apply([], {}), original)
        for setter, value in ((record.set_value, b"0"), (record.set_text, "text")):
            with self.subTest(setter=setter), self.assertRaises(HmiError) as failure:
                setter(value)
            self.assertEqual(failure.exception.code, "NATIVE_OPAQUE_FIELD")
        changed = body.replace(b"Unknown=untouched", b"Unknown=longer value")
        saved = adapter.envelope.encode(changed)
        self.assertTrue(saved.startswith(b"\x1f\x8b"))
        decoded = Envelope.decode(saved, FAMILY)
        self.assertEqual(decoded.thumbnail, b"")
        self.assertEqual(decoded.declared_body_length(), len(changed))
        self.assertEqual(decoded.body, changed)

    def test_rejects_wrong_family_corrupt_member_and_unobserved_prefix(self):
        body = b"[Application]\r\n"
        source = bare_file(body)
        for data, family, code in (
            (source, "delta_diascreen", "NATIVE_HEADER"),
            (source[:-1], FAMILY, "NATIVE_GZIP"),
            (source + source, FAMILY, "NATIVE_GZIP"),
            (bare_file(body, marker=b"X" * 37), FAMILY, "NATIVE_PAYLOAD"),
            (bare_file(body, size=len(body) + 1), FAMILY, "NATIVE_PAYLOAD"),
        ):
            with self.subTest(code=code), self.assertRaises(HmiError) as failure:
                Envelope.decode(data, family)
            self.assertEqual(failure.exception.code, code)

    def test_logo_requires_exact_byte_count_and_trailing_crlf(self):
        for body in (b"CustomerLogoSize=4\r\nA", b"CustomerLogoSize=1\r\nAB\r\n"):
            with self.subTest(body=body), self.assertRaises(HmiError) as failure:
                Document.parse(b"[Application]\r\n" + body)
            self.assertEqual(failure.exception.code, "NATIVE_FRAME")

    def test_early_device_table_is_observable_without_relaxing_mutation_parser(self):
        base = Envelope.decode(synthetic_file(FAMILY), FAMILY).body.split(b"[SubMacro]", 1)[0]
        tail = (b"[Alarm]\r\nAlarmCount=2\r\nAlarmEnable001=1\r\n"
                b"[SysMessage]\0\0\0\r\n[DeviceTable]\r\nDisplayLength=0\r\n"
                b"[Background]\r\n[CWPFile]\r\nOpaque")
        source = NativeAdapter(bare_file(base + tail), FAMILY)
        resources = source.inspect()["resources"]
        self.assertEqual(resources["status"], "PARTIAL_RESOURCE_FRAMING")
        self.assertEqual(resources["enabled_entry_count"], 1)
        self.assertEqual(resources["suffix_framing"]["unsupported"], "CWPFile")
        self.assertEqual(source.document.tail, tail)
        with self.assertRaises(HmiError) as failure:
            ResourceTables.parse(tail)
        self.assertEqual(failure.exception.code, "RESOURCE_ORDER")


class UnchangedSourceCopyTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        registry = self.workspace / "profiles"
        registry.mkdir()
        profile = {"id": "example", "family": FAMILY, "model": "Example", "model_id": "SYNTHETIC",
                   "editor_version": "0.0", "resolution": [100, 80], "driver": "UNVERIFIED",
                   "capabilities": {}, "numeric_types": [], "native_schema": {"qualified": False}}
        (registry / "example.json").write_text(json.dumps(profile), encoding="utf8")
        self.source = self.workspace / "source.dps"
        self.original = bare_file(Envelope.decode(synthetic_file(FAMILY), FAMILY).body)
        self.source.write_bytes(self.original)
        self.service = FileService(self.workspace, registry)
        opened = self.service.open_project("example", "source.dps")
        self.session, self.inventory = opened["session_id"], opened["inventory"]

    def test_explicit_copy_is_exact_and_leaves_an_independent_reopenable_file(self):
        receipt = self.service.save_as(self.session, "review/copy.dps", source_copy=True)
        output = self.workspace / "review/copy.dps"
        self.assertEqual(output.read_bytes(), self.original)
        self.assertEqual(receipt["sha256"], hashlib.sha256(self.original).hexdigest())
        self.assertEqual(receipt["purpose"], "UNCHANGED_SOURCE_COPY")
        self.assertTrue(receipt["byte_equal"])
        reopened = self.service.open_project("example", "review/copy.dps")
        self.assertEqual(reopened["inventory"], self.inventory)
        self.assertIsNone(self.service.diff(self.session)["candidate_sha256"])

    def test_does_not_overwrite_or_bypass_candidate_mode_and_detects_changed_source(self):
        output = self.workspace / "old.dps"
        output.write_bytes(b"previous revision")
        for path, kwargs, code in (
            ("new.dps", {}, "NOT_APPLIED"),
            ("source.dps", {"source_copy": True}, "SOURCE_OVERWRITE"),
            ("old.dps", {"source_copy": True}, "OUTPUT_EXISTS"),
            ("new.dpa", {"source_copy": True}, "OUTPUT_FORMAT"),
            ("../new.dps", {"source_copy": True}, "PATH"),
        ):
            with self.subTest(code=code), self.assertRaises(HmiError) as failure:
                self.service.save_as(self.session, path, **kwargs)
            self.assertEqual(failure.exception.code, code)
        self.assertEqual(output.read_bytes(), b"previous revision")
        self.assertEqual(self.source.read_bytes(), self.original)
        self.source.write_bytes(b"changed")
        with self.assertRaises(HmiError) as failure:
            self.service.save_as(self.session, "new.dps", source_copy=True)
        self.assertEqual(failure.exception.code, "SOURCE_CHANGED")
        self.assertFalse((self.workspace / "new.dps").exists())
