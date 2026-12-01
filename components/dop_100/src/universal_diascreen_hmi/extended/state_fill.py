# SPDX-License-Identifier: Apache-2.0
"""Batch seven existing BOOL-lamp fill colors; no new native field or behavior."""
from .hmi4_bootstrap import *
from .hmi4_inspect import family,field,element_hash

FIELDS=('FgFillColor','FgFillEndColor',*(f'FgFillStopColor{i}'for i in range(5)))

def state_hash(q,s):return sha(q.file.payload[s.start:s.end])

def shape(q,e):
    s=e.section
    require(family(q,e)==(2,1) and q.index.number(s,'MemLen',-1)==0 and q.index.number(s,'MemFmt',-1)==2 and field(q,s,'WriteVar') in ('','None'),'STATE_FILL_OWNER','Existing readonly Type2/Sub1 native BOOL lamp required')
    require(all(not t.blob(q.file.payload)for sec in [s,*e.states]for t in sec.tokens if t.kind=='macro'),'STATE_FILL_MACRO','Macro-bearing controls remain outside atomic state fill')
    require(len(e.states)==2 and {q.index.number(st,'Value')for st in e.states}=={0,1},'STATE_FILL_STATES','Only existing native BOOL states0/1')
    for st in e.states:
        for key in FIELDS:
            t=st.one(key,optional=True)
            require(t is not None and t.kind=='scalar' and 1<=len(t.value)<=8 and t.value.isdigit() and 0<=int(t.value)<=0xffffff,'STATE_FILL_FIELDS','Seven existing bounded scalar COLORREF fields required; no synthesis')

def specification(q,e,op):
    shape(q,e);space=op.get('color_space');require(space in ('RGB','COLORREF'),'STATE_FILL_COLOR','Explicit RGB or COLORREF required')
    rows=op.get('states');require(isinstance(rows,list) and 1<=len(rows)<=2,'STATE_FILL_STATES','One or two explicit existing BOOL states')
    byvalue={q.index.number(st,'Value'):st for st in e.states};seen=set();out=[]
    for row in rows:
        require(isinstance(row,dict) and set(row)=={'value','expected_state_sha256','colors'},'STATE_FILL_SPEC','Exact state selector/hash/seven colors required')
        value=row['value'];require(type(value) is int and value in (0,1) and value not in seen,'STATE_FILL_STATES','Unique BOOL state values0/1 required');seen.add(value);st=byvalue[value]
        hash_value(row['expected_state_sha256']);require(row['expected_state_sha256']==state_hash(q,st),'STATE_FILL_DRIFT','Exact source state hash required')
        colors=row['colors'];require(isinstance(colors,dict) and set(colors)==set(FIELDS),'STATE_FILL_FIELDS','Exactly the seven legacy-qualified foreground fill fields')
        native={}
        for key,v in colors.items():
            if space=='RGB':
                from .hmi4_transaction import rgb_colorref
                native[key]=rgb_colorref(v)
            else:
                require(type(v) is int and 0<=v<=0xffffff,'STATE_FILL_COLOR','Bounded literal COLORREF integer required');native[key]=v
        out.append(dict(value=value,source_state_sha256=state_hash(q,st),colors=native))
    return out

def build(q,e,op):
    rows=specification(q,e,op);byvalue={q.index.number(st,'Value'):st for st in e.states};patches=[]
    for row in rows:
        patches.extend(token_patch(q,byvalue[row['value']],k,v,'atomic legacy-qualified fill color')for k,v in row['colors'].items())
    return block(q,e.section.start,e.end,patches),dict(states=rows,source_owner_sha256=element_hash(q,e),fields=list(FIELDS),scope='EXISTING_COLOR_FIELDS_ONLY',native_qualified=False)

def readback(q,e,final,fe,op):
    shape(final,fe);rows=specification(q,e,op);before={q.index.number(st,'Value'):st for st in e.states};after={final.index.number(st,'Value'):st for st in fe.states};restore=[]
    for row in rows:
        old,new=before[row['value']],after[row['value']]
        for key,v in row['colors'].items():
            require(final.index.number(new,key)==v,'STATE_FILL_READBACK','Exact fill colors must survive native encode/reopen')
            restore.append(token_patch(final,new,key,field(q,old,key),'restore owned fill field'))
    require(block(final,fe.section.start,fe.end,restore)==q.file.payload[e.section.start:e.end],'STATE_FILL_PRESERVE','All bytes outside requested seven color fields must be exact')
    return dict(status='PASS_FILE_ONLY',states=[r['value']for r in rows],fields=list(FIELDS),all_other_owner_bytes_exact=True,native_qualified=False,runtime_qualified=False)
