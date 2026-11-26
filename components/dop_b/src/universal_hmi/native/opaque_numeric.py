"""Pinned UINT16/F0 display digits with byte-exact opaque-source retention.

This separate mode does not grant the closed-graph editor access to an opaque
project. Only the existing ordinary IntNum scalar may become 5. Numeric field
semantics use the independently registered existing integer-numeric authority.
"""
from copy import deepcopy
import re

from ..errors import HmiError
from ..model import canonical_hash
from . import NativeAdapter, _groups
from .existing_integer_numeric import ExistingIntegerNumeric
from .existing_program import _bounded

MODE = 'existing_numeric_display_digits'
SHA = re.compile(r'[0-9a-f]{64}')
MODELS = frozenset({2953863504, 3188744528})


def fail(message):
    raise HmiError('OPAQUE_NUMERIC_SCOPE', message)


def authority_facts(model_id=2953863504):
    from ..service import FileService
    if type(model_id) is not int or model_id not in MODELS:
        fail('No source-specific numeric scalar contract exists for this model')
    numeric = FileService._edit_book_facts('integer_numeric')
    return dict(schema_version=1,authority_kind='manufacturer_static_opaque_display_digits_contract',
        family='delta_dopsoft2',model_id=model_id,serialized_version='4.00.07.04',
        mode=MODE,source_policy='source_pinned_opaque_body_single_scalar_preservation',
        mutation_fields=['IntNum'],storage_policy='original_readonly_UINT16_F0_identity_immutable',
        target_integer_digits=5,preservation='entire_decoded_body_except_one_ordinary_IntNum_record',
        acceptance_scope='OFFLINE_STORED_DISPLAY_DIGITS_ONLY',vendor='NOT_RUN',native_pixels='NOT_RUN',
        numeric_semantic_evidence=numeric['evidence'])


def authority(service, session, descriptor):
    from ..service import _json_object, byte_hash
    profile = session['profile']
    keys={'qualified','contract_version','mode','source_sha256','family','model_id','editor_version','authority_sha256'}
    if (not isinstance(descriptor,dict) or set(descriptor)!=keys or descriptor.get('qualified') is not True
            or type(descriptor.get('contract_version')) is not int or descriptor['contract_version']!=1
            or descriptor.get('mode')!=MODE or descriptor.get('source_sha256')!=session['source_sha256']
            or descriptor.get('family')!='delta_dopsoft2' or profile['family']!='delta_dopsoft2'
            or type(descriptor.get('model_id')) is not int or descriptor['model_id'] not in MODELS
            or type(profile.get('model_id')) is not int or profile['model_id']!=descriptor['model_id']
            or descriptor.get('editor_version')!='4.00.07.04' or profile['editor_version']!='4.00.07.04'
            or not isinstance(descriptor.get('authority_sha256'),str) or not SHA.fullmatch(descriptor['authority_sha256'])):
        fail('This mode needs a separate source-bound opaque numeric authority descriptor')
    directory=service._existing_authority_dir()
    paths=sorted(directory.glob('*.json')) if directory.is_dir() else []
    if not 1<=len(paths)<=128: fail('A bounded registered opaque numeric authority is required')
    found=[]
    for path in paths:
        for current in (path,*path.parents):
            if current.is_symlink() or getattr(current,'is_junction',lambda:False)(): fail('Linked authority paths are forbidden')
        raw,book=_json_object(path,'OPAQUE_NUMERIC_AUTHORITY')
        if byte_hash(raw)==descriptor['authority_sha256']:
            if canonical_hash(book)!=canonical_hash(authority_facts(profile['model_id'])): fail('Registered opaque numeric facts differ from the reviewed contract')
            found.append((path,byte_hash(raw),len(raw)))
    if len(found)!=1: fail('Exactly one reviewed opaque numeric authority must match')
    return found[0]


def load(service, session, spec):
    from ..service import _json_object, byte_hash
    schema, profile = session['profile']['native_schema'], session['profile']
    if (set(schema) != {'qualified', 'opaque_numeric', 'native_candidate'}
            or schema.get('qualified') is not True
            or set(spec) != {'qualified', 'contract_version', 'mode', 'path', 'sha256'}
            or spec.get('qualified') is not True or type(spec.get('contract_version')) is not int
            or spec['contract_version'] != 1 or spec.get('mode') != MODE
            or not isinstance(spec.get('sha256'), str) or not SHA.fullmatch(spec['sha256'])
            or session['source_bytes'] is None):
        fail('An exact separate numeric-display calibration is required')
    registered = authority(service,session,schema['opaque_numeric'])
    raw, witness = _json_object(service._path(spec['path'], exists=True), 'NATIVE_CALIBRATION')
    keys = {'contract_version', 'mode', 'source_sha256', 'family', 'model_id',
            'serialized_version', 'resolution', 'schema_sha256', 'source_origin',
            'source_reference', 'review_reference', 'editable_owner'}
    if (set(witness) != keys or byte_hash(raw) != spec['sha256']
            or type(witness.get('contract_version')) is not int or witness['contract_version'] != 1
            or witness.get('mode') != MODE or witness.get('source_origin') != 'user_vendor_project'
            or profile.get('fixture_kind') == 'synthetic'
            or witness.get('source_sha256') != session['source_sha256']
            or witness.get('family') != profile['family']
            or type(witness.get('model_id')) is not int or witness['model_id'] != profile['model_id']
            or witness.get('serialized_version') != profile['editor_version']
            or witness.get('resolution') != profile['resolution']
            or witness.get('schema_sha256') != canonical_hash({k:v for k,v in schema.items() if k != 'native_candidate'})):
        fail('Witness source, target or schema differs from the pinned session')
    for field in ('source_reference', 'review_reference'):
        value = witness[field]
        if not isinstance(value, str) or not value.strip() or len(value) > 1000 or any(c in value for c in '\r\n\0'):
            fail('Explicit bounded source and review references are required')
    source = NativeAdapter(session['source_bytes'], profile['family'])
    source._schema(profile)
    if source.document.bytes() != source.envelope.body or source.envelope.declared_body_length() != len(source.envelope.body):
        fail('The entire source body and length declaration must round-trip exactly')
    if source.application.one('PanelSeries').value != b'DOP-B series':
        fail('An actual DOP-B source is required')
    owner = witness['editable_owner']
    if (not isinstance(owner, dict) or set(owner) != {'screen_id', 'element_id', 'owner_sha256', 'read_address'}
            or any(not isinstance(owner.get(k), str) or not re.fullmatch(r'[1-9][0-9]{0,9}', owner[k])
                   for k in ('screen_id', 'element_id'))
            or not isinstance(owner.get('owner_sha256'), str) or not SHA.fullmatch(owner['owner_sha256'])):
        fail('One exact numeric display owner is required')
    target(source, owner)
    for page in _groups(source.document):
        if any(int(page['section'].one(k).value) != v for k,v in zip(('PanelSizeX','PanelSizeY'), profile['resolution'])):
            fail('Source canvases must match the selected target')
    return dict(path=spec['path'], sha256=spec['sha256'], bytes=len(raw), witness=witness,
                mode=MODE, owners={}, registry_files=[registered])


def target(source, pin):
    found = [o for p in _groups(source.document) if p['id'] == pin['screen_id']
             for o in p['elements'] if o['id'] == pin['element_id']]
    if len(found) != 1 or source.owner_extent_sha256(pin['screen_id'],pin['element_id']) != pin['owner_sha256']:
        fail('Numeric owner is absent, ambiguous or has changed')
    owner = found[0]
    is_input, dtype = ExistingIntegerNumeric._target(owner)
    section = owner['section']
    if (is_input or dtype != 'UINT' or section.one('DotNum').value != b'0'
            or section.one('WriteVar').value != b'None'
            or not isinstance(pin['read_address'], str) or pin['read_address'] in ('', 'None')
            or section.one('ReadVar').value.decode('ascii', 'strict') != pin['read_address']):
        fail('Only an existing read-only UINT16/F0 display with its original binding is eligible')
    record = section.one('IntNum')
    if (record.kind is not None or record.blob is not None or record.value not in (b'1',b'2',b'3',b'4',b'5')
            or record.raw != b'IntNum=' + record.value + b'\r\n'):
        fail('The display digits must be one ordinary canonical scalar')
    return owner, record


def operations(session, design):
    from ..validation import validate_design
    _bounded(design)
    if validate_design(design, session['profile']):
        fail('A complete valid source-retention design is required')
    if any(design[k] for k in ('tags', 'alarms', 'macros')):
        fail('This digits-only mode cannot change tags, alarms or macros')
    source = NativeAdapter(session['source_bytes'], session['profile']['family'])
    pin = session['calibration']['witness']['editable_owner']
    target(source,pin)
    originals = session['inventory']['screens']
    if len(design['screens']) != len(originals):
        fail('Every original page must be retained in its original order')
    output = []
    for screen, original in zip(design['screens'], originals):
        if (set(screen) != {'id','native_id','name','width','height','elements'}
                or screen['native_id'] != original['id'] or screen['name'] != original['name']
                or [screen['width'],screen['height']] != session['profile']['resolution']
                or len(screen['elements']) != len(original['elements'])):
            fail('Page structure, identity, name and canvas cannot change')
        for element, native in zip(screen['elements'], original['elements']):
            selected = (screen['native_id'], element.get('native_id')) == (pin['screen_id'],pin['element_id'])
            keys = {'id','native_id','kind','x','y','width','height','text','source_owner_sha256'}
            if selected: keys |= {'presentation','integer_numeric'}
            if (set(element) != keys or element['native_id'] != native['id'] or element['text'] != ''
                    or element['source_owner_sha256'] != source.owner_extent_sha256(original['id'],native['id'])
                    or any(element[k] != native['geometry'][k] for k in ('x','y','width','height'))
                    or element['kind'] != ('native_integer_numeric' if selected else 'native_preserved')):
                fail('All source owners, geometry and bytes must be explicitly retained')
            if selected:
                intent = dict(data_type='UINT',value_model='integer_fixed_decimal',integer_digits=5,fractional_digits=0)
                if element['presentation'] != {} or element['integer_numeric'] != intent:
                    fail('Only UINT16/F0 five-digit presentation is supported')
                output.append(dict(op='configure_existing_integer_numeric',screen_id=pin['screen_id'],
                    element_id=pin['element_id'],owner_sha256=pin['owner_sha256'],**intent))
    if len(output) != 1:
        fail('Exactly the calibrated display must be declared')
    return output


def expected_body(session, ops):
    source = NativeAdapter(session['source_bytes'],session['profile']['family'])
    pin = session['calibration']['witness']['editable_owner']
    _, record = target(source,pin)
    expected = dict(op='configure_existing_integer_numeric',screen_id=pin['screen_id'],element_id=pin['element_id'],
        owner_sha256=pin['owner_sha256'],data_type='UINT',value_model='integer_fixed_decimal',integer_digits=5,fractional_digits=0)
    if ops != [expected]:
        fail('Operations differ from the single pinned numeric intent')
    offset = 0
    for section in source.document.sections:
        offset += len(section.header)
        for current in section.records:
            if current is record:
                return source, source.envelope.body[:offset] + b'IntNum=5\r\n' + source.envelope.body[offset+len(record.raw):]
            offset += len(current.raw)
    fail('The ordinary source record has no unique body position')


def emit(session, ops):
    source, expected = expected_body(session,ops)
    document = deepcopy(source.document)
    pin = session['calibration']['witness']['editable_owner']
    owner = next(o for p in _groups(document) if p['id'] == pin['screen_id'] for o in p['elements'] if o['id'] == pin['element_id'])
    owner['section'].one('IntNum').set_value(b'5')
    if document.bytes() != expected:
        fail('Numeric serialization differs from independent original record spans')
    return source.original if expected == source.envelope.body else source.envelope.encode(document.bytes())


def verify(session, design, candidate):
    ops = operations(session,design)
    source, body = expected_body(session,ops)
    if (candidate.family != source.family or candidate.envelope.body != body
            or candidate.document.bytes() != body or candidate.envelope.prefix != source.envelope.prefix
            or candidate.envelope.thumbnail != source.envelope.thumbnail or candidate.document.tail != source.document.tail
            or len(body) != len(source.envelope.body)
            or candidate.original != (source.original if body == source.envelope.body else source.envelope.encode(body))):
        fail('Candidate changed bytes outside the pinned IntNum record or native envelope')
    return True
