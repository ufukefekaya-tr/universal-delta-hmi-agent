# SPDX-License-Identifier: Apache-2.0
"""Shared reusable CLI/MCP service; no private project generator imports."""
from copy import deepcopy
from contextlib import ExitStack
import json
from .hmi4_bootstrap import *
from . import hmi4_inspect as inspect4
from . import hmi4_transaction as transaction
from . import hmi4_registry as reference
from . import hmi4_visual as visual
from . import hmi4_artifacts as artifacts
from . import source_intake, bv
from . import template_catalog, template_lifecycle, neutral_screens
class Service(CoreService):
    def __init__(self,workspace,*,allow_write=False,read_roots=()):
        for env in ('DIA_HMI_REFERENCE_ROOT','DIA_HMI_TEMPLATE_ROOT'):
            if os.environ.get(env):
                root=no_links(os.environ[env]).resolve(strict=True);work=no_links(workspace).resolve(strict=True)
                require(not(root.is_relative_to(work) or work.is_relative_to(root)),'CATALOG_OVERLAP','Host catalogs must be disjoint from workspace/effect roots')
        verify_release();reference_roots=[(reference.root()/e['dpa']['path']).parent for e in reference.registry()['deliveries']]
        super().__init__(workspace,allow_write=allow_write,read_roots=[*read_roots,*reference_roots])
        self.extension_identity=identity()
        with self.journal.connect() as db:
            row=db.execute('SELECT value FROM metadata WHERE name=?',('hmi4_engine_sha256',)).fetchone()
            require(row is None or row[0]==self.extension_identity,'ENGINE_DRIFT','Workspace belongs to different HMI4 engine')
            if row is None:db.execute('INSERT INTO metadata VALUES (?,?)',('hmi4_engine_sha256',self.extension_identity))
            db.execute('CREATE TABLE IF NOT EXISTS hmi4_bases (id TEXT PRIMARY KEY,raw BLOB NOT NULL,profile BLOB NOT NULL)')
        artifacts.init(self)
        template_lifecycle.init(self)
    def open_project(self,path,source_sha256,profile,profile_sha256):
        hash_value(source_sha256)
        with immutable_read(self._path(path)) as (raw,unchanged):
            require(sha(raw)==source_sha256,'SOURCE_HASH','Source changed before complete readback')
            q = source_intake.complete_prefix(Project(raw))
            if bv.is_bv(q):
                bv.check_profile(q, profile)
                source_intake.Walk(q).run()
            unchanged()
        return super().open_project(path,source_sha256,profile,profile_sha256)
    def _project(self):
        return source_intake.complete_prefix(super()._project())
    def intake_source_profile(self,path,source_sha256,expected_link,expected_station):
        require(identity()==self.extension_identity,'ENGINE_DRIFT','Source intake engine changed')
        with immutable_read(self._path(path)) as (raw,unchanged):
            result=source_intake.intake(raw,source_sha256,expected_link,expected_station);unchanged()
        require(identity()==self.extension_identity,'ENGINE_DRIFT','Source intake engine changed')
        return result
    def checked(self,candidate_sha256,inspected=False):
        self._loaded();hash_value(candidate_sha256);require(candidate_sha256==sha(self.current),'CANDIDATE_HASH','Wrong current native candidate')
        require(identity()==self.extension_identity,'ENGINE_DRIFT','Active engine files changed')
        if inspected:require(self.inspected_sha==candidate_sha256,'INSPECTION_REQUIRED','Inspect the exact current native source first')
    def write_scope(self):
        require(identity()==self.extension_identity,'ENGINE_DRIFT','Active engine changed')
        if self.current_profile and 'neutral_template_pins'in self.current_profile:
            template_catalog.require_pins(self.current_profile['neutral_template_pins'])
        if self.source is not None:
            forbidden={e['dpa']['sha256'] for e in reference.registry()['deliveries'] if e['status']=='USER_CANCELLED'}
            require(sha(self.source) not in forbidden and sha(self.current) not in forbidden,'CANCELLED_SOURCE','Cancelled machine revisions are historical read-only references')
    def capabilities(self):
        r=super().capabilities()
        for name in [n for n in r if n.startswith(('r06_','r07_','r08_','r09_'))]:r.pop(name)
        r.update(adapter_version=VERSION,engine_sha256=identity(),overall='SOURCE_QUALIFIED_NATIVE_FILE_SERVICES',active_reference=reference.registry()['active_revision'],vendor_qualified=False,device_access=False)
        r['source_integrity']=verify_release()
        r['native_transactions']=dict(implemented=True,headless=True,native_qualified=False,operations=['edit_element','numeric_display','bind_element','move_element','clone_element','replace_element','edit_page','clone_page','navigation','background_png'],types=['BOOL','INT','DINT','REAL'],source_owners='Explicit source block hashes; source-derived families; no new macro opcodes',preserved='Application/auth/global macros/prefix/thumbnail and unowned objects',page_limit=96)
        r['native_inspection']=dict(complete_indexed_inventory=True,numeric_fields=True,affine_scale=True,states_and_fonts=3,navigation=True,resources='REVIEWED_BOUNDARIES_ONLY',parameter_matrix='VERSIONED_REFERENCE_AND_ACTUAL_NATIVE')
        r['register_driver']='SOURCE_QUALIFIED_BOOL_INT_DINT_REAL_WIDGET_BINDINGS; not runtime driver qualification'
        r['typed_register_bindings']=dict(implemented=True,headless=True,types=['BOOL','INT','DINT','REAL'],tool='plan_register_import',native_tag_alias_table=False,word_order_runtime='NOT_QUALIFIED')
        r['numeric_scale_fields']=dict(implemented=True,headless=True,types=['INT','DINT','REAL'],native_qualified=False,tools=['configure_numeric_fields','plan_native_update','inspect_affine_scale'])
        r['native_visuals']=dict(font_fit=True,saved_layer_PNG=True,colorref='BGR',scope='SYNTHETIC_NOT_VENDOR_PIXELS')
        r['offline_project_package']=dict(implemented=True,headless=True,new_only=True,journal_reconciliation=True,vendor_transfer_package=False)
        r['contract_rebind']=dict(implemented=True,native_replay=False,required='Same declared ABI/meaning/scale/enums/limits; only source_digest can differ',PLC_runtime_accepted=False)
        r['retired_revisions_read_only']=True
        r['fresh_source_profile']=dict(tool='intake_source_profile',implemented=True,scope='COMPLETE_COUNTED_FRAMING_PROPOSAL; no old acceptance copied')
        r['incomplete_index']='OPEN_AND_PROJECT_VIEWS_REFUSE_INDEX_INCOMPLETE'
        r['native_transactions']['operations']+=['delete_element']
        r['state_lookup']=dict(implemented=False,status='WITHDRAWN_STATE_GRAPHIC_NOT_TEXT',family=[7,1],text_fields='IGNORED_BY_VENDOR',source_expectation_audit=False,native_qualified=False,runtime_qualified=False,requires='Actual text-capable native witness; no guessed enum or macro')
        r['native_transactions']['preserved_only_families']=[[3,1],[7,1]]
        r['native_transactions']['operations']+=['bar_real']
        r['bar_real']=dict(implemented=True,headless=True,family=[3,1],types=['REAL'],words=2,access='READ_ONLY',range='EXISTING_CONSTANT_0_TO_100',witness='IMMUTABLE_NATIVE_REAL_BAR',general_bar_writer=False,native_qualified=False,runtime_qualified=False)
        r['native_transactions']['operations']+=['visibility_none']
        r['visibility_none']=dict(implemented=True,headless=True,families=[[5,1],[10,6]],witness='SAME_SOURCE_SAME_FAMILY_NONE_1_1',readonly_macrofree=True,native_qualified=False,runtime_qualified=False)
        r['native_transactions']['operations']+=['state_fill']
        r['independent_page_background']=dict(implemented=True,headless=True,operation='edit_page',exact_page_dib_png_hashes=True,append_only=True,native_qualified=False)
        r['word_lamp']=dict(implemented=True,headless=True,family=[2,1],native_format='WORD1_UNSIGNED',contract_view='INT1_NONNEGATIVE_ENUM',observed_witness_states=4,file_constructor_max_states=128,state_expansion_vendor_qualified=False,native_qualified=False)
        r['native_transactions']['operations']+=['word_lamp', 'bv_alarm_caption']
        r['dop_107bv'] = dict(slot=0, driver='Delta DVP PLC', version='6.6.2.48',
                             alarm_readback='inspect_native_resource_banks',
                             native_qualified=False, runtime_qualified=False)
        r['state_fill']=dict(implemented=True,headless=True,family=[2,1],native_type='BOOL',fields=7,exact_state_hash=True,arbitrary_native_writer=False,native_qualified=False)
        r['source_login_clone']=dict(family=[12,3],credential_writer=False,retained_source_only=True)
        r['qualification_state']='SOURCE_BOUND_FILE_TESTED_VENDOR_UNQUALIFIED'
        from .tool_support import registry
        r['tool_support']=registry()
        r['qualified_templates']=dict(environment='DIA_HMI_TEMPLATE_ROOT',default='EMPTY_UNAVAILABLE',seed_bundled=False,
            creation='EXACT_TEMPLATE_BYTE_COPY',neutral_page_limit=128,arbitrary_model_conversion=False)
        r['deletion']=dict(level='CLOSED_INERT_INDEXED_EMPTY_RESOURCE_GRAPH_ONLY',unknown_dependency='REFUSED',
            macros_events_opaque_resources='NO_CLOSURE_NO_DELETE',legacy_and_native_same_guard=True)
        return r
    def list_deliveries(self):return reference.list_deliveries()
    def inspect_template(self,template_id):
        self.project_creation.engine();_,profile,info=template_catalog.load(template_id)
        return dict(**info,profile=profile,engine_sha256=identity(),seed_files_distributed=False)
    def create_project(self,template_id,output_path,seed_sha256,profile_sha256,catalog_sha256,engine_sha256):
        return template_lifecycle.propose(self,template_id,output_path,seed_sha256,profile_sha256,catalog_sha256,engine_sha256)
    def apply_project_plan(self,plan_sha256,approval_sha256):return template_lifecycle.apply(self,plan_sha256,approval_sha256)
    def configure_target(self,candidate_sha256,from_template_id,target_template_id,output_path):
        return template_lifecycle.configure(self,candidate_sha256,from_template_id,target_template_id,output_path)
    def inspect_target_configuration(self,candidate_sha256):
        self.checked(candidate_sha256);q=self._project()
        if bv.is_bv(q):
            actual = bv.check_profile(q, self.current_profile)
            return dict(candidate_sha256=candidate_sha256, model=bv.MODEL,
                        native_application_communication=actual, missing_native_fields=[],
                        status='NATIVE_READBACK_PASS', arbitrary_model_conversion=False,
                        vendor_qualified=False, runtime_driver_qualified=False)
        fields={'driver':'ControllerName1','link':'CommName1','station':'DefPLCStationNr1','interface':'Interface1','port':'PLCPort1','ipv4_integer':'PLCIP1','interface0':'Interface0'}
        numeric={'station','interface','port','ipv4_integer','interface0'};actual={}
        for key,field in fields.items():
            actual[key]=None if q.app.one(field,optional=True) is None else (q.index.number(q.app,field) if key in numeric else q.index.scalar(q.app,field))
        if actual['ipv4_integer'] is not None:
            import ipaddress
            require(0<=actual['ipv4_integer']<=0xffffffff,'TARGET_CONFIGURATION','Native IPv4 integer exceeds bounds')
            actual['ipv4']=str(ipaddress.IPv4Address(actual['ipv4_integer']))
        mismatches=[key for key in ('link','station') if actual[key] is not None and actual[key]!=self.current_profile[key]]
        require(not mismatches,'TARGET_CONFIGURATION','Native communication differs from declared profile: '+','.join(mismatches))
        missing=[key for key in fields if actual[key] is None]
        return dict(candidate_sha256=candidate_sha256,model=q.index.scalar(q.app,'ModelName'),
                    native_application_communication=actual,missing_native_fields=missing,status='PARTIAL_READBACK' if missing else 'NATIVE_READBACK_PASS',
                    declared_profile=dict(panel=self.current_profile['panel'],application_versions=self.current_profile['application_versions'],link=self.current_profile['link'],station=self.current_profile['station']),
                    arbitrary_model_conversion=False,vendor_qualified=False,runtime_driver_qualified=False)
    def inspect_native_resource_banks(self,candidate_sha256):
        from .native_resource_intake import inspect_banks
        return inspect_banks(self,candidate_sha256)
    def inspect_neutral_screens(self,candidate_sha256,template_id):return neutral_screens.inspect(self,candidate_sha256,template_id)
    def create_neutral_screen(self,candidate_sha256,template_id,new_page_id,name,background_color):
        require(isinstance(name,str),'NEUTRAL_PAGE_NAME','String page name required')
        try:name.encode('utf-16-le','strict')
        except UnicodeEncodeError:require(False,'NEUTRAL_PAGE_NAME','Invalid Unicode page name')
        inspected=self.inspect_neutral_screens(candidate_sha256,template_id)
        spec=dict(version=1,operations=[dict(op='create_neutral_screen',template_pins=inspected['template_pins'],new_page_id=new_page_id,name=name,background_color=background_color)])
        return self.plan_native_update(candidate_sha256,spec,sha(canonical(spec)))
    def current_delivery(self):
        e=reference.entry();return dict(active_revision=e['revision'],status=e['status'],dpa_path=e['dpa']['path'],candidate_sha256=e['dpa']['sha256'],profile_sha256=e['profile_sha256'],endpoint=e.get('endpoint'),vendor_compile='NOT_RUN')
    def open_delivery(self,revision,candidate_sha256,profile_sha256,stage_source=True):
        e,raw,profile=reference.load(revision);require(candidate_sha256==sha(raw) and profile_sha256==sha(canonical(profile)),'REFERENCE_HASH','Explicit reference candidate/profile pins required')
        if stage_source:
            require(e['status']!='USER_CANCELLED','CANCELLED_SOURCE','Cancelled reference cannot be staged for editing')
            require(self.allow_write,'WRITE_DISABLED','--allow-write required to stage a new immutable workspace source')
            name='source_'+e['revision']+'_'+candidate_sha256[:12]+'.dpa';p=no_links(self.workspace/name)
            if p.exists():
                with immutable_read(p) as (b,unchanged):require(b==raw,'SOURCE_DRIFT','Staged source differs');unchanged()
            else:write_new(p,raw)
            path=name
        else:path=str(reference.root()/e['dpa']['path'])
        opened=super().open_project(path,candidate_sha256,profile,profile_sha256)
        return {**opened,'reference_revision':e['revision'],'reference_status':e['status'],'staged_source':stage_source}
    def inspect_native_catalog(self,candidate_sha256,page_id=None):
        self.checked(candidate_sha256);r=inspect4.inventory(self._project(),self.current_profile,page_id);r['state_lookups']=self.current_profile.get('state_lookups',[]);return r
    def inspect_numeric_bindings(self,candidate_sha256):
        self.checked(candidate_sha256);q=self._project()
        return dict(candidate_sha256=candidate_sha256,items=[inspect4.row(q,p,e) for p in q.pages for e in p.elements if inspect4.numeric(q,e) is not None],native_qualified=False)
    def inspect_numeric_fields(self,candidate_sha256,page_id,element_id):
        self.checked(candidate_sha256);q=self._project();e=q.element(page_id,element_id);require(inspect4.numeric(q,e) is not None,'NUMERIC_FAMILY','Numeric source family required')
        return inspect4.row(q,q.page(page_id),e)
    def configure_numeric_fields(self,candidate_sha256,page_id,element_id,expected_element_sha256,spec):
        self.checked(candidate_sha256,inspected=True);require(isinstance(spec,dict) and set(spec)=={'gain','offset','integer_digits','decimals'},'NUMERIC_SPEC','Exact legacy native-scale fields required')
        q=self._project();e=q.element(page_id,element_id);n=inspect4.numeric(q,e);require(n is not None,'NUMERIC_FAMILY','Numeric source family required')
        dots=spec['decimals'];require(type(dots) is int and 0<=dots<=6,'NUMERIC_DIGITS','Bounded decimals required')
        from decimal import Decimal
        factor=Decimal(1) if n['iec_type']=='REAL' else Decimal(10)**dots
        display=dict(gain=str(inspect4.dec(spec['gain'])/factor),offset=str(inspect4.dec(spec['offset'])/factor),integer_digits=spec['integer_digits'],decimals=dots)
        specification=dict(version=1,operations=[dict(op='numeric_display',page_id=page_id,element_id=element_id,expected_element_sha256=expected_element_sha256,display=display)])
        return self.plan_native_update(candidate_sha256,specification,sha(canonical(specification)))
    def plan_register_import(self,candidate_sha256,contract,contract_sha256,bindings):
        self.checked(candidate_sha256,inspected=True);require(isinstance(bindings,list) and 1<=len(bindings)<=999,'BINDINGS','Explicit bounded native widget bindings required')
        operations=[]
        for binding in bindings:
            require(isinstance(binding,dict) and set(binding)=={'page_id','element_id','expected_element_sha256','binding'},'BINDINGS','Exact selector and typed binding required');operations.append(dict(op='bind_element',**binding))
        specification=dict(version=1,operations=operations,contract=contract,contract_sha256=contract_sha256)
        return self.plan_native_update(candidate_sha256,specification,sha(canonical(specification)))
    def inspect_multilingual_text(self,candidate_sha256,page_id=None):
        data=self.inspect_native_catalog(candidate_sha256,page_id)
        return dict(candidate_sha256=candidate_sha256,items=[dict(page_id=r['page_id'],element_id=r['element_id'],element_sha256=r['element_sha256'],states=r['states'],text_semantics=r['text_semantics']) for r in data['items']],native_languages=[0,1,2])
    def inspect_navigation(self,candidate_sha256):self.checked(candidate_sha256);return inspect4.navigation(self._project())
    def inspect_endpoint(self,candidate_sha256,expected_endpoint=None):
        self.checked(candidate_sha256);result=inspect4.endpoint(self._project())
        if expected_endpoint is not None:require(result['ip'] is not None and isinstance(expected_endpoint,dict) and set(expected_endpoint)=={'ip','port'} and all(result[k]==v for k,v in expected_endpoint.items()),'ENDPOINT','Native endpoint differs')
        return {**result,'status':'PASS'}
    def inspect_parameters(self,revision=None):return dict(revision=reference.entry(revision)['revision'],matrix=reference.matrix(revision),scope='Frozen per-field native parameter matrix; not PLC runtime values')
    def get_reference_contract(self,revision=None):return reference.reference_contract(revision)
    def validate_bindings(self,candidate_sha256,contract,contract_sha256,require_all=False,lookup_expectations=None,lookup_expectations_sha256=None):
        self.checked(candidate_sha256);hash_value(contract_sha256);require(sha(canonical(contract))==contract_sha256,'CONTRACT_HASH','Exact typed contract digest required');q=self._project();markers=list(self.current_profile.get('state_lookups',[]))
        if lookup_expectations is None:
            require(lookup_expectations_sha256 is None,'LOOKUP_EXPECTATION_HASH','Expectation list and digest must be provided together')
        else:
            require(isinstance(lookup_expectations,list) and 1<=len(lookup_expectations)<=1000,'LOOKUP_EXPECTATION','Bounded nonempty source expectations required');hash_value(lookup_expectations_sha256)
            require(sha(canonical(lookup_expectations))==lookup_expectations_sha256,'LOOKUP_EXPECTATION_HASH','Exact source expectation digest required');tags=inspect4.contract_rows(contract);seen=set()
            from .state_lookup import source_expectation
            for item in lookup_expectations:
                require(isinstance(item,dict) and all(type(item.get(k))is int and 0<=item[k]<=65534 for k in ('page_id','element_id')),'LOOKUP_EXPECTATION','Bounded exact source selectors required')
                key=(item['page_id'],item['element_id']);require(key not in seen,'LOOKUP_EXPECTATION_DUPLICATE','One expectation per native owner');seen.add(key);e=q.element(*key)
                adr=inspect4.address(inspect4.field(q,e.section,'ReadVar'));require(adr and adr['address']in tags,'TAG_MISSING','Expectation must refer to an audited exact contract tag')
                marker=source_expectation(q,e,item,tags[adr['address']],self.current_profile);markers=[m for m in markers if(m.get('page_id'),m.get('element_id'))!=key];markers.append(marker)
        result=inspect4.audit_contract(q,contract,contract_sha256,require_all,lookup_markers=markers);result['source_expectations_sha256']=lookup_expectations_sha256;result['profile_mutated']=False;result['candidate_sha256']=candidate_sha256;return result
    def inspect_affine_scale(self,candidate_sha256,page_id,element_id,raw_value=None,display_value=None):
        self.checked(candidate_sha256);q=self._project();n=inspect4.numeric(q,q.element(page_id,element_id));require(n is not None,'NUMERIC_FAMILY','Numeric input/display required')
        gain=inspect4.dec(n['native_gain']);offset=inspect4.dec(n['native_offset']);factor=inspect4.dec(n['factor']);require(gain!=0,'NUMERIC_SCALE','Zero gain has no inverse')
        result={**n,'candidate_sha256':candidate_sha256,'page_id':page_id,'element_id':element_id,'scope':'OFFLINE_NATIVE_FIELDS_AND_AFFINE_MATH_NOT_PANEL_RUNTIME'}
        if raw_value is not None:result['display_value']=str((inspect4.dec(raw_value)*gain+offset)/factor)
        if display_value is not None:result['raw_value']=str((inspect4.dec(display_value)*factor-offset)/gain)
        return result
    def native_build(self,raw,profile,spec):
        if 'neutral_template_pins'in profile:template_catalog.require_pins(profile['neutral_template_pins'])
        require(isinstance(spec,dict) and isinstance(spec.get('operations'),list) and 1<=len(spec['operations'])<=1000,'SPEC','Bounded native specification required')
        if any(isinstance(op,dict) and op.get('op')=='state_lookup' for op in spec['operations']):
            from .state_lookup import withdrawn
            withdrawn()
        if any(isinstance(o,dict) and o.get('op')=='create_neutral_screen' for o in spec['operations']):
            return neutral_screens.build(raw,profile,spec)
        sources={};held=[]
        with ExitStack() as stack:
            for op in spec.get('operations',[]):
                if isinstance(op,dict) and op.get('op') in ('bar_real','word_lamp'):
                    prefix='BAR' if op['op']=='bar_real' else 'WORD_LAMP'
                    d=op.get('witness');require(isinstance(d,dict) and set(d)=={'path','source_sha256','page_id','element_id','element_sha256'},prefix+'_WITNESS','Exact native witness descriptor required')
                    name=d['path'];require(isinstance(name,str) and name and ':' not in name and '\\' not in name and not Path(name).is_absolute() and all(p not in ('','.','..')for p in name.split('/')),prefix+'_WITNESS_PATH','Normalized workspace-relative witness required')
                    hash_value(d['source_sha256']);hash_value(d['element_sha256']);require(all(type(d[k])is int and 0<=d[k]<=65534 for k in ('page_id','element_id')),prefix+'_WITNESS','Bounded exact witness selectors required')
                    data,unchanged=stack.enter_context(immutable_read(self._path(name)));require(sha(data)==d['source_sha256'],prefix+'_WITNESS_HASH','Immutable native witness changed');sources[d['source_sha256']]=source_intake.complete_prefix(Project(data));held.append(unchanged);continue
                if not isinstance(op,dict) or op.get('op')!='state_lookup':continue
                d=op.get('donor');require(isinstance(d,dict) and set(d)=={'path','source_sha256','page_id','element_id','element_sha256','template_state_value'},'LOOKUP_DONOR','Exact source donor descriptor required')
                name=d['path'];require(isinstance(name,str) and name and ':'not in name and '\\'not in name and not Path(name).is_absolute() and all(p not in ('','.','..')for p in name.split('/')),'LOOKUP_DONOR_PATH','Normalized workspace-relative donor path required')
                hash_value(d['source_sha256']);hash_value(d['element_sha256']);require(all(type(d[k])is int and 0<=d[k]<=65534 for k in ('page_id','element_id','template_state_value')),'LOOKUP_DONOR','Bounded exact donor selectors required')
                data,unchanged=stack.enter_context(immutable_read(self._path(name)));require(sha(data)==d['source_sha256'],'LOOKUP_DONOR_HASH','Immutable source donor changed');sources[d['source_sha256']]=source_intake.complete_prefix(Project(data));held.append(unchanged)
            result=transaction.build(raw,profile,spec,lookup_sources=sources)
            for unchanged in held:unchanged()
            return result
    def plan_native_update(self,candidate_sha256,specification,specification_sha256):
        ops=specification.get('operations') if isinstance(specification,dict) else None
        if isinstance(ops,list) and any(isinstance(op,dict) and (op.get('op') in ('bar_real','visibility_none','state_fill','word_lamp','bv_alarm_caption') or (op.get('op')=='edit_page' and 'png_base64' in op)) for op in ops):
            require(self.allow_write,'WRITE_DISABLED','--allow-write required for typed, alarm and background proposals')
        self.checked(candidate_sha256,inspected=True);self.write_scope();hash_value(specification_sha256)
        require(specification_sha256==sha(canonical(specification)),'SPEC_HASH','Exact immutable specification required')
        built=self.native_build(self.current,self.current_profile,specification)
        key=sha(canonical(dict(candidate_sha256=candidate_sha256,profile_sha256=self.current_profile_sha256)))
        with self.journal.connect() as db:
            old=db.execute('SELECT raw,profile FROM hmi4_bases WHERE id=?',(key,)).fetchone();values=(self.current,canonical(self.current_profile))
            require(old is None or (bytes(old[0]),bytes(old[1]))==values,'BASE_DRIFT','Native base collision')
            if old is None:db.execute('INSERT INTO hmi4_bases VALUES (?,?,?)',(key,*values))
        steps=[dict(operation_id='hmi4-native-update',input_payload_sha256=sha(Project(self.current).file.payload),output_payload_sha256=sha(Project(built['candidate']).file.payload),ledger=built['ledger'],reviewed_resources_after=built['profile']['reviewed_resources'])]
        record=dict(source_sha256=sha(self.source),base_sha256=candidate_sha256,base_profile_sha256=self.current_profile_sha256,profile_sha256=self.profile_sha256,candidate_sha256=sha(built['candidate']),candidate_profile_sha256=sha(canonical(built['profile'])),ledger_sha256=sha(canonical(steps)),operations=[dict(op='hmi4_native_update',specification=specification,specification_sha256=specification_sha256)],donors={key:sha(v.file.original) for key,v in sorted(self.donors.items())},hmi4_engine_sha256=identity(),hmi4_base_key=key)
        record['source_path']=self.source_identity()
        h=sha(canonical(record));plan=dict(record=record,candidate=built['candidate'],profile=built['profile'],steps=steps);self.journal.save_plan(h,plan,self.applied[-1] if self.applied else None);self.plans[h]=plan
        return dict(plan_sha256=h,approval_sha256_required=h,candidate_sha256=record['candidate_sha256'],candidate_profile_sha256=record['candidate_profile_sha256'],specification_sha256=specification_sha256,engine_sha256=identity(),proof=built['proof'],applied=False)
    def plan_changes(self,operations):
        if isinstance(operations,list) and self.current is not None:
            q=self._project()
            for op in operations:
                if not isinstance(op,dict):continue
                text_edit=op.get('op')=='set_text' or op.get('op')=='set_property' and str(op.get('field','')).startswith(('Font','wText'))
                if text_edit and type(op.get('page_id')) is int and type(op.get('element_id')) is int and inspect4.family(q,q.element(op['page_id'],op['element_id']))==(7,1):
                    from .state_lookup import withdrawn
                    withdrawn()
        return super().plan_changes(operations)
    def strict(self,p):
        r=p['record']
        if 'hmi4_engine_sha256' not in r:return
        require(r['hmi4_engine_sha256']==identity() and len(r['operations'])==1,'ENGINE_DRIFT','Exact native extension engine required');op=r['operations'][0]
        require(op['op']=='hmi4_native_update' and sha(canonical(op['specification']))==op['specification_sha256'],'PLAN_DRIFT','Native specification changed')
        with self.journal.connect() as db:row=db.execute('SELECT raw,profile FROM hmi4_bases WHERE id=?',(r['hmi4_base_key'],)).fetchone()
        require(row is not None,'BASE_UNKNOWN','Native plan base missing');raw=bytes(row[0]);profile=json.loads(row[1])
        require(sha(raw)==r['base_sha256'] and sha(canonical(profile))==r['base_profile_sha256'],'BASE_DRIFT','Native plan base changed')
        built=self.native_build(raw,profile,op['specification']);require(built['candidate']==p['candidate'] and canonical(built['profile'])==canonical(p['profile']) and canonical(built['ledger'])==canonical(p['steps'][0]['ledger']),'PLAN_DRIFT','Native plan reconstruction differs')
    def inspect_native_plan(self,plan_sha256):
        if template_lifecycle.exists(self,plan_sha256):return template_lifecycle.inspect_plan(self,plan_sha256)
        p,_=self.journal.load_plan(plan_sha256);self.strict(p);op=self.journal.find('apply:'+p['record']['source_sha256']+':'+plan_sha256)
        return dict(plan_sha256=plan_sha256,record=p['record'],profile=p['profile'],operation=op,native_qualified=False)
    def restore_plan(self,plan_sha256):
        self.write_scope();r=super().restore_plan(plan_sha256);self.strict(self.plans[plan_sha256]);return r
    def apply_plan(self,plan_sha256,approval_sha256):
        self.write_scope();require(self.allow_write,'WRITE_DISABLED','--allow-write required');require(plan_sha256==approval_sha256,'APPROVAL','Exact immutable plan approval required')
        p=self._checked_proposal(plan_sha256);self.strict(p)
        a=Project(self.current);b=Project(p['candidate'])
        require(a.file.payload[:a.pages[0].section.start]==b.file.payload[:b.pages[0].section.start],'APPLICATION_PRESERVE','Generic editing cannot alter Application/auth/global macros')
        return super().apply_plan(plan_sha256,approval_sha256)
    def restore_candidate(self,plan_sha256,approval_sha256):
        self.write_scope();seen=set();key=plan_sha256
        while key is not None:
            require(key not in seen and len(seen)<1000,'PLAN_CHAIN','Cyclic or oversized recovery chain');seen.add(key)
            plan,key=self.journal.load_plan(key);self.strict(plan)
            if 'neutral_template_pins'in plan['profile']:template_catalog.require_pins(plan['profile']['neutral_template_pins'])
        r=super().restore_candidate(plan_sha256,approval_sha256)
        for p in self.plans.values():self.strict(p)
        return r
    def save_as(self,path,candidate_sha256):
        self.write_scope();self.checked(candidate_sha256)
        if self.applied:self.strict(self.plans[self.applied[-1]])
        return super().save_as(path,candidate_sha256)
    def save_new(self,path,candidate_sha256):return self.save_as(path,candidate_sha256)
    def validate_native_candidate(self,candidate_sha256,include_font_fit=False):
        self.checked(candidate_sha256);q=self._project();profile_check(q,self.current_profile);validate_references(q)
        result=dict(status='NATIVE_STRUCTURAL_FILE_PASS',candidate_sha256=candidate_sha256,profile_sha256=self.current_profile_sha256,pages=len(q.pages),objects=sum(len(p.elements) for p in q.pages),endpoint=inspect4.endpoint(q),navigation=inspect4.navigation(q),native_qualified=False,vendor_compile='NOT_RUN')
        result['unqualified_state_graphic_text']=[dict(page_id=p.page_id,element_id=q.index.number(e.section,'nPartsID'),reason='TYPE7_STATE_GRAPHIC_IS_NOT_TEXT')for p in q.pages for e in p.elements if inspect4.family(q,e)==(7,1)]
        if include_font_fit:result['font_fit']=visual.fit(q)
        return result
    def check_text_fit(self,candidate_sha256,page_id=None):self.checked(candidate_sha256);return visual.fit(self._project(),page_id)
    def preview_native_page(self,candidate_sha256,page_id,language,values=None):self.checked(candidate_sha256);return visual.render(self._project(),self.current_profile,page_id,language,values)
    def plan_offline_package(self,candidate_sha256,output_path,dpa_name,expected_endpoint):return artifacts.plan_package(self,candidate_sha256,output_path,dpa_name,expected_endpoint)
    def apply_offline_package(self,plan_sha256,approval_sha256):return artifacts.apply(self,plan_sha256,approval_sha256)
    def inspect_artifact_plan(self,plan_sha256):
        kind,record,_=artifacts.load(self,plan_sha256);operation=self.journal.find('hmi4artifact:'+plan_sha256)
        return dict(kind=kind,plan_sha256=plan_sha256,record=record,operation=operation)
    def inspect_offline_package(self,path,artifact_sha256,candidate_sha256,expected_endpoint):
        hash_value(artifact_sha256);hash_value(candidate_sha256);p=self._path(path)
        with immutable_read(p) as (raw,unchanged):require(sha(raw)==artifact_sha256,'ARTIFACT_HASH','Offline package hash differs');result=artifacts.inspect_zip(raw,candidate_sha256,expected_endpoint);unchanged()
        return result
    def plan_contract_rebind(self,candidate_sha256,previous_contract,previous_sha256,contract,contract_sha256):return artifacts.plan_rebind(self,candidate_sha256,previous_contract,previous_sha256,contract,contract_sha256)
    def apply_contract_rebind(self,plan_sha256,approval_sha256):return artifacts.apply(self,plan_sha256,approval_sha256)
    def reconcile_operation(self,operation_id):
        self.write_scope()
        for key in self.applied:self.strict(self.plans[key])
        if self.journal.inspect(operation_id)['kind']=='qualified_template_copy':return template_lifecycle.reconcile(self,operation_id)
        operation=self.journal.inspect(operation_id)
        if operation['kind']=='save_as':
            plan,_=self.journal.load_plan(operation['intent']['plan_sha256']);self.strict(plan)
            if 'neutral_template_pins'in plan['profile']:template_catalog.require_pins(plan['profile']['neutral_template_pins'])
        if self.journal.inspect(operation_id)['kind'] in ('offline_project_package','contract_rebind'):return artifacts.reconcile(self,operation_id)
        return super().reconcile_operation(operation_id)
