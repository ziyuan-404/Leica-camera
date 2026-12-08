#!/usr/bin/env python3
"""Patch only the AWB native payload in an existing Leica runtime script."""
from argparse import ArgumentParser
from pathlib import Path
import hashlib
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / 'work/os4040-20261017'
SOURCE = HERE / 'original_awb_live.c'
DEFAULT_INPUT = WORK / 'phone225-awb-live.js'
DEFAULT_OUTPUT = WORK / 'awb-session-overlays/phone225-awb-live.js'
MARKER = '/* AWB_MODE_SESSION_SCOPE_V1 */'
INCLUDES = '#include <stdint.h>\n#include <string.h>\n#include <stddef.h>\n'
OLD_MODE_TYPE = 'typedef struct { uint64_t request; unsigned module,valid; } Mode;\n'
OLD_MODE_TYPE_REGION = (
    '#include <glib.h>\n' + OLD_MODE_TYPE
    + 'typedef struct {\n GMutex mutex;void *target,*source;uint32_t info[4];'
)
NEW_MODE_TYPE_REGION = (
    '#include <glib.h>\n'
    + 'typedef struct {\n GMutex mutex;void *target,*source;uint32_t info[4];'
)
NEW_OEM_DECL = ' Invocation *q=inv(ic);unsigned camera,*module;uint64_t request;void *info;'
OLD_OEM_DECL = NEW_OEM_DECL + 'Mode *m;'
OLD_SET_DECL = ' Invocation *q=inv(ic);Camera *c;List *list,*use;Input *r;unsigned camera,i,known=0,module=0;uint64_t request;Mode m;'
NEW_SET_DECL = OLD_SET_DECL.removesuffix('Mode m;')


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def helper_block() -> str:
    """Return the exact Mode helper implementation used by the native source."""
    source = SOURCE.read_text()
    start = source.index(INCLUDES) + len(INCLUDES)
    end = source.index('typedef struct { void *data; uint32_t size,type; } Input;', start)
    block = source[start:end]
    if 'typedef struct { uint64_t request; unsigned module,valid; } Mode;' not in block:
        raise ValueError('canonical source has no expected Mode helper block')
    return '\n' + MARKER + '\n' + block.lstrip('\n')


def patch_steps() -> list[tuple[str, str, str]]:
    helpers = helper_block()
    return [
        ('move Mode typedef out of runtime-only block', OLD_MODE_TYPE_REGION, NEW_MODE_TYPE_REGION),
        ('Mode helpers', INCLUDES, INCLUDES + helpers),
        (
            'OEM mode publisher',
            OLD_OEM_DECL,
            NEW_OEM_DECL,
        ),
        (
            'OEM mode ring write',
            'g_mutex_lock(&state.mutex);m=&state.modes[camera][request%128];m->request=request;m->module=*module;m->valid=1;g_mutex_unlock(&state.mutex);',
            'g_mutex_lock(&state.mutex);mode_ring_publish(state.modes,camera,request,*module);g_mutex_unlock(&state.mutex);',
        ),
        ('set callback Mode local', OLD_SET_DECL, NEW_SET_DECL),
        (
            'mode ring lookup',
            'if(request){g_mutex_lock(&state.mutex);m=state.modes[camera][request%128];g_mutex_unlock(&state.mutex);known=m.valid&&m.request==request;module=m.module;}',
            'if(request){g_mutex_lock(&state.mutex);known=mode_ring_lookup(state.modes,camera,request,&module);g_mutex_unlock(&state.mutex);}',
        ),
        (
            'new camera session clear',
            'if(c->source){c->errors++;g_mutex_unlock(&c->mutex);goto done;}\n c->target=*(void**)q->a1;',
            'if(c->source){c->errors++;g_mutex_unlock(&c->mutex);goto done;}\n g_mutex_lock(&state.mutex);mode_ring_clear(state.modes,camera);g_mutex_unlock(&state.mutex);\n c->target=*(void**)q->a1;',
        ),
        (
            'destroy function camera argument',
            'static void destroy(Camera *c){',
            'static void destroy(unsigned camera,Camera *c){',
        ),
        (
            'destroy session clear',
            'c->source=c->target=0;c->ready=0;\n}',
            'c->source=c->target=0;c->ready=0;\n g_mutex_lock(&state.mutex);mode_ring_clear(state.modes,camera);g_mutex_unlock(&state.mutex);\n}',
        ),
        (
            'destroy callback camera argument',
            'c=find(q->a0);if(c){g_mutex_lock(&c->mutex);destroy(c);g_mutex_unlock(&c->mutex);}finish(q);',
            'c=find(q->a0);if(c){unsigned camera=(unsigned)(c-state.cameras);g_mutex_lock(&c->mutex);destroy(camera,c);g_mutex_unlock(&c->mutex);}finish(q);',
        ),
        (
            'stop loop camera argument',
            'destroy(&state.cameras[i]);',
            'destroy(i,&state.cameras[i]);',
        ),
    ]


def _replace_exact(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f'{label}: expected one exact match, found {count}')
    return text.replace(old, new, 1)


def _validate_patched_code(code: str) -> None:
    helpers = helper_block()
    required = {
        MARKER: 1,
        helpers: 1,
        OLD_MODE_TYPE: 1,
        'mode_ring_publish(state.modes,camera,request,*module)': 1,
        'known=mode_ring_lookup(state.modes,camera,request,&module)': 1,
        'mode_ring_clear(state.modes,camera)': 2,
        'destroy(camera,c)': 1,
        'destroy(i,&state.cameras[i])': 1,
    }
    for token, expected in required.items():
        actual = code.count(token)
        if actual != expected:
            raise ValueError(f'patched C marker {token[:70]!r}: expected {expected}, found {actual}')
    for obsolete in (
        OLD_OEM_DECL,
        OLD_SET_DECL,
        'Mode *m;',
        'm=&state.modes[camera][request%128]',
        'm=state.modes[camera][request%128]',
        'static void destroy(Camera *c){',
        'destroy(c);g_mutex_unlock(&c->mutex);',
        'destroy(&state.cameras[i]);',
    ):
        if obsolete in code:
            raise ValueError(f'patched C still contains obsolete cache code: {obsolete!r}')


def patch_live_code(code: str) -> str:
    """Apply only the reviewed lifecycle substitutions to embedded C source."""
    if MARKER in code:
        _validate_patched_code(code)
        return code
    patched = code
    for label, old, new in patch_steps():
        patched = _replace_exact(patched, old, new, label)
    _validate_patched_code(patched)
    return patched


def unpatch_live_code(code: str) -> str:
    """Reverse a valid patch exactly, for audit and round-trip tests."""
    _validate_patched_code(code)
    restored = code
    for label, old, new in reversed(patch_steps()):
        restored = _replace_exact(restored, new, old, f'reverse {label}')
    if MARKER in restored:
        raise ValueError('reverse patch left the session-scope marker behind')
    return restored


def _live_code_literal(text: str) -> tuple[int, int, str]:
    marker = 'const liveCode='
    if text.count(marker) != 1:
        raise ValueError(f'expected one {marker!r} declaration, found {text.count(marker)}')
    start = text.index(marker) + len(marker)
    try:
        value, relative_end = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError as error:
        raise ValueError(f'liveCode is not a JSON string literal: {error}') from error
    end = start + relative_end
    if not isinstance(value, str) or not text[start:end].startswith('"'):
        raise ValueError('liveCode must be a quoted JSON string')
    return start, end, value


def patch_script(text: str) -> str:
    """Patch liveCode while preserving every byte outside its JSON literal."""
    start, end, code = _live_code_literal(text)
    patched_code = patch_live_code(code)
    if patched_code == code:
        return text
    return text[:start] + json.dumps(patched_code) + text[end:]


def unpatch_script(text: str) -> str:
    start, end, code = _live_code_literal(text)
    restored_code = unpatch_live_code(code)
    return text[:start] + json.dumps(restored_code) + text[end:]


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='existing awb-live.js to patch')
    parser.add_argument('--output', type=Path, help='candidate output path')
    args = parser.parse_args()
    if bool(args.input) != bool(args.output):
        parser.error('--input and --output must be supplied together')

    source_path = args.input or DEFAULT_INPUT
    candidate_path = args.output or DEFAULT_OUTPUT
    subprocess.run([sys.executable, str(WORK / 'check_awb_session_scope.py')], check=True)
    original = source_path.read_text()
    candidate_text = patch_script(original)
    if unpatch_script(candidate_text) != original:
        raise AssertionError('reverse patch does not exactly recover input script')
    candidate_path.parent.mkdir(parents=True, exist_ok=True)
    candidate_path.write_text(candidate_text)
    subprocess.run(['node', '--check', str(candidate_path)], check=True)

    receipt = {
        'candidateOnly': True,
        'deviceAccess': False,
        'profileOverlayWritten': False,
        'input': str(source_path.relative_to(ROOT) if source_path.is_relative_to(ROOT) else source_path),
        'inputSha256': sha256(original.encode()),
        'candidate': str(candidate_path.relative_to(ROOT) if candidate_path.is_relative_to(ROOT) else candidate_path),
        'candidateSha256': sha256(candidate_text.encode()),
        'liveCodeOnly': True,
        'reverseTransformExact': True,
        'validation': [
            'check_awb_session_scope.py: ASan/UBSan native regression and lock-order checks',
            'node --check: candidate JavaScript syntax',
        ],
    }
    receipt_path = candidate_path.with_name(candidate_path.stem + '.receipt.json')
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
