# SPDX-License-Identifier: Apache-2.0
"""Append one RGB24 background; never mutate a shared source frame."""
import base64,struct
from .hmi4_bootstrap import *

FIELDS={'op','page_id','expected_page_sha256','png_base64','expected_dib_sha256','expected_png_sha256','shared_page_ids'}

def prepare(q,frame,op,operations,frames=None):
    from .hmi4_transaction import png_dib
    from universal_diascreen_hmi.preview import decode_dib
    require(set(op)==FIELDS and len(operations)==1,'PAGE_BACKGROUND_SCOPE','Independent background owns only one existing page offset in a separate stage')
    require(frame is not None,'BACKGROUND','Reviewed background bank required')
    require(frames is not None and len([f for f in frames if f.section=='Background'])==1,'BACKGROUND_AMBIGUOUS','Exactly one reviewed Background bank required')
    p=q.page(op['page_id']);offset=q.index.number(p.section,'PictureOffset')
    owners=sorted(x.page_id for x in q.pages if q.index.number(x.section,'PictureOffset')==offset)
    require(isinstance(op['shared_page_ids'],list) and all(type(x)is int for x in op['shared_page_ids']) and op['shared_page_ids']==owners,'BACKGROUND_SHARED','Exact complete source shared-owner list required')
    require(type(offset)is int and offset>=0 and frame.blob_start+offset+1152040<=frame.blob_end,'DIB_OWNER','Existing bounded RGB24 frame required')
    old=q.file.payload[frame.blob_start+offset:frame.blob_start+offset+1152040]
    require(struct.unpack('<IiiHHI',old[:20])==(40,800,480,1,24,0),'DIB_OWNER','Observed uncompressed positive-height RGB24 header required')
    decoded=decode_dib(old,0)
    require(decoded['width']==800 and decoded['height']==480 and sha(old)==op['expected_dib_sha256'],'DIB_OWNER','Exact source800x480 RGB24 DIB hash required')
    new=png_dib(op['png_base64'])
    raw=base64.b64decode(op['png_base64'],validate=True)
    from PIL import Image
    from io import BytesIO
    with Image.open(BytesIO(raw)) as image:
        require(getattr(image,'n_frames',1)==1 and not getattr(image,'is_animated',False),'PNG_ANIMATED','Only one static PNG frame is qualified')
        require(image.get_format_mimetype()=='image/png' and 'transparency' not in image.info,'PNG_OPAQUE','Only static opaque PNG without transparency metadata is qualified')
    require(sha(raw)==op['expected_png_sha256'],'PNG_HASH','Exact PNG bytes hash required')
    return new,dict(source_offset=offset,source_dib_sha256=sha(old),png_sha256=sha(raw),new_dib_sha256=sha(new),source_shared_page_ids=owners)

def readback(q,source_frame,final,new_frame,op,detail):
    from .hmi4_transaction import block
    pid=op['page_id'];p=q.page(pid);f=final.page(pid)
    old_offset=q.index.number(p.section,'PictureOffset');new_offset=final.index.number(f.section,'PictureOffset')
    oldbank=q.file.payload[source_frame.blob_start:source_frame.blob_end]
    newbank=final.file.payload[new_frame.blob_start:new_frame.blob_end]
    require(new_offset==len(oldbank) and len(newbank)==len(oldbank)+1152040 and newbank[:len(oldbank)]==oldbank and sha(newbank[len(oldbank):])==detail['new_dib_sha256'],'PAGE_BACKGROUND_READBACK','Only one exact DIB appended; old bank must remain byte exact')
    require(q.file.payload[q.index.tail_start:source_frame.length_start]==final.file.payload[final.index.tail_start:new_frame.length_start] and q.file.payload[source_frame.blob_end:]==final.file.payload[new_frame.blob_end:],'PAGE_BACKGROUND_READBACK','Every other opaque resource byte must remain exact')
    require([x.page_id for x in q.pages]==[x.page_id for x in final.pages],'PAGE_BACKGROUND_READBACK','No page added or removed')
    for sp in q.pages:
        fp=final.page(sp.page_id)
        if sp.page_id!=pid:
            require(q.file.payload[sp.section.start:sp.end]==final.file.payload[fp.section.start:fp.end],'PAGE_BACKGROUND_READBACK','Every other page remains byte exact')
        else:
            patched=block(final,fp.section.start,fp.end,[token_patch(final,fp.section,'PictureOffset',old_offset,'restore independent background offset')])
            require(patched==q.file.payload[sp.section.start:sp.end],'PAGE_BACKGROUND_READBACK','Only target PictureOffset may change')
    return dict(target_page_id=pid,old_offset=old_offset,new_offset=new_offset,old_bank_bytes_exact=True,other_opaque_resources_exact=True,other_pages_bytes_exact=True,target_offset_only=True,new_dib_sha256=detail['new_dib_sha256'])
