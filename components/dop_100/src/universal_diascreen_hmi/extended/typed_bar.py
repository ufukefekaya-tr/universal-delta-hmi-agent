# SPDX-License-Identifier: Apache-2.0
"""Source-witnessed Type3.1 REAL bar: four scalar owners, no visual donor copy."""
import re
from .hmi4_bootstrap import *
from .hmi4_inspect import field,family,address,element_hash,contract_rows,check_binding

OWNED={'MemLen','MemFmt','ReadVar','ReadLink'}

def owner(q,e):
    s=e.section
    require(family(q,e)==(3,1),'BAR_FAMILY','Only observed Type3/SubType1 bar')
    require(field(q,q.app,'ModelName')=='268502788' and all(field(q,q.app,k)=='6.6.2.48' for k in ('Version','NewVersion')),'BAR_TARGET','Exact native version/model witness required')
    require(all(not t.blob(q.file.payload) for sec in [s,*e.states] for t in sec.tokens if t.kind=='macro'),'BAR_MACRO','Macro-bearing bar is outside this contract')
    require(field(q,s,'WriteVar') in ('','None') and q.index.number(s,'ReadMemType',-1)==0 and q.index.number(s,'ReadLink',-1)==2 and address(field(q,s,'ReadVar')) is not None,'BAR_BINDING','Existing direct readonly register bar required')
    require(q.index.number(s,'CombineType',-1)==0 and field(q,s,'RelatedFileBrowserPartID')=='-1','BAR_DEPENDENCY','Grouped/browser bar excluded')
    require(all(not s.one(k,optional=True) for k in ('HiWordFirst','HiDwordFirst','GainValue','OffsetValue','DotNum','IntNum','ReadOffsetVar','OffsetLength')),'BAR_VARIANT','Unobserved scale/order/indirection variants excluded')
    require(q.index.number(s,'ShowRange',-1)==0 and q.index.number(s,'ShowTarget',-1)==0,'BAR_VARIANT','Enabled threshold/target variants excluded')

def values(q,e,op,contract,profile,sources):
    owner(q,e);s=e.section;d=op['witness'];w=sources.get(d['source_sha256'])
    require(w is not None,'BAR_WITNESS','Immutable native witness required')
    we=w.element(d['page_id'],d['element_id']);owner(w,we)
    require(element_hash(w,we)==d['element_sha256'],'BAR_WITNESS_HASH','Exact witness owner required')
    require((w.index.number(we.section,'MemLen'),w.index.number(we.section,'MemFmt'))==(2,5),'BAR_WITNESS_TYPE','Actual native DoubleWord/Floating Type3.1 witness required')
    require((q.index.number(s,'MemLen'),q.index.number(s,'MemFmt')) in ((1,2),(2,5)),'BAR_SOURCE_TYPE','Only observed WORD1 or REAL2 source bar')
    require(field(q,s,'MinValue')=='0' and field(q,s,'MaxValue')=='100' and q.index.number(s,'MinMaxVariation',-1)==0 and q.index.number(s,'Variation',-1)==0,'BAR_RANGE','Only existing constant0..100 bar; variable limits not imported')
    b=op.get('binding')
    require(isinstance(b,dict) and set(b)=={'address','type','access','link','station'} and b.get('type')=='REAL' and b.get('access')=='READ_ONLY','BAR_BINDING_SPEC','Exact readonly REAL binding required')
    require(isinstance(b['address'],str) and re.fullmatch('D[0-9]+',b['address']) and b['link']==profile['link'] and type(b['station']) is int and b['station']==profile['station'],'BAR_BINDING_SPEC','Explicit profiled direct register identity required')
    tag=contract_rows(contract).get(b['address'])
    require(tag is not None and tag['type']=='REAL' and type(tag['words']) is int and tag['words']==2 and tag['access']=='READ_ONLY','BAR_TAG','Exact readonly REAL2 contract entry required')
    require(not any(k in tag for k in ('HiWordFirst','HiDwordFirst','numeric_input','enum')),'BAR_ORDER','Explicit order/scaling/enum contract needs separately observed bar fields')
    result=dict(MemLen=2,MemFmt=5,ReadVar='{'+b['link']+'}'+str(b['station'])+'@'+b['address'],ReadLink=2)
    return result,dict(source_sha256=d['source_sha256'],element_sha256=d['element_sha256'],family=[3,1],MemLen=2,MemFmt=5,source_only=True,word_order_runtime='NOT_QUALIFIED')

def readback(before,e,after,fe,op,contract):
    owner(after,fe)
    require((after.index.number(fe.section,'MemLen'),after.index.number(fe.section,'MemFmt'))==(2,5),'BAR_READBACK','REAL2 must survive native encode/reopen')
    require(address(field(after,fe.section,'ReadVar'))=={k:op['binding'][k] for k in ('address','link','station')},'BAR_READBACK','Exact target binding must survive')
    require([(s.name,[t.key for t in s.tokens]) for s in [e.section,*e.states]]==[(s.name,[t.key for t in s.tokens]) for s in [fe.section,*fe.states]],'BAR_PRESERVE','Native field/section structure must be unchanged')
    restored=block(after,fe.section.start,fe.end,[token_patch(after,fe.section,k,field(before,e.section,k),'restore owned field') for k in OWNED])
    require(restored==before.file.payload[e.section.start:e.end],'BAR_PRESERVE','Every byte except four owned scalar fields must be exact')
    check_binding(after,fe,contract)
    return dict(status='PASS_FILE_ONLY',type='REAL',words=2,minimum='0',maximum='100',changed_fields=sorted(k for k in OWNED if field(before,e.section,k)!=field(after,fe.section,k)),geometry_style_security_and_all_other_bytes_exact=True,native_qualified=False,runtime_qualified=False)
