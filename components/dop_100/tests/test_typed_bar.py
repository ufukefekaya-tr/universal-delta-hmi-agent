# SPDX-License-Identifier: Apache-2.0
"""Neutral fixtures exercise guards; actual vendor witnesses remain host-private."""
from copy import deepcopy
from pathlib import Path
import tempfile,unittest
from tests.test_typed_visibility import fixture as visibility_fixture
from tests.fixtures import line
from universal_diascreen_hmi.extended.hmi4_bootstrap import *
from universal_diascreen_hmi.extended.hmi4_inspect import field,element_hash,native_type,audit_contract
from universal_diascreen_hmi.extended import hmi4_transaction as tx,typed_bar as bar,typed_visibility as visible
from universal_diascreen_hmi.extended.hmi4_service import Service

def changed(raw,profile,changes,remove=()):
    q=Project(raw);patches=[]
    for eid,fields in changes:
        e=q.element(1,eid);extra=[]
        for key,value in fields.items():
            if e.section.one(key,optional=True):patches.append(token_patch(q,e.section,key,value,'neutral fixture'))
            else:extra.append(line(key,value))
        if extra:patches.append(Patch(e.states[0].start,e.states[0].start,b'',b''.join(extra),'neutral fixture'))
        for key in remove:
            t=e.section.one(key,optional=True)
            if t:patches.append(Patch(t.start,t.end,raw and q.file.payload[t.start:t.end],b'','neutral fixture'))
    body,_=apply_spans(q.file.payload,patches);new=q.file.encode(body);p=deepcopy(profile);p['indexed_layout_sha256']=layout_digest(Project(new));p['reviewed_resources']=tx.map_resources(q,profile,body,patches);return new,p

def fixture(real=False):
    raw,p=visibility_fixture()
    return changed(raw,p,[(12,dict(Type=3,SubType=1,MemLen=2 if real else 1,MemFmt=5 if real else 2,MinValue='0',MaxValue='100',CombineType=0,RelatedFileBrowserPartID=-1,ShowRange=0,ShowTarget=0,MinMaxVariation=0,Variation=0))],('GainValue','OffsetValue','DotNum','IntNum','HiWordFirst','HiDwordFirst','ReadOffsetVar','OffsetLength'))

class BarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw,cls.profile=fixture();cls.wraw,cls.wprofile=fixture(True);cls.q=Project(cls.raw);cls.w=Project(cls.wraw)
    def refused(self,code,fn):
        with self.assertRaises(Exception)as cm:fn()
        self.assertEqual(getattr(cm.exception,'code',None),code,str(cm.exception))
    def spec(self):
        c=dict(tags=[dict(address='D120',type='REAL',words=2,access='READ_ONLY')]);op=dict(op='bar_real',page_id=1,element_id=12,expected_element_sha256=element_hash(self.q,self.q.element(1,12)),witness=dict(path='witness.dpa',source_sha256=sha(self.wraw),page_id=1,element_id=12,element_sha256=element_hash(self.w,self.w.element(1,12))),binding=dict(address='D120',type='REAL',access='READ_ONLY',link='Link1',station=0))
        return dict(version=1,operations=[op],contract=c,contract_sha256=sha(canonical(c)))
    def build(self,s=None):return tx.build(self.raw,self.profile,s or self.spec(),lookup_sources={sha(self.wraw):self.w})
    def test_conversion_preserves_every_other_owner_byte(self):
        b=self.build();q=Project(b['candidate']);self.assertEqual(native_type(q,q.element(1,12)),'REAL');self.assertTrue(b['proof']['operations'][0]['bar']['geometry_style_security_and_all_other_bytes_exact']);s=self.spec();self.assertEqual(audit_contract(q,s['contract'],s['contract_sha256'],True)['status'],'PASS')
    def test_witness_type_hash_binding_and_unknown_field_refusals(self):
        s=self.spec();op=s['operations'][0]
        for key,value,code in [('type','DINT','BAR_BINDING_SPEC'),('access','HMI_WRITE','BAR_BINDING_SPEC'),('station',True,'BAR_BINDING_SPEC')]:
            bad=deepcopy(op);bad['binding'][key]=value;self.refused(code,lambda:bar.values(self.q,self.q.element(1,12),bad,s['contract'],self.profile,{sha(self.wraw):self.w}))
        bad=deepcopy(op);bad['witness']['element_sha256']='0'*64;self.refused('BAR_WITNESS_HASH',lambda:bar.values(self.q,self.q.element(1,12),bad,s['contract'],self.profile,{sha(self.wraw):self.w}))
        s['operations'][0]['fields']={'Width':100};self.refused('OPERATION_SCOPE',lambda:self.build(s))
    def test_general_audit_rejects_unsupported_writer_indirection_and_model(self):
        for changes in [dict(ReadMemType=1),dict(WriteVar='{Link1}0@D120'),dict(ShowTarget=1)]:
            raw,p=changed(self.wraw,self.wprofile,[(12,changes)]);q=Project(raw);s=self.spec();c=s['contract']
            if 'WriteVar'in changes:c['tags'][0]['access']='HMI_WRITE'
            self.assertEqual(audit_contract(q,c,sha(canonical(c)),True)['status'],'FAIL')
    def test_durable_plan_reconstructs_witness_and_rejects_drift(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);(root/'source.dpa').write_bytes(self.raw);(root/'witness.dpa').write_bytes(self.wraw)
            def session(write=True):
                s=Service(root,allow_write=write);s.open_project('source.dpa',sha(self.raw),self.profile,sha(canonical(self.profile)));s.inspect();return s
            spec=self.spec();self.refused('WRITE_DISABLED',lambda:session(False).plan_native_update(sha(self.raw),spec,sha(canonical(spec))))
            s=session();plan=s.plan_native_update(sha(self.raw),spec,sha(canonical(spec)));h=plan['plan_sha256'];s=session();s.restore_plan(h);self.refused('APPROVAL',lambda:s.apply_plan(h,'0'*64));s.apply_plan(h,h);s.save_new('bar.dpa',plan['candidate_sha256']);self.assertEqual((root/'source.dpa').read_bytes(),self.raw)
            (root/'witness.dpa').write_bytes(self.raw);self.refused('BAR_WITNESS_HASH',lambda:session().plan_native_update(sha(self.raw),spec,sha(canonical(spec))))

class NoneTests(unittest.TestCase):
    def setUp(self):
        raw,p=visibility_fixture();self.raw,self.profile=changed(raw,p,[(13,dict(Type=5,SubType=1,ReadVar='{Link1}0@D122',ReadLink=2,MemLen=2,MemFmt=1,VisibleVar='None',VisibleLink=1,VisibleCondition=1))]);self.q=Project(self.raw)
    def spec(self):return dict(version=1,operations=[dict(op='visibility_none',page_id=1,element_id=12,expected_element_sha256=element_hash(self.q,self.q.element(1,12)),witness=dict(page_id=1,element_id=13,element_sha256=element_hash(self.q,self.q.element(1,13))))])
    def test_same_family_unbound_tuple_preserves_type_binding_and_other_bytes(self):
        b=tx.build(self.raw,self.profile,self.spec());q=Project(b['candidate']);self.assertEqual(field(q,q.element(1,12).section,'VisibleVar'),'None');self.assertEqual(native_type(q,q.element(1,12)),'REAL');self.assertTrue(b['proof']['operations'][0]['visibility_none']['all_other_owner_bytes_exact'])
    def test_guarded_witness_cannot_remove_visibility(self):
        s=self.spec();s['operations'][0]['witness']=dict(page_id=1,element_id=12,element_sha256=element_hash(self.q,self.q.element(1,12)))
        with self.assertRaises(ValueError):tx.build(self.raw,self.profile,s)

if __name__=='__main__':unittest.main()
