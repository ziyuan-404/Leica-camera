#!/usr/bin/env python3
"""Offline full-function evidence for frozen Myron core call sites."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import lzma
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path('/Volumes/d/18pm_camera')
TASK = ROOT / 'work/myron4050-20261026'
OLD = ROOT / 'work/release231-20261018/myron/odm/lib64/hw/camera.qcom.core.so'
NEW = TASK / 'stock/odm/lib64/hw/camera.qcom.core.so'
OLD_SHA = '85ffbc63c91b33121818f4fa9295ec02d503242f3608808248700257efd8398d'
NEW_SHA = '036b42b5a9155fed51f841f9ce8c3e291063d3ca39081f7419786ee00ff81cec'
SCRIPT_DIR = ROOT / 'work/history306-20261025/candidate307/module/profiles/myron-os4040/scripts'
GUARD_JSON = TASK / 'core-guard-comparison.json'
MAPPING_PATH = ROOT / 'work/18pro-to-17pro-ksu/src/leica-moment-nezha28/myron_core_mapping.py'
HELPER_PATH = ROOT / 'work/nezha4050-port-20261023/check_core_direct_hook_bodies.py'
SITE_PACKAGES = ROOT / 'work/18pro-to-17pro-ksu/runtime/graph-extract-venv/lib/python3.9/site-packages'
sys.path.insert(0, str(SITE_PACKAGES))

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM  # noqa: E402
from capstone.arm64_const import ARM64_OP_IMM  # noqa: E402
from elftools.dwarf.callframe import FDE  # noqa: E402
from elftools.elf.elffile import ELFFile  # noqa: E402
from elftools.elf.relocation import RelocationSection  # noqa: E402


# Reuse the project helper's independently bound ELF/PT_LOAD/mini-debug reader.
_helper_spec = importlib.util.spec_from_file_location('core_direct_hook_helper', HELPER_PATH)
_helper = importlib.util.module_from_spec(_helper_spec)
_helper_spec.loader.exec_module(_helper)


def load_mapping():
    spec = importlib.util.spec_from_file_location('myron_core_mapping', MAPPING_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_mini_symbols(blob):
    elf = ELFFile(io.BytesIO(blob))
    debug = elf.get_section_by_name('.gnu_debugdata')
    if debug is None:
        raise ValueError('ELF lacks .gnu_debugdata')
    mini_blob = lzma.decompress(debug.data())
    mini = ELFFile(io.BytesIO(mini_blob))
    table = mini.get_section_by_name('.symtab')
    if table is None:
        raise ValueError('mini-debugdata lacks .symtab')
    rows = []
    for symbol in table.iter_symbols():
        info = symbol['st_info']
        rows.append({
            'name': symbol.name,
            'value': int(symbol['st_value']),
            'size': int(symbol['st_size']),
            'type': str(info['type']),
            'bind': str(info['bind']),
            'section_index': str(symbol['st_shndx']),
        })
    return rows


def load_image(path):
    blob = path.read_bytes()
    read_va, _read_c_string, build_id, _function_symbols = _helper.elf_parts(blob)
    fdes = []
    sections = []
    segments = []
    relocations = []
    elf = ELFFile(io.BytesIO(blob))
    for section in elf.iter_sections():
            entry = section.header
            row = {
                'name': section.name,
                'address': int(entry['sh_addr']),
                'size': int(entry['sh_size']),
                'type': str(entry['sh_type']),
                'flags': int(entry['sh_flags']),
                'offset': int(entry['sh_offset']),
            }
            if row['type'] != 'SHT_NOBITS':
                row['data'] = section.data()
            sections.append(row)
            if isinstance(section, RelocationSection):
                symbols = elf.get_section(section['sh_link'])
                for rel in section.iter_relocations():
                    sym_index = int(rel['r_info_sym'])
                    sym = symbols.get_symbol(sym_index) if sym_index else None
                    addend = int(rel['r_addend']) if rel.is_RELA() else None
                    rel_type = int(rel['r_info_type'])
                    sym_value = int(sym['st_value']) if sym is not None else 0
                    resolved = None
                    if addend is not None:
                        if rel_type == 1027:  # R_AARCH64_RELATIVE
                            resolved = addend & 0xffffffffffffffff
                        elif sym_index:
                            resolved = (sym_value + addend) & 0xffffffffffffffff
                    relocations.append({
                        'section': section.name,
                        'offset': int(rel['r_offset']),
                        'type': rel_type,
                        'symbol': sym.name if sym is not None else '',
                        'symbol_value': sym_value,
                        'addend': addend,
                        'resolved_target': resolved,
                    })
    for ph in elf.iter_segments():
        if ph['p_type'] == 'PT_LOAD':
            segments.append({
                'address': int(ph['p_vaddr']),
                'file_size': int(ph['p_filesz']),
                'memory_size': int(ph['p_memsz']),
                'flags': int(ph['p_flags']),
            })
    try:
        fdes = [
            {'start': int(item['initial_location']), 'size': int(item['address_range'])}
            for item in elf.get_dwarf_info().EH_CFI_entries()
            if isinstance(item, FDE) and int(item['address_range']) > 0
        ]
    except Exception as exc:
        raise ValueError(f'Unable to parse .eh_frame FDEs from {path}: {exc}')
    mini_symbols = read_mini_symbols(blob)
    relr_section = next((row for row in sections if row['name'] == '.relr.dyn'), None)
    relr_offsets = decode_relr(relr_section['data']) if relr_section and relr_section.get('data') is not None else []
    return {
        'path': path,
        'blob': blob,
        'sha256': hashlib.sha256(blob).hexdigest(),
        'build_id': build_id,
        'read_va': read_va,
        'sections': sections,
        'segments': segments,
        'relocations': relocations,
        'relr_offsets': relr_offsets,
        'fdes': fdes,
        'mini_symbols': mini_symbols,
    }


def section_by_name(image, name):
    matches = [row for row in image['sections'] if row['name'] == name]
    if len(matches) != 1:
        return None
    return matches[0]


def decode_relr(blob):
    if len(blob) % 8:
        raise ValueError('.relr.dyn byte length is not a multiple of 8')
    offsets = []
    cursor = None
    for (word,) in struct.iter_unpack('<Q', blob):
        if word & 1 == 0:
            if word % 8:
                raise ValueError(f'Unaligned direct RELR offset {word:#x}')
            offsets.append(word)
            cursor = word + 8
            continue
        if cursor is None:
            raise ValueError('RELR bitmap appears before a direct offset')
        bitmap = word >> 1
        for bit in range(63):
            if bitmap & (1 << bit):
                offsets.append(cursor + bit * 8)
        cursor += 63 * 8
    return offsets


def read_only_snapshot(image, address):
    candidates = [
        row for row in image['sections']
        if row.get('data') is not None and row['flags'] & 2
        and not row['flags'] & 1 and row['address'] <= address < row['address'] + row['size']
    ]
    if len(candidates) != 1:
        return {'status': 'unknown', 'reason': 'address is outside a unique allocated read-only file-backed section',
                'address': hex(address), 'candidate_sections': [r['name'] for r in candidates]}
    section = candidates[0]
    available = min(4096, section['address'] + section['size'] - address)
    try:
        raw = image['read_va'](address, available)
    except Exception as exc:
        return {'status': 'unknown', 'reason': f'bounded read failed: {exc}', 'address': hex(address),
                'section': section['name']}
    nul = raw.find(b'\0')
    if nul >= 0:
        payload, kind = raw[:nul + 1], 'bounded_nul_terminated_string'
    else:
        sample = raw[:min(32, len(raw))]
        text = sample.decode('utf-8', errors='replace') if sample and all(b in (9, 10, 13) or 32 <= b < 127 for b in sample) else None
        return {
            'status': 'partial_unproven', 'reason': 'no NUL terminator or object bound within 4096-byte scan',
            'address': hex(address), 'section': section['name'], 'kind': 'bounded_read_only_prefix',
            'bytes_examined': len(raw), 'prefix_hex': sample.hex(),
            'scan_sha256': hashlib.sha256(raw).hexdigest(), 'ascii_prefix': text,
        }
    printable = payload[:-1]
    text = printable.decode('utf-8', errors='replace') if printable and all(b in (9, 10, 13) or 32 <= b < 127 for b in printable) else None
    return {
        'status': 'read', 'address': hex(address), 'section': section['name'], 'kind': kind,
        'bytes_read': len(payload), 'hex': payload.hex(), 'sha256': hashlib.sha256(payload).hexdigest(),
        'ascii': text,
    }


def containing_fde(image, address):
    hits = [row for row in image['fdes'] if row['start'] <= address < row['start'] + row['size']]
    return sorted(hits, key=lambda r: (r['size'], r['start']))


def containing_symbols(image, address, function_only=True):
    hits = [row for row in image['mini_symbols']
            if row['size'] > 0 and row['value'] <= address < row['value'] + row['size']
            and (not function_only or row['type'] == 'STT_FUNC')]
    return sorted(hits, key=lambda r: (r['value'] != address, r['size'], r['name']))


def best_name_matches(image, start):
    hits = [row for row in image['mini_symbols'] if row['type'] == 'STT_FUNC' and row['size'] > 0
            and row['value'] == start]
    return sorted(set(row['name'] for row in hits))


def disassemble(code, address):
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    decoder.detail = True
    rows = list(decoder.disasm(code, address))
    covered = sum(row.size for row in rows)
    return rows, covered


_ADD_IMM = re.compile(r'^add\s+(x\d+|w\d+),\s*(x\d+|w\d+),\s*#(-?(?:0x[0-9a-f]+|\d+))(?:,\s*lsl\s+#(\d+))?$', re.I)
_MEM_BASE = re.compile(r'\[(x\d+|sp)(?:,\s*#(-?(?:0x[0-9a-f]+|\d+)))?(?:,\s*([^\]]+))?\]', re.I)


def canonical_register(name):
    if re.fullmatch(r'[xw](\d+)', name):
        return 'r' + re.fullmatch(r'[xw](\d+)', name).group(1)
    return name


def reg_was_written(insn, wanted):
    try:
        _reads, writes = insn.regs_access()
    except Exception:
        writes = insn.regs_write
    return any(canonical_register(insn.reg_name(reg)) == canonical_register(wanted) for reg in writes)


def reg_was_read(insn, wanted):
    try:
        reads, _writes = insn.regs_access()
    except Exception:
        reads = insn.regs_read
    return any(canonical_register(insn.reg_name(reg)) == canonical_register(wanted) for reg in reads)


def resolve_address_register(instructions, before, register):
    for index in range(before - 1, -1, -1):
        insn = instructions[index]
        if not reg_was_written(insn, register):
            continue
        ops = insn.operands
        if insn.mnemonic == 'adrp' and len(ops) >= 2 and ops[0].type != ARM64_OP_IMM:
            if canonical_register(insn.reg_name(ops[0].reg)) == canonical_register(register):
                return {'status': 'resolved', 'address': int(ops[1].imm), 'via': 'adrp'}
        if insn.mnemonic == 'adr' and len(ops) >= 2:
            if canonical_register(insn.reg_name(ops[0].reg)) == canonical_register(register):
                return {'status': 'resolved', 'address': int(ops[1].imm), 'via': 'adr'}
        parsed = _ADD_IMM.match(insn.mnemonic + ' ' + insn.op_str)
        if parsed and canonical_register(parsed.group(1)) == canonical_register(register):
            source = parsed.group(2)
            base = resolve_address_register(instructions, index, source)
            if base['status'] == 'resolved':
                amount = int(parsed.group(3), 0) << int(parsed.group(4) or '0')
                return {'status': 'resolved', 'address': base['address'] + amount, 'via': 'adrp_add',
                        'base_address': base['address']}
        return {'status': 'unknown', 'reason': f'{register} overwritten by {insn.mnemonic} {insn.op_str}',
                'instruction_va': hex(insn.address)}
    return {'status': 'unknown', 'reason': f'no dominating ADR/ADRP address producer for {register}'}


def target_context(image, address):
    fdes = containing_fde(image, address)
    symbols = containing_symbols(image, address)
    return {
        'address': hex(address),
        'fde': [{'start': hex(r['start']), 'size': hex(r['size'])} for r in fdes[:3]],
        'symbols': [{'name': r['name'], 'start': hex(r['value']), 'size': hex(r['size'])} for r in symbols[:3]],
    }


def instruction_reference(image, instructions, index):
    insn = instructions[index]
    ops = insn.operands
    mnemonic = insn.mnemonic
    if mnemonic in {'b', 'bl', 'cbz', 'cbnz', 'tbz', 'tbnz'} or mnemonic.startswith('b.'):
        if ops and ops[-1].type == ARM64_OP_IMM:
            return {'status': 'resolved', 'kind': 'control_flow_target', 'address': int(ops[-1].imm)}
        return {'status': 'unknown', 'kind': 'control_flow_target', 'reason': 'no immediate branch target operand'}
    if mnemonic in {'adr', 'adrp'} and len(ops) >= 2 and ops[1].type == ARM64_OP_IMM:
        return {'status': 'resolved', 'kind': 'adr' if mnemonic == 'adr' else 'adrp_page',
                'address': int(ops[1].imm)}
    if mnemonic.startswith('ldr') and len(ops) >= 2 and ops[1].type == ARM64_OP_IMM:
        return {'status': 'resolved', 'kind': 'pc_relative_literal_load', 'address': int(ops[1].imm)}
    parsed = _ADD_IMM.match(mnemonic + ' ' + insn.op_str)
    if parsed:
        base = resolve_address_register(instructions, index, parsed.group(2))
        if base['status'] != 'resolved':
            return {'status': 'unknown', 'kind': 'adrp_add', 'reason': base['reason']}
        amount = int(parsed.group(3), 0) << int(parsed.group(4) or '0')
        return {'status': 'resolved', 'kind': 'adrp_add', 'address': base['address'] + amount,
                'base_address': base['address'], 'base_via': base['via']}
    mem = _MEM_BASE.search(insn.op_str)
    if mem and mnemonic.startswith(('ldr', 'str', 'ldp', 'stp', 'ldur', 'stur')):
        base = resolve_address_register(instructions, index, mem.group(1))
        if base['status'] != 'resolved':
            return {'status': 'unknown', 'kind': 'addressed_load_or_store', 'reason': base['reason']}
        displacement = int(mem.group(2) or '0', 0)
        return {'status': 'resolved', 'kind': 'addressed_load_or_store',
                'address': base['address'] + displacement, 'base_address': base['address'],
                'base_via': base['via'], 'displacement': displacement,
                'index_operand': mem.group(3)}
    return {'status': 'unknown', 'kind': 'unsupported_or_non_pc_relative',
            'reason': 'no supported immediate PC-relative reference form; instruction semantics remain unclassified'}


def enrich_reference(image, reference):
    if reference['status'] != 'resolved':
        return reference
    address = reference['address']
    row = dict(reference)
    if reference['kind'] == 'control_flow_target':
        row['target_context'] = target_context(image, address)
    else:
        row['target_data'] = read_only_snapshot(image, address)
    return row


def adrp_effective_references(image, instructions, index):
    """Follow a page producer to its first bounded ADD/load use when recoverable."""
    insn = instructions[index]
    if insn.mnemonic != 'adrp' or not insn.operands:
        return []
    reg = canonical_register(insn.reg_name(insn.operands[0].reg))
    page = int(insn.operands[1].imm)
    rows = []
    for next_index in range(index + 1, min(len(instructions), index + 12)):
        use = instructions[next_index]
        if not reg_was_read(use, reg):
            if reg_was_written(use, reg):
                break
            continue
        ref = instruction_reference(image, instructions, next_index)
        if (ref.get('status') == 'resolved' and ref.get('kind') in {'adrp_add', 'addressed_load_or_store'}
                and ref.get('base_address') == page):
            ref = enrich_reference(image, ref)
            rows.append({'instruction_index': next_index, 'instruction_va': hex(use.address),
                         'instruction': use.mnemonic + ' ' + use.op_str, 'reference': ref})
            break
        if reg_was_written(use, reg):
            break
    return rows


def aligned_differences(old_insns, new_insns):
    differences = []
    count = max(len(old_insns), len(new_insns))
    for index in range(count):
        old = old_insns[index] if index < len(old_insns) else None
        new = new_insns[index] if index < len(new_insns) else None
        same = old is not None and new is not None and old.bytes == new.bytes
        if not same:
            differences.append((index, old, new))
    return differences


def changed_instruction_row(old_image, new_image, old_insns, new_insns, index, old, new):
    def item(insn):
        if insn is None:
            return None
        return {'address': hex(insn.address), 'bytes': insn.bytes.hex(),
                'mnemonic': insn.mnemonic, 'operands': insn.op_str}

    old_ref = instruction_reference(old_image, old_insns, index) if old is not None else {'status': 'unknown', 'reason': 'instruction absent'}
    new_ref = instruction_reference(new_image, new_insns, index) if new is not None else {'status': 'unknown', 'reason': 'instruction absent'}
    old_ref = enrich_reference(old_image, old_ref)
    new_ref = enrich_reference(new_image, new_ref)
    if old is not None and old.mnemonic == 'adrp':
        old_ref['derived_effective_references'] = adrp_effective_references(old_image, old_insns, index)
    if new is not None and new.mnemonic == 'adrp':
        new_ref['derived_effective_references'] = adrp_effective_references(new_image, new_insns, index)
    if old_ref.get('status') == 'resolved' and new_ref.get('status') == 'resolved':
        if old_ref.get('kind') != new_ref.get('kind'):
            classification = 'unknown_reference_kind_changed'
        elif old_ref['kind'] == 'control_flow_target':
            classification = ('branch_target_unchanged' if old_ref.get('address') == new_ref.get('address')
                              else 'unknown_branch_target_changed')
        elif old_ref['kind'] == 'adrp_page':
            old_derived = old_ref.get('derived_effective_references', [])
            new_derived = new_ref.get('derived_effective_references', [])
            if len(old_derived) == len(new_derived) == 1:
                a = old_derived[0]['reference'].get('target_data', {})
                b = new_derived[0]['reference'].get('target_data', {})
                if a.get('status') == b.get('status') == 'read' and a.get('hex') == b.get('hex'):
                    classification = 'adrp_page_rebased_to_identical_bounded_read_only_data'
                else:
                    classification = 'unknown_adrp_effective_target_data_differed_or_unreadable'
            else:
                classification = 'unknown_adrp_effective_target_not_uniquely_resolved'
        else:
            old_data = old_ref.get('target_data', {})
            new_data = new_ref.get('target_data', {})
            if old_data.get('status') == new_data.get('status') == 'read':
                classification = ('read_only_target_data_identical' if old_data.get('hex') == new_data.get('hex')
                                  else 'unknown_read_only_target_data_differed')
            else:
                classification = 'unknown_target_data_not_bounded_read_only'
    else:
        classification = 'unknown_reference_or_non_pc_relative_semantics'
    return {
        'instruction_index': index,
        'old': item(old),
        'new': item(new),
        'classification': classification,
        'old_reference': old_ref,
        'new_reference': new_ref,
    }


def function_for_site(image, site):
    fdes = containing_fde(image, site)
    if len(fdes) == 1:
        fde = fdes[0]
        return {'method': 'exact_containing_FDE', 'start': fde['start'], 'size': fde['size'],
                'names': best_name_matches(image, fde['start']), 'matches': fdes}
    if len(fdes) > 1:
        return {'method': 'ambiguous_FDE', 'matches': fdes}
    symbols = containing_symbols(image, site)
    if len(symbols) == 1:
        sym = symbols[0]
        return {'method': 'mini_debugdata_function_symbol_fallback', 'start': sym['value'],
                'size': sym['size'], 'names': [sym['name']], 'matches': symbols}
    if symbols:
        best = symbols[0]
        same_start = [r for r in symbols if r['value'] == best['value'] and r['size'] == best['size']]
        if len(same_start) >= 1:
            return {'method': 'mini_debugdata_function_symbol_fallback_aliased', 'start': best['value'],
                    'size': best['size'], 'names': sorted(set(r['name'] for r in same_start)), 'matches': symbols}
    return {'method': 'unresolved', 'matches': symbols}


def compare_function(old_image, new_image, site_rows):
    site = site_rows[0]['site_va']
    old_fn = function_for_site(old_image, site)
    new_fn = function_for_site(new_image, site)
    base = {'site_vas': [hex(row['site_va']) for row in site_rows],
            'site_sources': [{'site_va': hex(row['site_va']), 'sources': row['sources']} for row in site_rows],
            'old_resolution': old_fn, 'new_resolution': new_fn}
    if old_fn['method'] in {'unresolved', 'ambiguous_FDE'} or new_fn['method'] in {'unresolved', 'ambiguous_FDE'}:
        return {**base, 'status': 'unknown_function_boundary', 'differences': []}
    old_start, new_start = old_fn['start'], new_fn['start']
    old_size, new_size = old_fn['size'], new_fn['size']
    old_code = old_image['read_va'](old_start, old_size)
    new_code = new_image['read_va'](new_start, new_size)
    old_insns, old_covered = disassemble(old_code, old_start)
    new_insns, new_covered = disassemble(new_code, new_start)
    diff = aligned_differences(old_insns, new_insns)
    changed = [changed_instruction_row(old_image, new_image, old_insns, new_insns, i, a, b)
               for i, a, b in diff]
    unresolved = [row for row in changed if row['classification'].startswith('unknown')]
    return {
        **base,
        'status': 'compared',
        'function_name_candidates': {'old': old_fn.get('names', []), 'new': new_fn.get('names', [])},
        'old_function': {'start': hex(old_start), 'size': old_size, 'size_hex': hex(old_size),
                         'body_sha256': hashlib.sha256(old_code).hexdigest(), 'body_hex': old_code.hex(),
                         'decoded_instruction_count': len(old_insns), 'decoded_bytes': old_covered},
        'new_function': {'start': hex(new_start), 'size': new_size, 'size_hex': hex(new_size),
                         'body_sha256': hashlib.sha256(new_code).hexdigest(), 'body_hex': new_code.hex(),
                         'decoded_instruction_count': len(new_insns), 'decoded_bytes': new_covered},
        'function_starts_equal': old_start == new_start,
        'function_sizes_equal': old_size == new_size,
        'whole_body_bytes_equal': old_code == new_code,
        'instruction_count_equal': len(old_insns) == len(new_insns),
        'changed_instruction_count': len(changed),
        'changed_instruction_unknown_count': len(unresolved),
        'differences': changed,
    }


def parse_script_sites(mapping):
    sites = defaultdict(list)

    def add(address, source):
        sites[int(address)].append(source)

    for index, (source_va, size) in enumerate(mapping.CORE_GUARD_WINDOWS, 1):
        add(mapping.MYRON_CORE_ADDRESSES[source_va], {
            'kind': 'mapped_core_guard_window', 'index': index,
            'source_va': hex(source_va), 'mapped_va': hex(mapping.MYRON_CORE_ADDRESSES[source_va]), 'bytes': size,
        })
    for index, source_va in enumerate(mapping.JPEG_GUARD_VAS, 1):
        add(mapping.MYRON_CORE_ADDRESSES[source_va], {
            'kind': 'mapped_jpeg_guard_window', 'index': index,
            'source_va': hex(source_va), 'mapped_va': hex(mapping.MYRON_CORE_ADDRESSES[source_va]),
        })

    native = (SCRIPT_DIR / 'native.js').read_text()
    field = (SCRIPT_DIR / 'field.js').read_text()
    awb = (SCRIPT_DIR / 'awb-live.js').read_text()
    for filename, source in [('native.js', native), ('field.js', field)]:
        for match in re.finditer(r'privateFactoryGuard\s*\(\s*core\s*,\s*\{\s*va\s*:\s*(0x[0-9a-f]+)', source, re.I):
            add(int(match.group(1), 16), {'kind': 'direct_core_guard', 'script': filename,
                                         'source_offset': match.start(), 'va': match.group(1)})
        for match in re.finditer(r'core\.base\.add\(\s*(0x[0-9a-f]+)\s*\)', source, re.I):
            add(int(match.group(1), 16), {'kind': 'direct_core_base_reference', 'script': filename,
                                         'source_offset': match.start(), 'va': match.group(1)})
    for match in re.finditer(r'\[\s*qcom\s*,\s*(0x[0-9a-f]+)', awb, re.I):
        add(int(match.group(1), 16), {'kind': 'qcom_hook_site', 'script': 'awb-live.js',
                                     'source_offset': match.start(), 'va': match.group(1)})

    lens = re.search(r'core:\{path:[^\n]+?vtable:(0x[0-9a-f]+),ctor:(0x[0-9a-f]+)', native, re.I)
    if not lens:
        raise ValueError('Could not parse frozen native.js core vtable/ctor contract')
    vtable_va, ctor_va = int(lens.group(1), 16), int(lens.group(2), 16)
    add(ctor_va, {'kind': 'core_constructor', 'script': 'native.js', 'va': hex(ctor_va), 'required_size': 104})
    registry_start = native.index('const sensorTuningRegistrySpec=')
    registry_end = native.index('function sensorTuningRegistryName', registry_start)
    registry_text = native[registry_start:registry_end]
    instance = re.search(r'instanceVa:(0x[0-9a-f]+)', registry_text, re.I)
    guard = re.search(r'guardVa:(0x[0-9a-f]+)', registry_text, re.I)
    if not instance or not guard:
        raise ValueError('Could not parse sensor registry static addresses')
    instance_va, guard_va = int(instance.group(1), 16), int(guard.group(1), 16)
    for label, va in [('registry_instance_pointer', instance_va), ('registry_guard_variable', guard_va)]:
        add(va, {'kind': 'static_registry_bss_address', 'script': 'native.js', 'role': label, 'va': hex(va)})
    registry_exports = []
    for match in re.finditer(r"\{symbol:'([^']+)',va:(0x[0-9a-f]+),head:'([0-9a-f]+)'\}", registry_text, re.I):
        symbol, va_text, head = match.groups()
        va = int(va_text, 16)
        registry_exports.append({'symbol': symbol, 'va': hex(va), 'guard_head': head})
        add(va, {'kind': 'sensor_registry_export', 'script': 'native.js', 'symbol': symbol,
                 'va': hex(va), 'guard_head': head})
    if len(registry_exports) != 5:
        raise ValueError(f'Expected five sensor registry exports, found {len(registry_exports)}')
    manager_start = native.index("const prefix='_ZN4CamX17TuningDataManager'")
    manager_end = native.index('const sourceManagers=[]', manager_start)
    manager_text = native[manager_start:manager_end]
    manager_prefix = '_ZN4CamX17TuningDataManager'
    tuning_manager_exports = sorted(set(manager_prefix + match.group(1)
                                        for match in re.finditer(r"fn\('([^']+)'", manager_text)))
    if len(tuning_manager_exports) != 5:
        raise ValueError(f'Expected five original tuning-manager core exports, found {len(tuning_manager_exports)}')
    # native.js passes this core-relative word to a guarded hook.
    vtable_size = 432
    return sites, {
        'vtable_va': vtable_va, 'vtable_bytes': vtable_size,
        'ctor_va': ctor_va, 'ctor_required_size': 104,
        'registry_instance_va': instance_va, 'registry_guard_va': guard_va,
        'registry_exports': registry_exports,
        'tuning_manager_exports': tuning_manager_exports,
    }


def section_comparison(old_image, new_image):
    old_sections = {row['name']: row for row in old_image['sections'] if row['name']}
    new_sections = {row['name']: row for row in new_image['sections'] if row['name']}
    rows = []
    for name in sorted(set(old_sections) | set(new_sections)):
        a, b = old_sections.get(name), new_sections.get(name)
        if a is None or b is None:
            rows.append({'name': name, 'status': 'added_or_removed', 'old_present': a is not None, 'new_present': b is not None})
            continue
        a_data, b_data = a.get('data'), b.get('data')
        same = a['address'] == b['address'] and a['size'] == b['size'] and a['type'] == b['type'] and a_data == b_data
        rows.append({'name': name, 'same_address_size_type_and_bytes': same,
                     'old_address': hex(a['address']), 'new_address': hex(b['address']),
                     'old_size': a['size'], 'new_size': b['size'], 'type': a['type'],
                     'old_sha256': hashlib.sha256(a_data).hexdigest() if a_data is not None else None,
                     'new_sha256': hashlib.sha256(b_data).hexdigest() if b_data is not None else None})
    return rows


def mini_symbol_comparison(old_image, new_image):
    old_rows = old_image['mini_symbols']
    new_rows = new_image['mini_symbols']
    shape = lambda row: (row['value'], row['size'], row['type'], row['bind'], row['section_index'])
    old_shapes, new_shapes = Counter(map(shape, old_rows)), Counter(map(shape, new_rows))
    old_by_shape, new_by_shape = defaultdict(list), defaultdict(list)
    for row in old_rows:
        old_by_shape[shape(row)].append(row['name'])
    for row in new_rows:
        new_by_shape[shape(row)].append(row['name'])
    name_changes = []
    for key in sorted(set(old_by_shape) & set(new_by_shape)):
        a, b = sorted(old_by_shape[key]), sorted(new_by_shape[key])
        if a != b:
            name_changes.append({'value': hex(key[0]), 'size': hex(key[1]), 'type': key[2],
                                 'old_names': a, 'new_names': b})
    return {
        'old_symbol_row_count': len(old_rows), 'new_symbol_row_count': len(new_rows),
        'defined_symbol_address_size_type_bind_section_multiset_equal': old_shapes == new_shapes,
        'name_only_or_same-shape_name_changes': name_changes,
        'unmatched_old_shapes_count': sum((old_shapes - new_shapes).values()),
        'unmatched_new_shapes_count': sum((new_shapes - old_shapes).values()),
    }


def relocation_window(image, start, size):
    return sorted((row for row in image['relocations'] if start <= row['offset'] < start + size), key=lambda r: r['offset'])


def dynamic_symbol_rows(image, name):
    elf = ELFFile(io.BytesIO(image['blob']))
    table = elf.get_section_by_name('.dynsym')
    return [
        {'name': symbol.name, 'value': int(symbol['st_value']), 'size': int(symbol['st_size']),
         'type': str(symbol['st_info']['type']), 'bind': str(symbol['st_info']['bind']),
         'section_index': str(symbol['st_shndx'])}
        for symbol in table.iter_symbols() if symbol.name == name
    ]


def bss_registry_comparison(old_image, new_image, static_addresses):
    rows = []
    for address in static_addresses:
        pair = {}
        for label, image in [('old', old_image), ('new', new_image)]:
            bss = section_by_name(image, '.bss')
            segs = [s for s in image['segments'] if s['address'] <= address < s['address'] + s['memory_size']]
            segment = segs[0] if len(segs) == 1 else None
            in_bss = bool(bss and bss['type'] == 'SHT_NOBITS' and bss['address'] <= address < bss['address'] + bss['size'])
            zero_tail = bool(segment and segment['address'] + segment['file_size'] <= address < segment['address'] + segment['memory_size'])
            nearby = [r for r in image['relocations'] if abs(r['offset'] - address) <= 64]
            relr_nearby = [hex(offset) for offset in image['relr_offsets'] if abs(offset - address) <= 64]
            references = [r for r in image['relocations'] if r['resolved_target'] is not None and abs(r['resolved_target'] - address) <= 64]
            pair[label] = {
                'bss_section': ({'address': hex(bss['address']), 'size': bss['size'], 'type': bss['type']}
                                if bss else None),
                'bss_contains_address': in_bss,
                'load_segment': ({'address': hex(segment['address']), 'file_size': segment['file_size'],
                                  'memory_size': segment['memory_size']} if segment else None),
                'address_in_zero_fill_tail': zero_tail,
                'zero_fill_semantics': 'ELF PT_LOAD memory tail is zero-filled before constructors' if zero_tail else 'not established',
                'relocations_at_or_near_address': nearby,
                'relr_slots_at_or_near_address': relr_nearby,
                'relocations_resolving_to_or_near_address': references,
                'mini_debugdata_symbols_covering_address': [
                    {'name': s['name'], 'value': hex(s['value']), 'size': hex(s['size']), 'type': s['type']}
                    for s in containing_symbols(image, address, function_only=False)[:8]
                ],
            }
        rows.append({'address': hex(address), 'offset_from_bss_start_old':
                     (address - section_by_name(old_image, '.bss')['address']) if section_by_name(old_image, '.bss') else None,
                     'old': pair['old'], 'new': pair['new'],
                     'bss_section_layout_equal': pair['old']['bss_section'] == pair['new']['bss_section'],
                     'zero_fill_semantics_both': pair['old']['address_in_zero_fill_tail'] and pair['new']['address_in_zero_fill_tail']})
    return rows


def registry_export_comparison(old_image, new_image, exports):
    rows = []
    for item in exports:
        old_rows = dynamic_symbol_rows(old_image, item['symbol'])
        new_rows = dynamic_symbol_rows(new_image, item['symbol'])
        expected = int(item['va'], 16)
        old_ok = len(old_rows) == 1 and old_rows[0]['value'] == expected and old_rows[0]['type'] == 'STT_FUNC'
        new_ok = len(new_rows) == 1 and new_rows[0]['value'] == expected and new_rows[0]['type'] == 'STT_FUNC'
        rows.append({**item, 'old_dynamic_symbols': old_rows, 'new_dynamic_symbols': new_rows,
                     'old_unique_function_at_expected_va': old_ok,
                     'new_unique_function_at_expected_va': new_ok,
                     'old_unique_function': old_ok, 'new_unique_function': new_ok,
                     'same_value': old_ok and new_ok and old_rows[0]['value'] == new_rows[0]['value'],
                     'export_binding_equal': old_rows == new_rows})
    return rows


def named_export_comparison(old_image, new_image, names, expected_rows=None):
    expected_rows = expected_rows or {}
    rows = []
    for name in names:
        old_rows, new_rows = dynamic_symbol_rows(old_image, name), dynamic_symbol_rows(new_image, name)
        old_va, new_va = (old_rows[0]['value'] if len(old_rows) == 1 else None,
                          new_rows[0]['value'] if len(new_rows) == 1 else None)
        expected = expected_rows.get(name)
        rows.append({'symbol': name, 'expected_va': hex(expected) if expected is not None else None,
                     'old_dynamic_symbols': old_rows, 'new_dynamic_symbols': new_rows,
                     'old_unique_function': len(old_rows) == 1 and old_rows[0]['type'] == 'STT_FUNC',
                     'new_unique_function': len(new_rows) == 1 and new_rows[0]['type'] == 'STT_FUNC',
                     'old_value': hex(old_va) if old_va is not None else None,
                     'new_value': hex(new_va) if new_va is not None else None,
                     'same_value': old_va is not None and old_va == new_va,
                     'expected_value_matches': expected is None or old_va == expected == new_va})
    return rows


def changed_instruction_summary(function_rows):
    classes, mnemonics = Counter(), Counter()
    branch_changes = 0
    for function in function_rows:
        for diff in function.get('differences', []):
            classes[diff['classification']] += 1
            if diff.get('old'):
                mnemonics[diff['old']['mnemonic']] += 1
            if diff['classification'].startswith('unknown_branch'):
                branch_changes += 1
    return {'classification_counts': dict(sorted(classes.items())),
            'old_mnemonic_counts': dict(sorted(mnemonics.items())),
            'changed_branch_target_count': branch_changes,
            'changed_instruction_count': sum(classes.values())}


def selfcheck():
    # Fixture: identical bodies compare empty; a changed branch remains explicit with both targets.
    same_old, _ = disassemble(bytes.fromhex('00000014c0035fd6'), 0x4000)
    same_new, _ = disassemble(bytes.fromhex('00000014c0035fd6'), 0x4000)
    assert aligned_differences(same_old, same_new) == []
    branch_old, _ = disassemble(bytes.fromhex('00000014c0035fd6'), 0x4000)
    branch_new, _ = disassemble(bytes.fromhex('01000014c0035fd6'), 0x4000)
    changed = aligned_differences(branch_old, branch_new)
    assert len(changed) == 1 and changed[0][0] == 0
    old_target = instruction_reference(None, branch_old, 0)
    new_target = instruction_reference(None, branch_new, 0)
    assert old_target['address'] == 0x4000 and new_target['address'] == 0x4004
    return {'passed': True, 'cases': ['old-vs-old identical body', 'changed branch target retained']}


def main():
    checks = selfcheck()
    if hashlib.sha256(OLD.read_bytes()).hexdigest() != OLD_SHA:
        raise ValueError('Frozen old core SHA-256 differs from the pinned input')
    if hashlib.sha256(NEW.read_bytes()).hexdigest() != NEW_SHA:
        raise ValueError('Extracted OS4.0.5.0 core SHA-256 differs from the pinned input')

    mapping = load_mapping()
    sites, script_contract = parse_script_sites(mapping)
    old_image, new_image = load_image(OLD), load_image(NEW)
    if old_image['sha256'] != OLD_SHA or new_image['sha256'] != NEW_SHA:
        raise ValueError('Image SHA changed between pinning and parsing')

    registry_export_symbols = registry_export_comparison(old_image, new_image, script_contract['registry_exports'])
    registry_expected = {row['symbol']: int(row['va'], 16) for row in script_contract['registry_exports']}
    tuning_export_symbols = named_export_comparison(old_image, new_image, script_contract['tuning_manager_exports'])
    all_native_exports = registry_export_symbols + tuning_export_symbols
    for row in all_native_exports:
        if row['old_unique_function'] and row['new_unique_function'] and row['same_value']:
            va_text = row.get('old_value') or row['va']
            va = int(va_text, 16)
            source = {'kind': 'native_core_export', 'script': 'native.js', 'symbol': row['symbol'],
                      'va': va_text}
            if row['symbol'] in registry_expected:
                source['registry_export'] = True
            else:
                source['tuning_manager_export'] = True
            sites.setdefault(va, []).append(source)

    known_windows = json.loads(GUARD_JSON.read_text())
    known_by_va = {int(row['va'], 16): row for row in known_windows}
    guard_window_rows = []
    for source_va, length in mapping.CORE_GUARD_WINDOWS:
        va = mapping.MYRON_CORE_ADDRESSES[source_va]
        guard_window_rows.append({'kind': 'core', 'source_va': hex(source_va), 'va': hex(va), 'bytes': length})
    for source_va in mapping.JPEG_GUARD_VAS:
        va = mapping.MYRON_CORE_ADDRESSES[source_va]
        existing = known_by_va.get(va)
        if not existing:
            raise ValueError(f'JPEG guard window missing from prior exact comparison at {va:#x}')
        guard_window_rows.append({'kind': 'jpeg', 'source_va': hex(source_va), 'va': hex(va), 'bytes': len(existing['old']) // 2})
    for row in guard_window_rows:
        va, size = int(row['va'], 16), row['bytes']
        prior = known_by_va.get(va)
        old_bytes, new_bytes = old_image['read_va'](va, size), new_image['read_va'](va, size)
        row.update({'old_hex': old_bytes.hex(), 'new_hex': new_bytes.hex(),
                    'equal': old_bytes == new_bytes,
                    'prior_comparison_present': prior is not None,
                    'prior_comparison_bytes_equal': bool(prior and prior['equal'] and prior['old'] == old_bytes.hex() and prior['new'] == new_bytes.hex())})

    function_groups = defaultdict(list)
    for va, rows in sites.items():
        if any(row.get('kind') == 'static_registry_bss_address' for row in rows):
            continue
        old_fn, new_fn = function_for_site(old_image, va), function_for_site(new_image, va)
        key = (old_fn.get('start'), old_fn.get('size'), old_fn.get('method'),
               new_fn.get('start'), new_fn.get('size'), new_fn.get('method'))
        function_groups[key].append({'site_va': va, 'sources': rows})
    body_rows = [compare_function(old_image, new_image, rows)
                 for _key, rows in sorted(function_groups.items(), key=lambda item: min(r['site_va'] for r in item[1]))]
    vtable_va, vtable_size = script_contract['vtable_va'], script_contract['vtable_bytes']
    old_vtable, new_vtable = old_image['read_va'](vtable_va, vtable_size), new_image['read_va'](vtable_va, vtable_size)
    old_relr_slots = [hex(address) for address in old_image['relr_offsets'] if vtable_va <= address < vtable_va + vtable_size]
    new_relr_slots = [hex(address) for address in new_image['relr_offsets'] if vtable_va <= address < vtable_va + vtable_size]
    vtable = {
        'address': hex(vtable_va), 'bytes': vtable_size,
        'old_hex': old_vtable.hex(), 'new_hex': new_vtable.hex(),
        'old_sha256': hashlib.sha256(old_vtable).hexdigest(), 'new_sha256': hashlib.sha256(new_vtable).hexdigest(),
        'window_bytes_equal': old_vtable == new_vtable,
        'old_traditional_relocations': relocation_window(old_image, vtable_va, vtable_size),
        'new_traditional_relocations': relocation_window(new_image, vtable_va, vtable_size),
        'old_relr_slot_offsets': old_relr_slots,
        'new_relr_slot_offsets': new_relr_slots,
        'relocation_note': 'A zero traditional RELA-row count is not a zero-relocation claim: packed RELR targets are decoded separately, and the complete .relr.dyn section is compared byte-for-byte.',
    }
    vtable['traditional_relocations_equal'] = vtable['old_traditional_relocations'] == vtable['new_traditional_relocations']
    vtable['relr_slots_equal'] = old_relr_slots == new_relr_slots

    static = bss_registry_comparison(old_image, new_image,
                                     [script_contract['registry_instance_va'], script_contract['registry_guard_va']])
    sections = section_comparison(old_image, new_image)
    required_sections = {'.dynsym', '.eh_frame', '.rela.dyn', '.rela.plt', '.relr.dyn'}
    required_section_rows = {row['name']: row for row in sections if row['name'] in required_sections}
    vtable['relr_section_raw_equal'] = required_section_rows.get('.relr.dyn', {}).get('same_address_size_type_and_bytes', False)
    mini_symbols = mini_symbol_comparison(old_image, new_image)
    ctor = next((row for row in body_rows if hex(script_contract['ctor_va']) in row['site_vas']), None)
    if ctor and ctor.get('old_function', {}).get('size') != script_contract['ctor_required_size']:
        ctor['required_size_check'] = {'expected': script_contract['ctor_required_size'],
                                       'actual': ctor.get('old_function', {}).get('size'), 'passed': False}
    elif ctor:
        ctor['required_size_check'] = {'expected': script_contract['ctor_required_size'],
                                       'actual': ctor['old_function']['size'], 'passed': True}

    unknowns = []
    for row in body_rows:
        if row['status'] != 'compared':
            unknowns.append({'site_vas': row['site_vas'], 'reason': row['status']})
        for diff in row.get('differences', []):
            if diff['classification'].startswith('unknown'):
                unknowns.append({'site_vas': row['site_vas'], 'instruction_index': diff['instruction_index'],
                                 'classification': diff['classification'], 'old': diff['old'], 'new': diff['new']})
    for row in guard_window_rows:
        if not row['equal'] or not row['prior_comparison_bytes_equal']:
            unknowns.append({'site_va': row['va'], 'reason': 'guard-window cross-check mismatch'})
    for row in registry_export_symbols:
        if not row['old_unique_function_at_expected_va'] or not row['new_unique_function_at_expected_va']:
            unknowns.append({'site_va': row['va'], 'reason': 'registry export not uniquely present at pinned VA',
                             'symbol': row['symbol']})
    for row in tuning_export_symbols:
        if not row['old_unique_function'] or not row['new_unique_function'] or not row['same_value']:
            unknowns.append({'symbol': row['symbol'], 'reason': 'tuning-manager export is not uniquely bound at the same VA',
                             'old_value': row['old_value'], 'new_value': row['new_value']})

    result = {
        'status': 'COMPLETE_TARGETED_WITH_UNKNOWN_DIFFERENCES' if unknowns else 'COMPLETE_TARGETED_CLASSIFIED',
        'scope': 'Deterministic offline ELF evidence for every mapped core/JPEG guard VA and frozen307 Myron core address used by native.js, field.js, and awb-live.js; not whole-library semantic equivalence.',
        'method': {
            'analysis': 'ordinary offline shell evidence using installed pyelftools and Capstone plus the existing project helper check_core_direct_hook_bodies.py ELF/PT_LOAD/mini-debugdata reader',
            'function_boundary_preference': 'containing .eh_frame FDE; .gnu_debugdata function symbol used only if no containing FDE exists',
            'instruction_compare': 'entire resolved function bodies, exact byte comparison, AArch64 instructions aligned by body offset; every differing instruction carries old/new address, bytes, mnemonic and operands',
            'pc_relative_review': 'ADR/ADRP, ADRP+ADD, ADRP-based loads/stores, literal loads and immediate control-flow targets are decoded when possible; bounded read-only target data is included; unresolved or non-PC-relative semantic differences remain explicit unknowns',
            'no_immediate_masking': True,
            'rea_used': False,
            'rea_note': 'REA/Hopper overview previously timed out; this is ordinary offline shell analysis, not decompilation evidence',
            'runtime_or_phone_tested': False,
        },
        'inputs': {
            'old': {'path': str(OLD.relative_to(ROOT)), 'sha256': old_image['sha256'], 'build_id': old_image['build_id']},
            'new': {'path': str(NEW.relative_to(ROOT)), 'sha256': new_image['sha256'], 'build_id': new_image['build_id']},
            'sha_pins_enforced': True,
        },
        'selfcheck': checks,
        'guard_windows': {'count_core': len(mapping.CORE_GUARD_WINDOWS), 'count_jpeg': len(mapping.JPEG_GUARD_VAS),
                          'original_mapping_delta': hex(mapping.CORE_VA_DELTA), 'rows': guard_window_rows},
        'frozen_script_contract': script_contract,
        'full_function_bodies': body_rows,
        'changed_instruction_summary': changed_instruction_summary(body_rows),
        'native_core_export_symbols': all_native_exports,
        'vtable_window': vtable,
        'static_registry_bss': static,
        'mini_debugdata_symbol_comparison': mini_symbols,
        'section_comparison': sections,
        'required_section_equality': {name: required_section_rows.get(name, {}).get('same_address_size_type_and_bytes', False)
                                      for name in sorted(required_sections)},
        'unknowns': unknowns,
        'decision_boundary': 'Evidence only. This script makes no compatibility admission, runtime, sensor, image-quality, capture, or cloud-processing claim; root planner owns acceptance.',
    }
    output = TASK / 'audit_core.json'
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    summary = {
        'status': result['status'], 'json': str(output),
        'input_sha256': {'old': old_image['sha256'], 'new': new_image['sha256']},
        'guard_windows': {'core': len(mapping.CORE_GUARD_WINDOWS), 'jpeg': len(mapping.JPEG_GUARD_VAS),
                          'all_equal': all(row['equal'] and row['prior_comparison_bytes_equal'] for row in guard_window_rows)},
        'functions': len(body_rows),
        'function_bodies_equal': sum(row.get('whole_body_bytes_equal') is True for row in body_rows),
        'function_bodies_differing': sum(row.get('whole_body_bytes_equal') is False for row in body_rows),
        'changed_instructions': sum(row.get('changed_instruction_count', 0) for row in body_rows),
        'changed_instruction_summary': result['changed_instruction_summary'],
        'unknowns': len(unknowns),
        'required_sections_equal': result['required_section_equality'],
        'registry_shape_equal': mini_symbols['defined_symbol_address_size_type_bind_section_multiset_equal'],
        'vtable_bytes_equal': vtable['window_bytes_equal'],
        'vtable_relocations_equal': vtable['traditional_relocations_equal'] and vtable['relr_slots_equal'] and vtable['relr_section_raw_equal'],
        'registry_bss_layout_equal': all(row['bss_section_layout_equal'] and row['zero_fill_semantics_both'] for row in static),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
