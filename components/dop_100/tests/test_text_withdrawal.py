# SPDX-License-Identifier: Apache-2.0
"""Neutral State Graphic metadata cannot qualify vendor-visible text."""
from pathlib import Path
from copy import deepcopy
import tempfile,unittest
from unittest.mock import patch
from tests.test_state_lookup import fixture as base_fixture,donor_fixture
from universal_diascreen_hmi.extended.hmi4_bootstrap import *
from universal_diascreen_hmi.extended.hmi4_inspect import family,field,element_hash,audit_contract,row
from universal_diascreen_hmi.extended.hmi4_service import Service
from universal_diascreen_hmi.extended import state_lookup as lookup,hmi4_transaction as tx,hmi4_visual as visual

def fixture():
    raw,p=base_fixture();old=Project(raw);new=Project(donor_fixture(raw));before=old.element(1,10);after=new.element(1,10)
    replacement=Patch(before.section.start,before.end,old.file.payload[before.section.start:before.end],new.file.payload[after.section.start:after.end],'neutral State Graphic fixture')
    p=deepcopy(p);p['reviewed_resources']=tx.map_resources(old,p,new.file.payload,[replacement]);p['indexed_layout_sha256']=layout_digest(new)
    edits=[token_patch(new,after.section,'ReadVar','{Link1}0@D100','neutral direct source'),token_patch(new,after.section,'ReadLink',2,'neutral direct source'),token_patch(new,after.states[0],'wTextLen0','Ignored text metadata','negative text fixture')]
    body,_=apply_spans(new.file.payload,edits);out=new.file.encode(body);p['reviewed_resources']=tx.map_resources(new,p,body,edits);p['indexed_layout_sha256']=layout_digest(Project(out));return out,p

class TextWithdrawalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.raw,cls.profile=fixture();cls.q=Project(cls.raw)
    def refused(self,code,fn):
        with self.assertRaises(Exception)as cm:fn()
        self.assertEqual(getattr(cm.exception,'code',None),code,str(cm.exception))
    def test_generation_and_source_expectations_fail_closed(self):
        for fn in (lambda:lookup.verify_donor(None,None,None),lambda:lookup.build(None,None,None,None,None,None),lambda:lookup.readback(None,None,None,None),lambda:lookup.source_expectation(None,None,None,None,None)):
            self.refused('LOOKUP_TEXT_WITHDRAWN',fn)
        self.refused('LOOKUP_TEXT_WITHDRAWN',lambda:tx.build(self.raw,self.profile,dict(version=1,operations=[dict(op='state_lookup')])))
    def test_modern_text_edit_rejected_and_inspection_is_metadata_only(self):
        e=self.q.element(1,10);op=dict(op='edit_element',page_id=1,element_id=10,expected_element_sha256=element_hash(self.q,e),states=[dict(value=0,texts=['False proof']*3)])
        self.refused('LOOKUP_TEXT_WITHDRAWN',lambda:tx.build(self.raw,self.profile,dict(version=1,operations=[op])))
        self.assertEqual(row(self.q,self.q.page(1),e)['text_semantics'],'IGNORED_STATE_GRAPHIC_METADATA_NOT_TEXT')
    def test_marker_and_raw_binding_never_receive_text_acceptance(self):
        c=dict(tags=[dict(address='D100',type='INT',words=1,access='READ_ONLY',enum=[0,1])]);marker=dict(role='LOOKUP_WORD16_NONNEGATIVE',page_id=1,element_id=10,owner_sha256=element_hash(self.q,self.q.element(1,10)),address='D100')
        for markers in ([],[marker]):
            result=audit_contract(self.q,c,sha(canonical(c)),True,lookup_markers=markers);self.assertEqual(result['status'],'FAIL');self.assertFalse(any(r['status']=='PASS'for r in result['rows']))
    def test_retire_graphic_with_existing_bool_lamp_preserves_unowned_bytes(self):
        e=self.q.element(1,10);d=self.q.element(1,13);self.assertEqual(family(self.q,d),(2,1));op=dict(op='replace_element',page_id=1,element_id=10,expected_element_sha256=element_hash(self.q,e),donor_page_id=1,donor_element_id=13,donor_sha256=element_hash(self.q,d),retain_bindings=True,retain_macros=False)
        b=tx.build(self.raw,self.profile,dict(version=1,operations=[op]));q=Project(b['candidate']);self.assertEqual(family(q,q.element(1,10)),(2,1));self.assertTrue(b['proof']['application_auth_globalmacros_exact']);self.assertEqual(element_hash(self.q,self.q.element(1,12)),element_hash(q,q.element(1,12)));self.assertEqual(q.file.payload[q.index.tail_start:],self.q.file.payload[self.q.index.tail_start:])
    def test_capabilities_and_legacy_text_edits_are_withdrawn(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);(root/'source.dpa').write_bytes(self.raw);s=Service(root,allow_write=True);s.open_project('source.dpa',sha(self.raw),self.profile,sha(canonical(self.profile)));s.inspect();self.assertFalse(s.capabilities()['state_lookup']['implemented'])
            spec=dict(version=1,operations=[dict(op='state_lookup')]);self.refused('LOOKUP_TEXT_WITHDRAWN',lambda:s.plan_native_update(sha(self.raw),spec,sha(canonical(spec))));self.refused('LOOKUP_TEXT_WITHDRAWN',lambda:s.plan_changes([dict(op='set_text',page_id=1,element_id=10,state_value=0,text='False proof')]))
    def test_font_metrics_exclude_ignored_graphic_text(self):
        class Glyph:
            def getlength(self,text):return len(text)*7
        with patch.object(visual,'font',return_value=(Glyph(),'NEUTRAL_METRIC_STUB_NOT_VENDOR_PROOF')):result=visual.fit(self.q,1)
        self.assertTrue(any(r['element_id']==10 for r in result['ignored_text_metadata']));self.assertFalse(any(r['element_id']==10 for r in result['rows']))
    def test_retirement_rejects_writer_login_macro_and_grouped_target(self):
        e=self.q.element(1,10);self.refused('LOOKUP_RETIRE_DONOR',lambda:lookup.retirement_donor(self.q,e,self.q.element(1,12),1,10))
        other=self.q.element(1,11);body,_=apply_spans(self.q.file.payload,[token_patch(self.q,other.section,'Type',12,'negative login'),token_patch(self.q,other.section,'SubType',3,'negative login')]);q=Project(self.q.file.encode(body));self.refused('LOOKUP_RETIRE_DONOR',lambda:lookup.retirement_donor(q,q.element(1,10),q.element(1,11),1,10))
        donor=self.q.element(1,13);body,_=apply_spans(self.q.file.payload,[Patch(donor.states[0].start,donor.states[0].start,b'',b'AfterExecMacroLen=3\r\nX\r\n','negative macro')]);q=Project(self.q.file.encode(body));self.refused('LOOKUP_RETIRE_DONOR',lambda:lookup.retirement_donor(q,q.element(1,10),q.element(1,13),1,10))
        body,_=apply_spans(self.q.file.payload,[token_patch(self.q,e.section,'CombineType',1,'negative group')]);q=Project(self.q.file.encode(body));self.refused('LOOKUP_RETIRE_DEPENDENCY',lambda:lookup.retirement_donor(q,q.element(1,10),q.element(1,13),1,10))
    def test_legacy_preview_refuses_graphic_before_text_render(self):
        from universal_diascreen_hmi.preview import render_preview
        with self.assertRaises(Exception)as cm:render_preview(self.q,self.profile)
        self.assertEqual(cm.exception.code,'UNSUPPORTED_RENDER');self.assertEqual(cm.exception.details.get('type'),'7.1')
    def test_retirement_refuses_unknown_outgoing_reference_and_read_offset(self):
        e=self.q.element(1,10);donor=self.q.element(1,13)
        for owner,extra,code in [(e,b'UnknownWidgetPartID=12\r\n','LOOKUP_RETIRE_DEPENDENCY'),(donor,b'UnknownWidgetEventID=12\r\n','LOOKUP_RETIRE_DONOR'),(donor,b'ReadOffsetVar=$99\r\nOffsetLength=1\r\n','LOOKUP_RETIRE_DONOR')]:
            patches=[];missing=b''
            if extra.startswith(b'ReadOffsetVar'):
                for key,value in [('ReadOffsetVar','$99'),('OffsetLength',1)]:
                    if owner.section.one(key,optional=True):patches.append(token_patch(self.q,owner.section,key,value,'negative offset'))
                    else:missing+=(key+'='+str(value)+'\r\n').encode()
            else:missing=extra
            if missing:patches.append(Patch(owner.states[0].start,owner.states[0].start,b'',missing,'negative reference variant'))
            body,_=apply_spans(self.q.file.payload,patches);q=Project(self.q.file.encode(body));self.refused(code,lambda:lookup.retirement_donor(q,q.element(1,10),q.element(1,13),1,10))

if __name__=='__main__':unittest.main()
