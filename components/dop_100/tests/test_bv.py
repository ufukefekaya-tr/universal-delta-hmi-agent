# SPDX-License-Identifier: Apache-2.0
"""Synthetic BV source and negative tests. No customer data or vendor assets."""
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_resource_bank_surface import synthetic_walk_fixture
from universal_diascreen_hmi.extended import native_resource_intake as resources
from universal_diascreen_hmi.extended.common import Error, canonical, sha
from universal_diascreen_hmi.extended.hmi4_bootstrap import Project
from universal_diascreen_hmi.extended.hmi4_inspect import contract_rows, endpoint, element_hash
from universal_diascreen_hmi.extended.hmi4_service import Service
from universal_diascreen_hmi.extended.hmi4_transaction import build
from universal_diascreen_hmi.extended.source_intake import intake


def source():
    sample, _, opaque = synthetic_walk_fixture()
    q = Project(sample)
    data = q.file.payload.replace(b'ModelName=268502788', b'ModelName=268502787')
    data = data.replace(b'PanelName=DOP-107EV', b'PanelName=DOP-107BV 65536 Colors\r\n'
                        b'CommName0=TestBus\r\nDefPLCStationNr0=4\r\nInterface0=0\r\nControllerName0=Delta DVP PLC')
    data = data.replace(b'Type=1\r\nSubType=3\r\n', b'Type=11\r\nSubType=1\r\n'
                        b'MaxItemCount=1000\r\nFieldFontSize=12\r\nFunctionKeyW=60\r\n', 1)
    data = data.replace(b'AlarmCount=0\r\n', b'AlarmCount=16\r\nAlarmEnable001=1\r\n'
                        b'AlarmEnable002=0\r\nwMessageLen001-000=4\r\nA\0\0\0\r\n')
    data = data.replace(b'ReadAlarmVar=0\r\n', b'ReadAlarmVar={TestBus}4@M16\r\n')
    data = data.replace(b'ReadAlarmLink=0\r\n', b'ReadAlarmLink=1\r\n')
    data = data.replace(b'ContinueAddr=0\r\n', b'ContinueAddr=1\r\n')
    data = data.replace(b'ReadVar=DIA_TAG@{Link1}0.Main.Trigger\r\n',
                        b'ReadVar={TestBus}4@X15\r\nReadLink=1\r\n')
    thumb = bytearray(48298)
    thumb[:54] = sample[:54]
    struct.pack_into('<I', thumb, 2, len(thumb))
    struct.pack_into('<iiHH', thumb, 18, 163, 98, 1, 24)
    struct.pack_into('<I', thumb, 34, len(thumb)-54)
    return bytes(thumb) + q.file.encode(data)[len(q.file.thumbnail):], opaque


class BVTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, opaque = source()
        cls.q = Project(cls.raw)
        sentinel = patch.object(resources, 'SYS_SHA', sha(opaque))
        sentinel.start()
        cls.addClassCleanup(sentinel.stop)

    def profile(self):
        return intake(self.raw, sha(self.raw), 'TestBus', 4)['profile']

    def test_slot_zero_and_alarm_owner(self):
        p = self.profile()
        self.assertEqual((p['model_name'], p['station']), ('268502787', 4))
        self.assertEqual(endpoint(self.q)['slot'], 0)
        self.assertIsNone(endpoint(self.q)['ip'])
        self.assertEqual(len(self.q.pages), 2)
        self.assertEqual(self.q.index.number(self.q.element(1, 10).section, 'FieldFontSize'), 12)

    def test_wrong_context_or_tail_refused(self):
        for key, changed in [(b'FieldFontSize=12', b'FieldFontSize=11'),
                             (b'FunctionKeyW=60', b'FunctionKeyW=66'),
                             (b'Type=11\r\n', b'Type=15\r\n'),
                             (b'MaxItemCount=1000', b'MaxItemCount=999'),
                             (b'ModelName=268502787', b'ModelName=268502788'),
                             (b'Version=6.6.2.48', b'Version=6.6.2.49'),
                             (b'CommName0=TestBus', b'CommName0=TestBus\r\nCommName1=Other'),
                             (b'ControllerName0=Delta DVP PLC', b'ControllerName0=Other'),
                             (b'[END]', b'[Unknown]')]:
            with self.subTest(key=key):
                raw = self.q.file.encode(self.q.file.payload.replace(key, changed, 1))
                self.assertNotEqual(raw, self.raw)
                with self.assertRaises(ValueError):
                    intake(raw, sha(raw), 'TestBus', 4)

    def test_source_and_station_pins(self):
        for digest, link, station in [('0'*64, 'TestBus', 4), (sha(self.raw), 'TestBus', 3),
                                      (sha(self.raw), 'Other', 4), (sha(self.raw), 'TestBus', True)]:
            with self.assertRaises(Error):
                intake(self.raw, digest, link, station)

    def test_caption_approval_reopen_and_inverse(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'source.dpa').write_bytes(self.raw)
            s = Service(root, allow_write=True)
            s.open_project('source.dpa', sha(self.raw), profile, sha(canonical(profile)))
            s.inspect()
            end = s.inspect_target_configuration(sha(self.raw))['native_application_communication']
            self.assertEqual(end['slot'], 0)
            rows = s.inspect_native_resource_banks(sha(self.raw))['alarm_table']['rows']
            self.assertEqual([r['address'] for r in rows], ['M16', 'M17'])
            op = dict(op='bv_alarm_caption', row=1, language=0,
                      expected_frame_sha256=rows[0]['messages'][0]['frame_sha256'], text='Check label')
            for invalid in [dict(row=2), dict(row=True), dict(language=1), dict(text='\0'),
                            dict(expected_frame_sha256='0'*64), dict(enabled=False), dict(text='A')]:
                with self.assertRaises(Error):
                    build(self.raw, profile, dict(version=1, operations=[{**op, **invalid}]))
            with self.assertRaises(Error):
                build(self.raw, profile, dict(version=1, operations=[op, op]))
            spec = dict(version=1, operations=[op])
            plan = s.plan_native_update(sha(self.raw), spec, sha(canonical(spec)))
            h = plan['plan_sha256']
            self.assertTrue(plan['proof']['exact_inverse'])
            self.assertFalse(plan['proof']['resource_bytes_exact'])
            with self.assertRaises(Error):
                s.apply_plan(h, '0'*64)
            s.apply_plan(h, h)
            s.save_new('result.dpa', plan['candidate_sha256'])
            data = (root/'result.dpa').read_bytes()
            self.assertEqual(sha(data), plan['candidate_sha256'])
            fresh = Service(root)
            p = intake(data, sha(data), 'TestBus', 4)['profile']
            fresh.open_project('result.dpa', sha(data), p, sha(canonical(p)))
            rows2 = fresh.inspect_native_resource_banks(sha(data))['alarm_table']['rows']
            self.assertEqual(rows2[0]['messages'][0]['text'], op['text'])
            self.assertEqual(rows[1], rows2[1])
            self.assertEqual((root/'source.dpa').read_bytes(), self.raw)

    def test_rebind_requires_read_only_matching_donor_and_contract(self):
        tag = dict(address='Y12', type='BOOL', access='READ_ONLY')
        contract = dict(model='DOP-107BV', tags=[dict(tag, words=0)])
        binding = dict(tag, station=4, link='TestBus')
        op = dict(op='bind_element', page_id=1, element_id=13, binding=binding,
                  expected_element_sha256=element_hash(self.q, self.q.element(1, 13)))
        spec = dict(version=1, operations=[op], contract=contract, contract_sha256=sha(canonical(contract)))
        result = build(self.raw, self.profile(), spec)
        after = Project(result['candidate'])
        self.assertEqual(after.index.scalar(after.element(1,13).section, 'ReadVar'), '{TestBus}4@Y12')
        self.assertEqual(after.index.scalar(after.element(1,13).section, 'WriteVar'), 'None')
        for change in [dict(link='Other'), dict(station=3), dict(access='HMI_WRITE')]:
            op['binding'] = {**binding, **change}
            with self.assertRaises(Error):
                build(self.raw, self.profile(), spec)

    def test_direct_io_is_read_only_and_explicit(self):
        for addr, typ, words in [('X17', 'BOOL', 0), ('Y21', 'BOOL', 0), ('C210', 'UDINT_OR_DWORD', 2)]:
            tag = dict(address=addr, type=typ, words=words, access='READ_ONLY')
            self.assertEqual(contract_rows(dict(model='DOP-107BV', tags=[tag]))[addr], tag)
            with self.assertRaises(Error):
                contract_rows(dict(tags=[tag]))
            for change in [dict(access='HMI_WRITE'), dict(address='X18'), dict(words=1), dict(words=False)]:
                with self.assertRaises(Error):
                    contract_rows(dict(model='DOP-107BV', tags=[{**tag, **change}]))
