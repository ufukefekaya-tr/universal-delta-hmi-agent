# SPDX-License-Identifier: Apache-2.0
"""Historical State Graphic metadata fixtures for refusal tests, not text-display proof."""
import unittest,tempfile
from pathlib import Path
from copy import deepcopy
from tests.test_extended import fixture as base_fixture
from universal_diascreen_hmi.operations import token_patch
from tests.fixtures import line,wide
from universal_diascreen_hmi.extended.hmi4_bootstrap import *
from universal_diascreen_hmi.extended.hmi4_service import Service
from universal_diascreen_hmi.extended.hmi4_inspect import element_hash,audit_contract,native_type
from universal_diascreen_hmi.extended import state_lookup as lookup,hmi4_transaction as tx

def fixture():
 raw,p=base_fixture();q=Project(raw);e=q.element(1,13);patch=token_patch(q,e.section,'ReadVar','{'+p['link']+'}'+str(p['station'])+'@M13','neutral direct source read')
 patches=[patch,Patch(e.states[0].start,e.states[0].start,b'',line('ReadLink',2),'neutral direct-link2 source')];body,_=apply_spans(q.file.payload,patches);out=q.file.encode(body);p['reviewed_resources']=tx.map_resources(q,p,body,patches);p['indexed_layout_sha256']=layout_digest(Project(out));return out,p

def donor_fixture(raw):
 q=Project(raw);e=q.element(1,10)
 header=dict(Type=7,SubType=1,CombineType=0,X=10,Y=10,Width=200,Height=40,Style=32768,BorderColor=11842740,ReadMemType=0,ReadLink=1,ReadVar='$1',MemLen=1,MemFmt=2,Level=0,antialiasing=0,bFreeze=0,AutoResizeByText=0,AutoResizeMargin=0,nPartsID=10,RelatedFileBrowserPartID=-1,ChangeTime=500,VisibleLink=1,VisibleVar='None',VisibleCondition=1)
 head=b'[Element]\r\n'+b''.join(line(k,v)for k,v in header.items())+b''.join(wide('wDescTextLen'+str(n),'')for n in range(3));frames=[]
 for value in (0,1):
  fields={k:0 for k in lookup.STATE if not k.startswith('wTextLen')};fields.update(Value=value,FontAlign=33,PictureAlign=34,TransEffect=1,StretchMode=2,FgFillType=1,FgFillStyle=1,FgFillAngleArg='None',FgFillXArg='None',FgFillYArg='None')
  for n in range(3):fields.update({'FontSize'+str(n):14,'FontRatio'+str(n):100,'FontName'+str(n):'Arial'})
  frames.append(b'[State]\r\n'+b''.join(line(k,v)for k,v in sorted(fields.items()))+b''.join(wide('wTextLen'+str(n),'')for n in range(3)))
 body=q.file.payload[:e.section.start]+head+b''.join(frames)+q.file.payload[e.end:];return q.file.encode(body)
