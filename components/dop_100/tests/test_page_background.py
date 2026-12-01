# SPDX-License-Identifier: Apache-2.0
"""Actual shared-source DIB is retained when one page receives an append."""
from pathlib import Path
from copy import deepcopy
from io import BytesIO
import base64,sys,unittest
from universal_diascreen_hmi.extended.hmi4_bootstrap import *
from universal_diascreen_hmi.extended.hmi4_inspect import field
from tests.test_extended import fixture
try:from PIL import Image
except ImportError:Image=None
from universal_diascreen_hmi.extended import hmi4_transaction as tx,page_background as bg

@unittest.skipUnless(Image is not None,'Optional pinned Pillow visuals dependency unavailable')
class PageBackgroundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw,cls.profile=fixture();cls.q=Project(cls.raw)
        cls.frame=next(f for f in validate_reviewed_resources(cls.q,cls.profile['reviewed_resources']) if f.section=='Background')
        cls.pid=1;cls.page=cls.q.page(cls.pid);cls.offset=cls.q.index.number(cls.page.section,'PictureOffset')
        cls.owners=sorted(p.page_id for p in cls.q.pages if cls.q.index.number(p.section,'PictureOffset')==cls.offset)
        assert len(cls.owners)>1
        b=BytesIO();Image.new('RGB',(800,480),(12,34,56)).save(b,format='PNG');cls.png=b.getvalue()
    def op(self):
        return dict(op='edit_page',page_id=self.pid,expected_page_sha256=sha(self.q.file.payload[self.page.section.start:self.page.end]),png_base64=base64.b64encode(self.png).decode(),expected_dib_sha256=sha(self.q.file.payload[self.frame.blob_start+self.offset:self.frame.blob_start+self.offset+1152040]),expected_png_sha256=sha(self.png),shared_page_ids=self.owners.copy())
    def build(self,op):return tx.build(self.raw,self.profile,dict(version=1,operations=[op]))
    def refused(self,code,fn):
        with self.assertRaises(Exception) as cm:fn()
        self.assertEqual(getattr(cm.exception,'code',None),code,str(cm.exception))
    def test_actual_shared_page_append_preserves_old_bank_every_other_page_and_application(self):
        b=self.build(self.op());f=Project(b['candidate']);detail=b['proof']['operations'][0]['page_background_readback']
        self.assertTrue(detail['old_bank_bytes_exact'] and detail['other_pages_bytes_exact'] and detail['target_offset_only'])
        self.assertEqual(len(f.pages),len(self.q.pages));self.assertEqual(f.file.thumbnail,self.q.file.thumbnail)
        self.assertEqual(f.file.payload[:f.pages[0].section.start],self.q.file.payload[:self.q.pages[0].section.start])
        self.assertTrue(b['proof']['exact_inverse']);self.assertEqual(b['proof']['resource_DIB_appends'],1)
        profile_check(Project(b['candidate']),b['profile'])
    def test_wrong_page_dib_png_and_shared_owner_hashes_refuse(self):
        op=self.op();op['expected_page_sha256']='0'*64;self.refused('PAGE_DRIFT',lambda:self.build(op))
        for key,code in [('expected_dib_sha256','DIB_OWNER'),('expected_png_sha256','PNG_HASH')]:
            op=self.op();op[key]='0'*64;self.refused(code,lambda:bg.prepare(self.q,self.frame,op,[op],[self.frame]))
        for values in [[],[self.pid],self.owners+[65534],[True,*self.owners]]:
            op=self.op();op['shared_page_ids']=values;self.refused('BACKGROUND_SHARED',lambda:bg.prepare(self.q,self.frame,op,[op],[self.frame]))
    def test_unknown_fields_combined_operations_and_missing_hash_refuse(self):
        for change in ('name','missing','second'):
            op=self.op()
            if change=='name':op['name']='NO_HEADER_EDIT'
            if change=='missing':del op['expected_png_sha256']
            self.refused('PAGE_BACKGROUND_SCOPE',lambda:bg.prepare(self.q,self.frame,op,[op,deepcopy(op)] if change=='second' else [op],[self.frame]))
    def test_ambiguous_background_and_animated_png_refuse(self):
        op=self.op();self.refused('BACKGROUND_AMBIGUOUS',lambda:bg.prepare(self.q,self.frame,op,[op],[self.frame,self.frame]))
        b=BytesIO();a=Image.new('RGB',(800,480),(0,0,0));z=Image.new('RGB',(800,480),(255,0,0));a.save(b,format='PNG',save_all=True,append_images=[z],duration=100,loop=0)
        op=self.op();op['png_base64']=base64.b64encode(b.getvalue()).decode();op['expected_png_sha256']=sha(b.getvalue());self.refused('PNG_ANIMATED',lambda:bg.prepare(self.q,self.frame,op,[op],[self.frame]))
    def test_invalid_png_dimensions_mode_or_format_refuse(self):
        for mode,size,fmt in [('RGB',(1,1),'PNG'),('RGBA',(800,480),'PNG'),('RGB',(800,480),'BMP')]:
            buf=BytesIO();Image.new(mode,size).save(buf,format=fmt);op=self.op();op['png_base64']=base64.b64encode(buf.getvalue()).decode();op['expected_png_sha256']=sha(buf.getvalue());self.refused('PNG',lambda:bg.prepare(self.q,self.frame,op,[op],[self.frame]))
        op=self.op();op['png_base64']='not base64';self.refused('PNG',lambda:bg.prepare(self.q,self.frame,op,[op],[self.frame]))
    def test_rgb_trns_and_single_frame_apng_refuse(self):
        import struct,zlib
        b=BytesIO();Image.new('RGB',(800,480),(1,2,3)).save(b,format='PNG',transparency=(1,2,3))
        op=self.op();op['png_base64']=base64.b64encode(b.getvalue()).decode();op['expected_png_sha256']=sha(b.getvalue());self.refused('PNG_OPAQUE',lambda:bg.prepare(self.q,self.frame,op,[op],[self.frame]))
        # A valid one-frame APNG uses acTL+fcTL before the ordinary IDAT.
        def chunk(k,data):return struct.pack('>I',len(data))+k+data+struct.pack('>I',zlib.crc32(k+data)&0xffffffff)
        a=self.png;pos=a.index(b'IDAT')-4;raw=a[:pos]+chunk(b'acTL',struct.pack('>II',1,0))+chunk(b'fcTL',struct.pack('>IIIIIHHBB',0,800,480,0,0,1,10,0,0))+a[pos:]
        op=self.op();op['png_base64']=base64.b64encode(raw).decode();op['expected_png_sha256']=sha(raw);self.refused('PNG_OPAQUE',lambda:bg.prepare(self.q,self.frame,op,[op],[self.frame]))

if __name__=='__main__':unittest.main()
