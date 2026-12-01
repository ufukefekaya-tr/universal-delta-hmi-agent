# SPDX-License-Identifier: Apache-2.0
"""Actual Type2 WORD witness; explicit nonnegative INT view, never State Graphic."""
import re
from .hmi4_bootstrap import *
from .hmi4_inspect import field,family,address,element_hash,contract_rows

FILL=('FgFillColor','FgFillEndColor',*[f'FgFillStopColor{i}' for i in range(5)])
STATE_OWNED={'Value','FontAlign','FontBold','FontColor','BgColor','FgColor',*FILL,*[f'wTextLen{i}'for i in range(3)],*[f'FontSize{i}'for i in range(3)]}
HEADER=set('Type SubType CombineType X Y Width Height Style BorderColor ReadMemType ReadLink ReadVar MemLen MemFmt Level antialiasing bFreeze AutoResizeByText AutoResizeMargin nPartsID RelatedFileBrowserPartID VisibleCondition ShowTempDraw'.split())
STATE=set('Value FgColor BgColor FillStyle BorderStyle FontColor FontAlign FontBold FontItalic FontUnderline FgFillType FgFillColor FgFillEndColor FgFillStopPos0 FgFillStopPos1 FgFillStopPos2 FgFillStopPos3 FgFillStopPos4 FgFillStopColor0 FgFillStopColor1 FgFillStopColor2 FgFillStopColor3 FgFillStopColor4 FgFillStyle FgFillAngleArg FgFillXArg FgFillYArg UsePictureCoord PictureAlign TransEffect TransColor StretchMode PictureStretch Twinkles'.split())

def schema(sec,base,language_fields,wide_fields):
    names=[t.key for t in sec.tokens]
    choices=[base|{f'{stem}{i}'for stem in language_fields for i in range(n)}for n in (1,3)]
    require(len(names)==len(set(names))and set(names)in choices and all(t.kind==('wide'if any(t.key.startswith(stem)for stem in wide_fields)else'scalar')for t in sec.tokens),'WORD_LAMP_SCHEMA','Only exact witnessed mono/three-language scalar and counted-text owner shapes are qualified')

def owner(q,e,word=True):
    s=e.section
    require(family(q,e)==(2,1) and field(q,q.app,'ModelName')=='268502788' and all(field(q,q.app,k)=='6.6.2.48'for k in ('Version','NewVersion')),'WORD_LAMP_FAMILY','Observed Type2/Sub1 exact native version/model only')
    require((q.index.number(s,'MemLen',-1),q.index.number(s,'MemFmt',-1))==(1 if word else 0,2),'WORD_LAMP_FORMAT','Observed WORD1/unsigned or BOOL source required')
    require(q.index.number(s,'Style',-1)==3,'WORD_LAMP_STYLE','Only witnessed transparent Style3 is qualified; fill visibility is not claimed')
    require(all(not t.blob(q.file.payload)for sec in [s,*e.states]for t in sec.tokens if t.kind=='macro'),'WORD_LAMP_MACRO','Macro-bearing owner excluded')
    b=address(field(q,s,'ReadVar'))
    require(b is not None and b['address'].startswith('D' if word else 'M') and field(q,s,'WriteVar')in ('','None') and q.index.number(s,'ReadMemType',-1)==0 and q.index.number(s,'ReadLink',-1)==2,'WORD_LAMP_BINDING','Direct readonly register source required')
    require(b['link']==field(q,q.app,'CommName1') and b['station']==q.index.number(q.app,'DefPLCStationNr1',-1),'WORD_LAMP_ENDPOINT','Binding must equal the exact native application link and station')
    require(q.index.number(s,'OffsetLength',0)==0 and field(q,s,'ReadOffsetVar')in ('','None') and field(q,s,'WriteOffsetVar')in ('','None'),'WORD_LAMP_INDIRECT','Indirect addressing excluded')
    require(q.index.number(s,'Level',0)==0 and q.index.number(s,'CombineType',0)==0 and q.index.number(s,'rPartID',-1)==-1 and q.index.number(s,'RelatedFileBrowserPartID',-1)==-1 and q.index.number(s,'EventID',0)==0 and field(q,s,'VisibleVar')in ('','None'),'WORD_LAMP_DEPENDENCY','Security/group/event/browser/visibility variants excluded')
    require(not any(t.key and t.key.endswith(('PartID','EventID')) and t.key not in ('nPartsID','rPartID','RelatedFileBrowserPartID','EventID')for t in s.tokens),'WORD_LAMP_DEPENDENCY','Unknown outgoing dependency excluded')
    pages=[p for p in q.pages if any(x is e for x in p.elements)]
    require(len(pages)==1,'WORD_LAMP_OWNER','Exactly one indexed source owner required')
    eid=q.index.number(s,'nPartsID')
    incoming_sections=[pages[0].section,*pages[0].aux]
    for other in pages[0].elements:
        if other is not e:incoming_sections.extend([other.section,*other.states])
    for sec in incoming_sections:
            for t in sec.tokens:
                if t.key and t.key!='nPartsID' and t.key.endswith('PartID'):
                    require(t.kind=='scalar' and re.fullmatch(rb'-?[0-9]{1,12}',t.value)is not None and int(t.value)!=eid,'WORD_LAMP_DEPENDENCY','Incoming or ambiguous owner references excluded')
    require(all(not(t.key and t.key.endswith('Var')) or t.key=='ReadVar' or field(q,s,t.key)in ('','None')for t in s.tokens),'WORD_LAMP_VARIANT','Dynamic owner variants excluded')
    require(all(not s.one(k,optional=True)for k in ('HiWordFirst','HiDwordFirst','GainValue','OffsetValue','DotNum','IntNum')),'WORD_LAMP_VARIANT','Scale/order variants excluded')
    schema(s,HEADER,('wDescTextLen',),('wDescTextLen',))
    values=[q.index.number(st,'Value')for st in e.states]
    require(1<=len(values)<=128 and values==list(range(len(values))) and (word or values==[0,1]),'WORD_LAMP_STATES','Dense bounded source state frames required')
    for st in e.states:
        require(not any(t.key and t.key.endswith(('PartID','EventID'))for t in st.tokens),'WORD_LAMP_DEPENDENCY','State references excluded')
        require(all(t.kind in ('scalar','wide','macro')for t in st.tokens) and all(not(t.key and t.key.endswith('Var')) or field(q,st,t.key)in ('','None')for t in st.tokens),'WORD_LAMP_VARIANT','Unknown counted or dynamic-state variants excluded')
        require(st.one('wTextLen0',optional=True)is not None,'WORD_LAMP_TEXT','Native text-bearing state required')
        schema(st,STATE,('FontSize','FontRatio','FontName','wTextLen'),('wTextLen',))
    return values

def domain(tag):
    require(tag.get('type')=='INT' and type(tag.get('words'))is int and tag['words']==1 and tag.get('access')=='READ_ONLY','WORD_LAMP_TAG','Readonly INT1 positive view required')
    require(not any(k in tag for k in ('HiWordFirst','HiDwordFirst','numeric_input','gain','offset')),'WORD_LAMP_TAG','No order/scale/input credit for WORD view')
    vals=tag.get('enum');require(isinstance(vals,(dict,list)) and 1<=len(vals)<=128,'WORD_LAMP_ENUM','Complete explicit enum domain required')
    require(all(type(v)is int or isinstance(v,str)and re.fullmatch(r'[0-9]{1,3}',v)for v in vals),'WORD_LAMP_ENUM','Exact nonnegative integer enum keys required')
    nums=[int(v)for v in vals];require(len(set(nums))==len(nums) and all(0<=v<=127 for v in nums),'WORD_LAMP_ENUM','Unique nonnegative bounded view values required');return set(nums)

def audit(q,e,tag):
    values=owner(q,e);produced=domain(tag)
    if 'level' in tag:require(type(tag['level'])is int and tag['level']==q.index.number(e.section,'Level',0),'WORD_LAMP_TAG','Declared view security level must match native owner')
    require(values==list(range(max(produced)+1)),'WORD_LAMP_COVERAGE','Dense native frames must cover the exact view domain')
    for st in e.states:
        if q.index.number(st,'Value')not in produced:
            require(all(not q.index.text(st,'wTextLen'+str(n),'').rstrip('\0')for n in range(3)),'WORD_LAMP_HOLE','Undeclared holes must remain blank')
    return dict(native_format='WORD1_UNSIGNED',contract_view='INT1_NONNEGATIVE_ENUM',domain=sorted(produced),states=len(values),audit_level='GUARDED_NATIVE_SHAPE_AND_ENUM_VIEW_ONLY',witness_provenance_accepted_by_raw_audit=False,state_expansion_vendor_qualified=False,runtime_qualified=False)

def build(q,e,op,contract,profile,sources):
    from .hmi4_transaction import block,texts,rgb_colorref,STYLE
    require(set(op)=={'op','page_id','element_id','expected_element_sha256','witness','binding','template_state_value','expected_template_state_sha256','state_count_mode','states'},'WORD_LAMP_SPEC','Exact WORD operation fields required')
    require(type(op['template_state_value'])is int and op['template_state_value']in (0,1),'WORD_LAMP_TEMPLATE','Exact BOOL state0/1 template selector required')
    d=op['witness'];require(isinstance(d,dict)and set(d)=={'path','source_sha256','page_id','element_id','element_sha256'}and all(type(d[k])is int and 0<=d[k]<=65534 for k in ('page_id','element_id')),'WORD_LAMP_WITNESS','Exact immutable witness descriptor required')
    hash_value(d['source_sha256']);hash_value(d['element_sha256'])
    owner(q,e,False);d=op['witness'];dq=sources.get(d['source_sha256']);require(dq is not None,'WORD_LAMP_WITNESS','Immutable native WORD witness required')
    require(profile['link']==field(q,q.app,'CommName1') and type(profile['station'])is int and profile['station']==q.index.number(q.app,'DefPLCStationNr1',-1),'WORD_LAMP_ENDPOINT','Profile must match the native application endpoint')
    we=dq.element(d['page_id'],d['element_id']);require(element_hash(dq,we)==d['element_sha256'],'WORD_LAMP_WITNESS_HASH','Exact source WORD owner hash required')
    require(owner(dq,we)==[0,1,2,3],'WORD_LAMP_WITNESS','Actual four-state native WORD witness required')
    binding=op.get('binding');require(isinstance(binding,dict)and set(binding)=={'address','type','access','link','station'}and binding['type']=='INT'and binding['access']=='READ_ONLY'and binding['link']==profile['link']and type(binding['station'])is int and binding['station']==profile['station'] and isinstance(binding['address'],str) and re.fullmatch(r'D[0-9]+',binding['address']),'WORD_LAMP_BINDING','Exact profiled readonly INT view binding required')
    tag=contract_rows(contract).get(binding['address']);require(tag is not None,'TAG_MISSING','Exact enum tag required');produced=domain(tag);count=max(produced)+1
    mode=op.get('state_count_mode');require(mode in ('observed_4','source_frame_expansion')and ((mode=='observed_4'and count==4)or(mode=='source_frame_expansion'and count!=4)),'WORD_LAMP_COUNT_MODE','Four-state witness acceptance and expanded frame construction are separate modes')
    template=next((s for s in e.states if q.index.number(s,'Value')==op.get('template_state_value')),None)
    require(template is not None and op.get('expected_template_state_sha256')==sha(q.file.payload[template.start:template.end]),'WORD_LAMP_TEMPLATE','Exact same-source multilingual BOOL state template required')
    require(all(template.one(k,optional=True)is not None for k in STATE_OWNED|{f'FontName{i}'for i in range(3)}),'WORD_LAMP_TEMPLATE','All three native language fields and seven fill fields must already exist')
    rows=op.get('states');require(isinstance(rows,list)and len(rows)==count and [r.get('value')if isinstance(r,dict)else None for r in rows]==list(range(count)),'WORD_LAMP_COVERAGE','Explicit dense unique ordered states required')
    frames=[]
    for row in rows:
        require(set(row)=={'value','texts','sizes','alignment','bold','colors'}and type(row['value'])is int,'WORD_LAMP_STATE','Exact native state specification required')
        captions=texts(row['texts']);require(row['value']in produced or all(not x for x in captions),'WORD_LAMP_HOLE','No invented message for a hole')
        require(isinstance(row['sizes'],list)and len(row['sizes'])==3 and all(type(x)is int and 8<=x<=56 for x in row['sizes']),'FONT','Three bounded font sizes required')
        require(type(row['alignment'])is int and row['alignment']in STYLE['FontAlign']and type(row['bold'])is int and row['bold']in STYLE['FontBold'],'STYLE','Observed native alignment/bold required')
        colors=row['colors'];require(isinstance(colors,dict)and set(colors)=={'font','background','foreground'},'COLOR','Explicit RGB font/background/foreground required')
        values=dict(Value=row['value'],FontAlign=row['alignment'],FontBold=row['bold'],FontColor=rgb_colorref(colors['font']),BgColor=rgb_colorref(colors['background']),FgColor=rgb_colorref(colors['foreground']))
        values.update({k:rgb_colorref(colors['foreground'])for k in FILL})
        for i in range(3):values['wTextLen'+str(i)]=captions[i];values['FontSize'+str(i)]=row['sizes'][i]
        frames.append(block(q,template.start,template.end,[token_patch(q,template,k,v,'WORD lamp observed native state fields')for k,v in values.items()]))
    header=block(q,e.section.start,e.states[0].start,[token_patch(q,e.section,'MemLen',1,'witnessed WORD width'),token_patch(q,e.section,'ReadVar','{'+binding['link']+'}'+str(binding['station'])+'@'+binding['address'],'WORD view binding')])
    return header+b''.join(frames),dict(witness_source_sha256=d['source_sha256'],witness_owner_sha256=d['element_sha256'],observed_witness_states=4,constructed_states=count,state_count_mode=mode,state_count_vendor_qualified=False,native_format='WORD1_UNSIGNED',contract_view='INT1_NONNEGATIVE_ENUM',native_qualified=False,runtime_qualified=False)

def readback(q,e,final,fe,op,contract):
    from .hmi4_transaction import block,rgb_colorref
    detail=audit(final,fe,contract_rows(contract)[op['binding']['address']]);require(address(field(final,fe.section,'ReadVar'))=={k:op['binding'][k]for k in ('address','link','station')},'WORD_LAMP_READBACK','Exact profiled binding must survive')
    restored=block(final,fe.section.start,fe.states[0].start,[token_patch(final,fe.section,'MemLen',field(q,e.section,'MemLen'),'restore width'),token_patch(final,fe.section,'ReadVar',field(q,e.section,'ReadVar'),'restore binding')])
    require(restored==q.file.payload[e.section.start:e.states[0].start],'WORD_LAMP_PRESERVE','All other header bytes including geometry/style/security must be exact')
    template=next(s for s in e.states if q.index.number(s,'Value')==op['template_state_value'])
    for st,row in zip(fe.states,op['states']):
        require([final.index.text(st,'wTextLen'+str(i),'').rstrip('\0')for i in range(3)]==row['texts']and [final.index.number(st,'FontSize'+str(i))for i in range(3)]==row['sizes']and final.index.number(st,'FontAlign')==row['alignment']and final.index.number(st,'FontBold')==row['bold'],'WORD_LAMP_READBACK','Every state and language must survive')
        expected={'FontColor':rgb_colorref(row['colors']['font']),'BgColor':rgb_colorref(row['colors']['background']),'FgColor':rgb_colorref(row['colors']['foreground']),**{k:rgb_colorref(row['colors']['foreground'])for k in FILL}}
        require(all(final.index.number(st,k)==v for k,v in expected.items()),'WORD_LAMP_READBACK','All actual native colors must survive')
        restored=block(final,st.start,st.end,[token_patch(final,st,k,field(q,template,k)if k not in {f'wTextLen{i}'for i in range(3)}else q.index.text(template,k,'').rstrip('\0'),'restore state-owned token')for k in STATE_OWNED])
        require(restored==q.file.payload[template.start:template.end],'WORD_LAMP_PRESERVE','Every generated state is exact source template outside owned fields')
    return dict(**detail,header_except_width_binding_exact=True,state_template_inverse_exact=True,all_languages_read_back=True,native_qualified=False)
