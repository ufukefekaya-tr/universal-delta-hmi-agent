# SPDX-License-Identifier: Apache-2.0
"""DOP-107BV file framing. Slot numbers and native link IDs use different bases."""
import re
import struct

from .common import require, sha

MODEL = '268502787'


def is_bv(q):
    return q.index.scalar(q.app, 'ModelName', '') == MODEL


def endpoint(q):
    ix, app = q.index, q.app
    require(is_bv(q) and ix.scalar(app, 'PanelName', '') == 'DOP-107BV 65536 Colors'
            and ix.number(app, 'PanelResWidth') == 800 and ix.number(app, 'PanelResHeight') == 480
            and all(ix.scalar(app, k, '') == '6.6.2.48' for k in ('Version', 'NewVersion'))
            and ix.scalar(app, 'ApplicationVersion', '6.6.2.48') == '6.6.2.48',
            'BV_TARGET', 'DOP-107BV 800x480 native 6.6.2.48 required')
    thumb = q.file.thumbnail
    require(len(thumb) == 48298 and struct.unpack_from('<iiHH', thumb, 18) == (163, 98, 1, 24)
            and q.file.declared_length == len(q.file.payload),
            'BV_FRAME', 'Thumbnail geometry or payload length differs')
    for t in app.tokens:
        m = re.fullmatch(r'(?:CommName|ControllerName|DefPLCStationNr)([0-9]+)', t.key or '')
        if m and m[1] != '0':
            require(not t.value, 'BV_SLOT', 'Ambiguous extra endpoint')
    link = ix.scalar(app, 'CommName0', '')
    station = ix.number(app, 'DefPLCStationNr0', -1)
    driver = ix.scalar(app, 'ControllerName0', '')
    require(driver == 'Delta DVP PLC' and ix.number(app, 'Interface0', -1) == 0
            and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,30}', link) and 0 <= station <= 255,
            'BV_SLOT', 'Single direct DVP station in slot zero required')
    return dict(slot=0, link=link, station=station, driver=driver, interface=0,
                ip=None, port=None, native_version='6.6.2.48', runtime_test='NOT_RUN')


def check_profile(q, profile):
    ep = endpoint(q)
    require(profile.get('model_name') == MODEL and profile.get('link') == ep['link']
            and type(profile.get('station')) is int and profile['station'] == ep['station'],
            'BV_PROFILE', 'Profile differs from the native slot-zero endpoint')
    return ep


def alarm_table(q, walk):
    """Return bounded existing records only, never infer placeholder messages."""
    ep = endpoint(q)
    base = walk.alarm.get('ReadAlarmVar', b'').decode('latin1')
    expected = '{' + ep['link'] + '}' + str(ep['station']) + '@'
    if (not base.startswith(expected) or not re.fullmatch('M[0-9]{1,6}', base[len(expected):])
            or walk.alarm.get('ReadAlarmLink') != b'1' or walk.alarm.get('ContinueAddr') != b'1'):
        return dict(status='PRESERVED_ONLY', rows=[])
    count = walk.alarm.get('AlarmCount', b'')
    require(re.fullmatch(rb'[0-9]{1,6}', count), 'BV_ALARM_COUNT', 'Bounded row count required')
    rows = {}
    for key, value in walk.alarm.items():
        match = re.fullmatch('AlarmEnable([0-9]{3,6})', key)
        if not match:
            continue
        n = int(match[1])
        require(1 <= n <= int(count) and match[1] == f'{n:03d}' and value in (b'0', b'1'),
                'BV_ALARM_ROW', 'Unexpected row identity or enable flag')
        require(len(rows) < 2048, 'BV_ALARM_LIMIT', 'Too many alarm records')
        rows[n] = dict(row=n, enabled=value == b'1',
                       address='M' + str(int(base[len(expected)+1:]) + n - 1), messages=[])
    total = 0
    for key, (start, end, text) in walk.captions.items():
        _, number, lang = re.fullmatch(r'(wMessageLen)([0-9]{3,6})-([0-9]{3})', key).groups()
        n = int(number)
        total += end - start
        require(total <= 524288 and number == f'{n:03d}',
                'BV_ALARM_LIMIT', 'Bounded canonical alarm table required')
        if n in rows:
            rows[n]['messages'].append(dict(language=int(lang), text=text,
                                           frame_sha256=sha(walk.body[start:end])))
    return dict(status='FILE_READBACK', base=base, rows=list(rows.values()),
                contiguous=True, runtime_qualified=False)


def caption_patch(q, walk, op):
    """Change one explicitly selected counted caption without altering row behavior."""
    from universal_diascreen_hmi.native import Patch
    require(set(op) == {'op', 'row', 'language', 'expected_frame_sha256', 'text'}
            and type(op['row']) is int and type(op['language']) is int
            and 1 <= op['row'] <= 999999 and 0 <= op['language'] <= 999,
            'BV_CAPTION', 'Exact alarm row, language, text and frame hash required')
    key = f"wMessageLen{op['row']:03d}-{op['language']:03d}"
    require(key in walk.captions and any(r['row'] == op['row'] and r['enabled']
            for r in alarm_table(q, walk)['rows']), 'BV_CAPTION', 'Enabled existing alarm caption required')
    start, end, previous = walk.captions[key]
    original = walk.body[start:end]
    require(sha(original) == op['expected_frame_sha256'], 'BV_CAPTION_HASH', 'Stale alarm text')
    text = op['text']
    require(isinstance(text, str) and 0 < len(text) <= 255 and text.strip() and text != previous
            and all(c.isprintable() for c in text), 'BV_CAPTION', 'Bounded visible replacement required')
    data = (text + '\0').encode('utf-16-le')
    require(len(data) <= 512, 'BV_CAPTION', 'Caption too long')
    frame = key.encode() + b'=' + str(len(data)).encode() + b'\r\n' + data + b'\r\n'
    return Patch(start, end, original, frame, 'BV alarm caption'), key
