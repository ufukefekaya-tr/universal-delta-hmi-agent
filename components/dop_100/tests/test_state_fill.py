# SPDX-License-Identifier: Apache-2.0
"""Atomic fills equal legacy fields; neutral fixtures are not vendor pixel proof."""
from pathlib import Path
from copy import deepcopy
import tempfile,unittest
from tests.test_state_lookup import fixture as base_fixture
from tests.fixtures import line
from universal_diascreen_hmi.extended.hmi4_bootstrap import *
from universal_diascreen_hmi.extended.hmi4_inspect import field,element_hash,state_row
from universal_diascreen_hmi.operations import compile_changes
from universal_diascreen_hmi.extended import hmi4_transaction as tx,state_fill as fill

def fixture():
    raw,p=base_fixture();q=Project(raw);e=q.element(1,13);patches=[]
    for st in e.states:
        missing=[k for k in fill.FIELDS if st.one(k,optional=True)is None]
        if missing:patches.append(Patch(st.end,st.end,b'',b''.join(line(k,0)for k in missing),'neutral existing fill fields'))
    body,_=apply_spans(q.file.payload,patches);out=q.file.encode(body);p['indexed_layout_sha256']=layout_digest(Project(out));p['reviewed_resources']=tx.map_resources(q,p,body,patches);return out,p

class StateFillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.raw,cls.profile=fixture();cls.q=Project(cls.raw);cls.e=cls.q.element(1,13)
    def refused(self,code,fn):
        with self.assertRaises(Exception)as cm:fn()
        self.assertEqual(getattr(cm.exception,'code',None),code,str(cm.exception))
    def op(self,both=False):return dict(op='state_fill',page_id=1,element_id=13,expected_element_sha256=element_hash(self.q,self.e),color_space='COLORREF',states=[dict(value=self.q.index.number(st,'Value'),expected_state_sha256=fill.state_hash(self.q,st),colors={k:0x123456+self.q.index.number(st,'Value')for k in fill.FIELDS})for st in self.e.states[:2 if both else 1]])
    def build(self,op):return tx.build(self.raw,self.profile,dict(version=1,operations=[op]))
    def test_atomic_result_equals_seven_legacy_scalar_edits(self):
        op=self.op();row=op['states'][0];legacy=[dict(op='set_property',page_id=1,element_id=13,state_value=row['value'],field=k,value=v,expected=field(self.q,self.e.states[0],k))for k,v in row['colors'].items()];old,steps=compile_changes(self.raw,legacy,self.profile);new=self.build(op);self.assertEqual(new['candidate'],old);self.assertEqual(len(steps),7);self.assertTrue(new['proof']['operations'][0]['state_fill_readback']['all_other_owner_bytes_exact'])
    def test_two_state_rgb_colorref_and_unowned_preservation(self):
        op=self.op(True);rgb=deepcopy(op);rgb['color_space']='RGB'
        for row in rgb['states']:
            n=0x123456+row['value'];row['colors']={k:'#%02X%02X%02X'%(n&255,n>>8&255,n>>16&255)for k in fill.FIELDS}
        a=self.build(op);b=self.build(rgb);self.assertEqual(a['candidate'],b['candidate']);q=Project(a['candidate']);self.assertEqual(element_hash(q,q.element(1,10)),element_hash(self.q,self.q.element(1,10)));self.assertEqual(q.file.payload[q.index.tail_start:],self.q.file.payload[self.q.index.tail_start:])
    def test_hash_unknown_missing_boolean_color_and_macro_refusals(self):
        for change,code in [('hash','STATE_FILL_DRIFT'),('missing','STATE_FILL_FIELDS'),('unknown','STATE_FILL_FIELDS'),('bool','STATE_FILL_COLOR'),('range','STATE_FILL_COLOR')]:
            op=self.op();row=op['states'][0]
            if change=='hash':row['expected_state_sha256']='0'*64
            if change=='missing':row['colors'].pop(fill.FIELDS[-1])
            if change=='unknown':row['colors']['FgColor']=0
            if change=='bool':row['colors'][fill.FIELDS[0]]=True
            if change=='range':row['colors'][fill.FIELDS[0]]=0x1000000
            self.refused(code,lambda:fill.specification(self.q,self.e,op))
        st=self.e.states[0];body,_=apply_spans(self.q.file.payload,[Patch(st.start,st.start,b'',b'AfterExecMacroLen=3\r\nX\r\n','negative macro')]);q=Project(self.q.file.encode(body));self.refused('STATE_FILL_MACRO',lambda:fill.shape(q,q.element(1,13)))
    def test_wrong_family_owner_and_state_hash_inspection(self):
        self.refused('STATE_FILL_OWNER',lambda:fill.shape(self.q,self.q.element(1,10)))
        for st in self.e.states:
            row=state_row(self.q,st);self.assertEqual(row['state_sha256'],fill.state_hash(self.q,st));self.assertEqual(set(row['foreground_fill_colorref']),set(fill.FIELDS))

if __name__=='__main__':unittest.main()
