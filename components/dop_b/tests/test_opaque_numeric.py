"""Neutral opaque-source digits tests; no vendor/runtime/pixel acceptance."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from universal_hmi.errors import HmiError
from universal_hmi.model import canonical_hash
from universal_hmi.native import NativeAdapter, _groups
from universal_hmi.native.records import Record
from universal_hmi.native.opaque_numeric import MODE, authority_facts, operations, emit, verify
from universal_hmi.service import FileService
from test_existing_integer_numeric import integer_numeric_fixture
from test_source_copy import bare_file

sha = lambda b: hashlib.sha256(b).hexdigest()


class OpaqueNumericTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name); registry = self.root/'profiles'; registry.mkdir()
        source = NativeAdapter(integer_numeric_fixture()[0], 'delta_dopsoft2')
        source.application.records.append(Record(b'PanelSeries=DOP-B series\r\n','PanelSeries',b'DOP-B series'))
        owner = next(o for p in _groups(source.document) if p['id']=='12' for o in p['elements'] if o['id']=='139')
        owner['section'].one('IntNum').set_value(b'4')
        owner['section'].one('WriteVar').set_value(b'None')
        # Deliberately outside the closed graph: opaque bytes resemble fields.
        source.document.tail += b'[CWPFile]\r\nIntNum=4\r\nopaque\0\xff'
        self.raw = bare_file(source.document.bytes())
        self.source = NativeAdapter(self.raw,source.family)
        (self.root/'source.dps').write_bytes(self.raw)
        book = authority_facts()
        books = registry/'existing_contracts'; books.mkdir()
        authority = json.dumps(book).encode(); (books/'numeric.json').write_bytes(authority)
        schema = dict(qualified=True,opaque_numeric=dict(qualified=True,contract_version=1,
            mode=MODE,source_sha256=sha(self.raw),family=source.family,
            model_id=2953863504,editor_version='4.00.07.04',authority_sha256=sha(authority)))
        pin = dict(screen_id='12',element_id='139',owner_sha256=self.source.owner_extent_sha256('12','139'),
                   read_address=owner['section'].one('ReadVar').value.decode())
        witness = dict(contract_version=1,mode=MODE,source_sha256=sha(self.raw),family=source.family,
            model_id=2953863504,serialized_version='4.00.07.04',resolution=[128,96],schema_sha256=canonical_hash(schema),
            source_origin='user_vendor_project',source_reference='Neutral test-only source',review_reference='Neutral test-only review',editable_owner=pin)
        raw = json.dumps(witness).encode(); (self.root/'calibration.json').write_bytes(raw)
        schema['native_candidate'] = dict(qualified=True,contract_version=1,mode=MODE,path='calibration.json',sha256=sha(raw))
        self.profile = dict(id='neutral',family=source.family,model_id=2953863504,editor_version='4.00.07.04',
            resolution=[128,96],fixture_kind='vendor',capabilities={'native_preserved':'OFFLINE_PASS','native_integer_numeric':'OFFLINE_PASS'},native_schema=schema)
        (registry/'neutral.json').write_text(json.dumps(self.profile),encoding='utf8')
        class Service(FileService):
            @staticmethod
            def _existing_authority_dir(): return books
        self.service = Service(self.root,registry)
        opened = self.service.open_project('neutral','source.dps'); self.sid=opened['session_id']
        self.session = self.service._session(self.sid)
        self.design=dict(schema_version=1,project_id='neutral_digits',profile_id='neutral',tags=[],macros=[],alarms=[],screens=[])
        for p in opened['inventory']['screens']:
            s=dict(id='page_'+p['id'],native_id=p['id'],name=p['name'],width=128,height=96,elements=[])
            for o in p['elements']:
                e=dict(id='owner_'+p['id']+'_'+o['id'],native_id=o['id'],kind='native_preserved',text='',
                    source_owner_sha256=self.source.owner_extent_sha256(p['id'],o['id']),**o['geometry'])
                if (p['id'],o['id'])==('12','139'):
                    e.update(kind='native_integer_numeric',presentation={},integer_numeric=dict(data_type='UINT',
                        value_model='integer_fixed_decimal',integer_digits=5,fractional_digits=0))
                s['elements'].append(e)
            self.design['screens'].append(s)

    def test_complete_service_save_reopen_changes_exactly_one_byte_including_opaque_tail(self):
        plan=self.service.plan_changes(self.sid,self.design,None,'digits')
        self.assertTrue(self.service.validate(self.sid,plan['plan_id'])['offline_pass'])
        approval={k:v for k,v in plan.items() if k.endswith('_sha256')}
        approval.update(approved=True,authority='direct_human',human_reference='Explicit test request')
        (self.root/'approval.json').write_text(json.dumps(approval),encoding='utf8')
        self.service.apply_plan(self.sid,plan['plan_id'],'approval.json')
        self.service.save_as(self.sid,'candidate.dps')
        candidate=NativeAdapter((self.root/'candidate.dps').read_bytes(),self.source.family)
        diff=[(a,b) for a,b in zip(self.source.envelope.body,candidate.envelope.body) if a!=b]
        self.assertEqual(diff,[(ord('4'),ord('5'))])
        self.assertEqual(candidate.document.tail,self.source.document.tail)
        self.assertEqual((self.root/'source.dps').read_bytes(),self.raw)
        with self.assertRaises(HmiError): self.service.open_project('neutral','candidate.dps')
        readonly=deepcopy(self.profile);readonly.update(id='readonly',native_schema={'qualified':False})
        (self.root/'profiles/readonly.json').write_text(json.dumps(readonly),encoding='utf8')
        reopened=self.service.open_project('readonly','candidate.dps')
        saved=next(o for s in reopened['inventory']['screens'] if s['id']=='12' for o in s['elements'] if o['id']=='139')
        self.assertEqual(saved['native_fields']['IntNum'],'5')
        (self.root/'foreign.dps').write_bytes(b'existing unrelated file')
        for out in ('source.dps','foreign.dps'):
            with self.assertRaises(HmiError): self.service.save_as(self.sid,out)
        self.assertEqual(self.service.save_as(self.sid,'candidate.dps')['sha256'],sha(candidate.original))

    def test_intent_rejects_geometry_binding_presentation_missing_reordered_or_extra_work(self):
        cases=[]
        for field,value in (('x',0),('source_owner_sha256','0'*64),('presentation',{'visual':{'native_style':0}})):
            d=deepcopy(self.design); e=d['screens'][-1]['elements'][-1];e[field]=value;cases.append(d)
        d=deepcopy(self.design);d['screens'].reverse();cases.append(d)
        d=deepcopy(self.design);d['screens'].pop();cases.append(d)
        d=deepcopy(self.design);d['screens'][0]['elements'].reverse();cases.append(d)
        d=deepcopy(self.design);d['tags']=[dict(id='hidden')];cases.append(d)
        for d in cases:
            with self.subTest(d=d),self.assertRaises(HmiError): operations(self.session,d)

    def test_mismatched_operations_and_undeclared_candidate_bytes_refused(self):
        ops=operations(self.session,self.design)
        for field,value in (('integer_digits',4),('integer_digits',True),('data_type','INT'),('owner_sha256','0'*64)):
            bad=deepcopy(ops);bad[0][field]=value
            with self.assertRaises(HmiError): emit(self.session,bad)
        candidate=NativeAdapter(emit(self.session,ops),self.source.family)
        for before,after in ((b'opaque',b'opaquf'),(b'ReadVar={Link2}1@D0',b'ReadVar={Link2}1@D1'),(b'MemLen=1',b'MemLen=2')):
            self.assertIn(before,candidate.envelope.body)
            changed=NativeAdapter(candidate.envelope.encode(candidate.envelope.body.replace(before,after,1)),candidate.family)
            with self.assertRaises(HmiError): verify(self.session,self.design,changed)
        bad=ops+[deepcopy(ops[0])]
        with self.assertRaises(HmiError): emit(self.session,bad)

    def test_freshness_and_authority_are_still_enforced(self):
        plan=self.service.plan_changes(self.sid,self.design,None,'digits')
        (self.root/'calibration.json').write_bytes(b'{}')
        with self.assertRaises(HmiError): self.service.validate(self.sid,plan['plan_id'])
        with self.assertRaises(HmiError): self.service.open_project('neutral','source.dps')


if __name__=='__main__': unittest.main()
