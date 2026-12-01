# SPDX-License-Identifier: Apache-2.0
"""Neutral observed-format fixtures; no manufacturer or runtime provenance credit."""
from copy import deepcopy
from pathlib import Path
from io import BytesIO
import tempfile,unittest
from unittest.mock import patch
from tests.test_extended import fixture as base_fixture
from tests.fixtures import line,wide
from universal_diascreen_hmi.extended.hmi4_bootstrap import *
from universal_diascreen_hmi.extended.hmi4_inspect import field,element_hash,check_binding,audit_contract
from universal_diascreen_hmi.extended.hmi4_service import Service
from universal_diascreen_hmi.extended import word_lamp as word,hmi4_transaction as tx
try:
    from PIL import ImageFont
except ImportError:
    ImageFont=None

def fixture(word_source=False):
    raw,p=base_fixture();q=Project(raw);e=q.element(1,13)
    header={k:0 for k in word.HEADER};header.update(Type=2,SubType=1,CombineType=0,X=140,Y=80,Width=376,Height=58,Style=3,ReadMemType=0,ReadLink=2,ReadVar='{Link1}0@D100'if word_source else'{Link1}0@M13',MemLen=1 if word_source else 0,MemFmt=2,Level=0,nPartsID=13,RelatedFileBrowserPartID=-1,VisibleCondition=1)
    h=b'[Element]\r\n'+b''.join(line(k,v)for k,v in sorted(header.items()))+b''.join(wide('wDescTextLen'+str(i),'Neutral')for i in range(1 if word_source else 3))
    frames=[]
    for value in range(4 if word_source else 2):
        st={k:0 for k in word.STATE};st.update(Value=value,FontAlign=33,FontBold=0,FgFillType=6,FgFillStyle=1,PictureAlign=34,FgFillStopPos0=0,FgFillStopPos1=100,FgFillStopPos2=-1,FgFillStopPos3=-1,FgFillStopPos4=-1)
        for i in range(1 if word_source else 3):st.update({'FontSize'+str(i):12,'FontRatio'+str(i):100,'FontName'+str(i):'Arial'})
        frames.append(b'[State]\r\n'+b''.join(line(k,v)for k,v in sorted(st.items()))+b''.join(wide('wTextLen'+str(i),'NEUTRAL '+str(value))for i in range(1 if word_source else 3)))
    pp=[Patch(e.section.start,e.end,q.file.payload[e.section.start:e.end],h+b''.join(frames),'neutral exact WORD/BOOL shape'),Patch(q.pages[0].section.start,q.pages[0].section.start,b'',b'CommName1=Link1\r\nDefPLCStationNr1=0\r\n','neutral native application endpoint')]
    body,_=apply_spans(q.file.payload,pp);out=q.file.encode(body);p['indexed_layout_sha256']=layout_digest(Project(out));p['reviewed_resources']=tx.map_resources(q,p,body,pp);return out,p

class WordLampTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.raw,cls.profile=fixture();cls.wraw,_=fixture(True);cls.q=Project(cls.raw);cls.w=Project(cls.wraw);cls.e=cls.q.element(1,13)
    def spec(self,n=4):
        st=self.e.states[0];c=dict(tags=[dict(address='D100',type='INT',words=1,access='READ_ONLY',enum=list(range(n)))])
        rows=[dict(value=i,texts=['','','']if i==0 else['STATE '+str(i)]*3,sizes=[12]*3,alignment=33,bold=0,colors=dict(font='#FFFFFF',background='#102030',foreground='#102030'))for i in range(n)]
        op=dict(op='word_lamp',page_id=1,element_id=13,expected_element_sha256=element_hash(self.q,self.e),witness=dict(path='witness.dpa',source_sha256=sha(self.wraw),page_id=1,element_id=13,element_sha256=element_hash(self.w,self.w.element(1,13))),binding=dict(address='D100',type='INT',access='READ_ONLY',link='Link1',station=0),template_state_value=0,expected_template_state_sha256=sha(self.q.file.payload[st.start:st.end]),state_count_mode='observed_4'if n==4 else'source_frame_expansion',states=rows)
        return dict(version=1,operations=[op],contract=c,contract_sha256=sha(canonical(c)))
    def build(self,s):return tx.build(self.raw,self.profile,s,lookup_sources={sha(self.wraw):self.w})
    def refused(self,code,fn):
        with self.assertRaises(Exception)as cm:fn()
        self.assertEqual(getattr(cm.exception,'code',None),code,str(cm.exception))
    def test_observed_four_state_and_three_language_source_inverse(self):
        s=self.spec();b=self.build(s);q=Project(b['candidate']);d=check_binding(q,q.element(1,13),s['contract'])
        self.assertEqual(d['type'],'UINT_OR_WORD');self.assertEqual(d['word_lamp']['contract_view'],'INT1_NONNEGATIVE_ENUM');self.assertFalse(d['word_lamp']['runtime_qualified'])
        self.assertTrue(b['proof']['operations'][0]['word_lamp_readback']['state_template_inverse_exact']);self.assertEqual(q.file.payload[q.index.tail_start:],self.q.file.payload[self.q.index.tail_start:])
    def test_71_frame_expansion_holes_are_blank_and_do_not_claim_vendor_acceptance(self):
        s=self.spec(71);s['contract']['tags'][0]['enum'].remove(2);s['contract_sha256']=sha(canonical(s['contract']));self.refused('WORD_LAMP_HOLE',lambda:self.build(s));s['operations'][0]['states'][2]['texts']=['','',''];b=self.build(s);q=Project(b['candidate']);e=q.element(1,13)
        self.assertEqual([q.index.number(st,'Value')for st in e.states],list(range(71)));self.assertFalse(b['proof']['operations'][0]['word_lamp']['state_count_vendor_qualified']);self.assertEqual(q.index.text(e.states[2],'wTextLen2').rstrip('\0'),'')
    def test_generic_audit_endpoint_level_and_shape_scope(self):
        s=self.spec();b=self.build(s);q=Project(b['candidate']);e=q.element(1,13);a=audit_contract(q,s['contract'],s['contract_sha256'],True);self.assertEqual(a['status'],'PASS');self.assertEqual(a['rows'][0]['word_lamp']['native_format'],'WORD1_UNSIGNED')
        for adr in ('{Other}0@D100','{Link1}1@D100'):
            body,_=apply_spans(q.file.payload,[token_patch(q,e.section,'ReadVar',adr,'neutral wrong endpoint')]);f=Project(q.file.encode(body));self.refused('WORD_LAMP_ENDPOINT',lambda:check_binding(f,f.element(1,13),s['contract']))
        c=deepcopy(s['contract']);c['tags'][0]['level']=7;self.refused('WORD_LAMP_TAG',lambda:check_binding(q,e,c))
    def test_witness_hash_template_selector_and_unsafe_owner_refuse(self):
        s=self.spec();s['operations'][0]['witness']['element_sha256']='0'*64;self.refused('WORD_LAMP_WITNESS_HASH',lambda:self.build(s))
        s=self.spec();s['operations'][0]['template_state_value']=False;self.refused('WORD_LAMP_TEMPLATE',lambda:self.build(s))
        s=self.spec();b=self.build(s);q=Project(b['candidate']);e=q.element(1,13)
        for data,code in [(b'WriteVar={Link1}0@D100\r\n','WORD_LAMP_BINDING'),(b'OffsetLength=1\r\n','WORD_LAMP_INDIRECT'),(b'GoToScreenID=2\r\n','WORD_LAMP_SCHEMA'),(b'AfterExecMacroLen=3\r\nX\r\n','WORD_LAMP_MACRO')]:
            body,_=apply_spans(q.file.payload,[Patch(e.states[0].start,e.states[0].start,b'',data,'neutral unsafe owner')]);f=Project(q.file.encode(body));self.refused(code,lambda:check_binding(f,f.element(1,13),s['contract']))
    def test_unrelated_blank_preserved_but_incoming_page_reference_refuses(self):
        q=self.q;pos=q.element(1,10).states[0].start;patch1=Patch(pos,pos,b'',b'\r\n','neutral unrelated raw line');body,_=apply_spans(q.file.payload,[patch1]);raw=q.file.encode(body);f=Project(raw);p=deepcopy(self.profile);p['indexed_layout_sha256']=layout_digest(f);p['reviewed_resources']=tx.map_resources(q,p,body,[patch1]);b=tx.build(raw,p,self.spec(),lookup_sources={sha(self.wraw):self.w});final=Project(b['candidate']);self.assertEqual(element_hash(final,final.element(1,10)),element_hash(f,f.element(1,10)))
        at=final.page(1).elements[0].section.start;body,_=apply_spans(final.file.payload,[Patch(at,at,b'',b'UnknownPartID=13\r\n','neutral page dependency')]);bad=Project(final.file.encode(body));self.refused('WORD_LAMP_DEPENDENCY',lambda:check_binding(bad,bad.element(1,13),self.spec()['contract']))
    def test_contract_width_access_domain_and_count_mode_refuse(self):
        for key,value,code in [('words',2,'TAG_WIDTH'),('access','HMI_WRITE','WORD_LAMP_TAG'),('enum',[-1,0,1,2],'WORD_LAMP_ENUM')]:
            s=self.spec();s['contract']['tags'][0][key]=value;s['contract_sha256']=sha(canonical(s['contract']));self.refused(code,lambda:self.build(s))
        s=self.spec(71);s['operations'][0]['state_count_mode']='observed_4';self.refused('WORD_LAMP_COUNT_MODE',lambda:self.build(s))
    def test_durable_approval_witness_drift_and_workspace_path_guards(self):
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);(root/'source.dpa').write_bytes(self.raw);(root/'witness.dpa').write_bytes(self.wraw)
            def session(write=True):
                x=Service(root,allow_write=write);x.open_project('source.dpa',sha(self.raw),self.profile,sha(canonical(self.profile)));x.inspect();return x
            s=self.spec();self.refused('WRITE_DISABLED',lambda:session(False).plan_native_update(sha(self.raw),s,sha(canonical(s))));p=session().plan_native_update(sha(self.raw),s,sha(canonical(s)));ph=p['plan_sha256']
            (root/'witness.dpa').write_bytes(self.wraw+b'X');self.refused('WORD_LAMP_WITNESS_HASH',lambda:session().restore_plan(ph));(root/'witness.dpa').write_bytes(self.wraw)
            x=session();x.restore_plan(ph);self.refused('APPROVAL',lambda:x.apply_plan(ph,'0'*64));x.apply_plan(ph,ph);x.save_new('new.dpa',p['candidate_sha256']);self.assertEqual(sha((root/'new.dpa').read_bytes()),p['candidate_sha256'])
            bad=self.spec();bad['operations'][0]['witness']['path']='../witness.dpa';self.refused('WORD_LAMP_WITNESS_PATH',lambda:session().plan_native_update(sha(self.raw),bad,sha(canonical(bad))))
    def test_style3_only_and_bool_fill_does_not_accept_word(self):
        from universal_diascreen_hmi.extended import state_fill
        s=self.spec();b=self.build(s);q=Project(b['candidate']);e=q.element(1,13);self.refused('STATE_FILL_OWNER',lambda:state_fill.shape(q,e))
        body,_=apply_spans(q.file.payload,[token_patch(q,e.section,'Style',0,'neutral unqualified style')]);f=Project(q.file.encode(body));self.refused('WORD_LAMP_STYLE',lambda:check_binding(f,f.element(1,13),s['contract']))
        if ImageFont is not None:
            from universal_diascreen_hmi.extended.hmi4_visual import render
            pp=deepcopy(b['profile']);pp['indexed_layout_sha256']=layout_digest(f);pp['reviewed_resources']=tx.map_resources(q,b['profile'],body,[])
            with patch('universal_diascreen_hmi.extended.hmi4_visual.font',lambda *args:(ImageFont.load_default(),dict(scope='NEUTRAL_SELECTION_TEST_ONLY'))):self.refused('WORD_LAMP_STYLE',lambda:render(f,pp,1,0,{'{Link1}0@D100':0}))
    @unittest.skipUnless(ImageFont is not None,'Optional pinned Pillow visuals unavailable')
    def test_synthetic_renderer_selects_integer_values_and_returns_to_blank_zero(self):
        from universal_diascreen_hmi.extended.hmi4_visual import render
        s=self.spec(71);b=self.build(s);q=Project(b['candidate'])
        with patch('universal_diascreen_hmi.extended.hmi4_visual.font',lambda *args:(ImageFont.load_default(),dict(scope='NEUTRAL_SELECTION_TEST_ONLY'))):
            for value in(0,1,2,3,24,62,70,0):
                r=render(q,b['profile'],1,1,{'{Link1}0@D100':value});v=next(x for x in r['word_lamp_selection']if x['element_id']==13);self.assertEqual(v['state_value'],value);self.assertEqual(v['text'],s['operations'][0]['states'][value]['texts'][1]);self.assertFalse(r['runtime_qualified'])

if __name__=='__main__':unittest.main()
