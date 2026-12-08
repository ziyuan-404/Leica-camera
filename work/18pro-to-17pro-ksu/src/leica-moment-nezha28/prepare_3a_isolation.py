"""Preserve OEM 3A lifecycle; admit AEC Process only for verified Legend mode."""
import hashlib
import json
import re


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('3A isolation input contract changed: ' + old[:90])
    return text.replace(old, new, 1)


def embedded(text, name):
    matches = list(re.finditer(r'^const ' + name + r'=(".*");$', text, re.M))
    if len(matches) != 1:
        raise ValueError('Expected one embedded ' + name)
    match = matches[0]
    return match, json.loads(match[1])


def finish(text, name, match, before, after):
    # Keep provenance for sensor-specific embedded inputs; never substitute a
    # generic sensor table or change source scene/tuning values.
    declaration = 'const ' + name + 'IsolationInputSHA256=' + json.dumps(hashlib.sha256(before.encode()).hexdigest()) + ';\n'
    if name + 'IsolationInputSHA256' in text:
        raise ValueError('3A isolation already applied')
    return text[:match.start()] + declaration + 'const ' + name + '=' + json.dumps(after) + ';' + text[match.end():]


def transform_awb(text):
    match, code = embedded(text, 'liveCode')
    before = code
    marker = ' use=list;r=list->rows;'
    lookup = 'known=m.valid&&m.request==request;module=m.module;}'
    if code.count(lookup) != 1 or code.index(lookup) > code.index(marker):
        raise ValueError('AWB request identity lookup changed')
    # Preserve the tested OEM Set/Get ordering. AWB already gates output
    # routing and Process on the exact Legend module/request in its input.
    code = replace_once(code, marker, marker)
    return finish(text, 'liveCode', match, before, code)


def transform_field(text):
    match, code = embedded(text, 'aecShadowCode')
    before = code
    # Set/Get may initialize shared OEM state before request mode is known.
    # Keep their original execution; clear only stale routing identity on Set.
    code = replace_once(code, ' list=q->a1;if(!copy_set(list,c->rows,c->oem,&c->copied))',
        ' list=q->a1;c->mode_ready=0;c->module=0;c->paired=0;if(!copy_set(list,c->rows,c->oem,&c->copied))')
    code = replace_once(code, 'if(!c->source||c->failed||c->sets<2||!c->initialized',
        'if(!c->source||c->failed||!c->mode_ready||c->module!=256||c->sets<2||!c->initialized')
    code = replace_once(code, ' c->paired=0;c->pre_valid=0;c->target=',
        ' c->mode_ready=0;c->module=0;c->paired=0;c->pre_valid=0;c->target=')
    text = finish(text, 'aecShadowCode', match, before, code)
    return replace_once(text, "Interceptor.flush();timer=null;send({event:'aec-shadow-ready'",
        "Interceptor.flush();timer=setInterval(()=>send({event:'aec-shadow-stats',stats:stats()}),10000);send({event:'aec-shadow-ready'")
