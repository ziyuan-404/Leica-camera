#!/usr/bin/env python3
"""Explain the two Myron engine body mismatches with bounded static evidence."""
import argparse
import hashlib
import io
import json
import lzma
import re
import site
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TASK = Path(__file__).resolve().parent
ROOT = TASK.parents[1]
HELPER_DIR = ROOT / "work/18pro-to-17pro-ksu/src/leica-moment-nezha28"
sys.path.insert(0, str(HELPER_DIR))
if not __import__("importlib.util").util.find_spec("capstone"):
    user_site = Path(site.getusersitepackages())
    if user_site.is_dir():
        sys.path.append(str(user_site))

from capstone import (  # noqa: E402
    CS_ARCH_ARM64, CS_GRP_CALL, CS_GRP_JUMP, CS_GRP_RET, CS_MODE_ARM, Cs,
    arm64_const,
)
from elftools.common.exceptions import ELFError  # noqa: E402
from elftools.elf.elffile import ELFFile  # noqa: E402
from audit_series_engine import image, normalized  # noqa: E402
from check_ota_call_targets import code_with_strings, got_references, imported  # noqa: E402


AUDIT_JSON = TASK / "engine-audit.json"
OLD_PATH = ROOT / "work/release231-20261018/myron/odm/lib64/libmialgoengine.so"
NEW_PATH = ROOT / "work/myron4050-20261026/stock/odm/lib64/libmialgoengine.so"
DEFAULT_OUTPUT = TASK / "engine-body-audit.json"
FUNCTION_LABELS = ("MiaNode::init", "MiaOfflineSession::selectPipeline")
IMM12_MASK = 0x003FFC00
LDR_LITERAL_MASK = 0x00FFFFE0
ADRP_MASK = 0x9F000000
ADRP_VALUE = 0x90000000


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sign(value: int, bits: int) -> int:
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def is_adrp(word: int) -> bool:
    return word & ADRP_MASK == ADRP_VALUE


def adrp_page(word: int, address: int) -> int:
    imm = ((word >> 5) & 0x7FFFF) << 2 | ((word >> 29) & 3)
    return (address & ~0xFFF) + (sign(imm, 21) << 12)


def add_imm_target(word: int, page: int) -> int:
    imm12 = (word >> 10) & 0xFFF
    shift = (word >> 22) & 1
    return page + (imm12 << (12 if shift else 0))


def decode_direct_branch(word: int, address: int) -> Optional[Dict[str, Any]]:
    if word & 0x7C000000 == 0x14000000:
        is_link = bool(word & 0x80000000)
        return {"kind": "bl" if is_link else "b", "target": address + (sign(word & 0x3FFFFFF, 26) << 2)}
    if word & 0xFF000010 == 0x54000000:
        return {"kind": "b.cond", "condition": word & 15,
                "target": address + (sign((word >> 5) & 0x7FFFF, 19) << 2)}
    if word & 0x7E000000 == 0x34000000:
        return {"kind": "cbnz" if word & (1 << 24) else "cbz", "register": word & 31,
                "target": address + (sign((word >> 5) & 0x7FFFF, 19) << 2)}
    if word & 0x7E000000 == 0x36000000:
        bit = ((word >> 19) & 0x1F) | (((word >> 31) & 1) << 5)
        return {"kind": "tbnz" if word & (1 << 24) else "tbz", "register": word & 31, "bit": bit,
                "target": address + (sign((word >> 5) & 0x3FFF, 14) << 2)}
    return None


def is_literal_load(word: int) -> bool:
    return word & 0x3B000000 == 0x18000000


def literal_target(word: int, address: int) -> int:
    return address + (sign((word >> 5) & 0x7FFFF, 19) << 2)


def is_add_immediate(word: int) -> bool:
    return word & 0x7F000000 == 0x11000000


def is_unsigned_memory(word: int) -> bool:
    return word & 0x3B000000 == 0x39000000


def is_unscaled_memory(word: int) -> bool:
    return word & 0x3B200C00 == 0x38000000


def canonical_register(name: str) -> str:
    if not name:
        return "?"
    if name in ("wsp", "sp"):
        return "sp"
    if name in ("wzr", "xzr"):
        return "zr"
    if len(name) > 1 and name[0] in "wx" and name[1:].isdigit():
        return "x" + name[1:]
    return name


def encoded_x_register(index: int) -> str:
    return "zr" if index == 31 else "x{}".format(index)


class BodyAuditor:
    def __init__(self, old_path: Path, new_path: Path, max_fde_checks: int = 512):
        self.old_path, self.new_path = old_path, new_path
        self.old_image, _, self.old_fdes = image(old_path)
        self.new_image, _, self.new_fdes = image(new_path)
        self.old_bytes, self.new_bytes = self.old_image[0], self.new_image[0]
        self.old_elf = ELFFile(io.BytesIO(self.old_bytes))
        self.new_elf = ELFFile(io.BytesIO(self.new_bytes))
        self.old_disasm = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        self.new_disasm = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        self.old_disasm.detail = True
        self.new_disasm.detail = True
        self.max_fde_checks = max_fde_checks
        self.fde_results: Dict[Tuple[int, int], Dict[str, Any]] = {}
        self.fde_in_progress = set()
        self.old_symbols = self._symbols(self.old_elf)
        self.new_symbols = self._symbols(self.new_elf)
        self.old_section_data: Dict[int, bytes] = {}
        self.new_section_data: Dict[int, bytes] = {}
        self.reaching_cache: Dict[Tuple[str, int, int, str], List[set]] = {}

    def _symbols(self, elf: Any) -> List[Dict[str, Any]]:
        rows = []

        def add_table(table: Any, source: str, owner: Any) -> None:
            for symbol in table.iter_symbols():
                entry = symbol.entry
                if entry["st_shndx"] == "SHN_UNDEF" or not entry["st_size"] or not symbol.name:
                    continue
                symbol_type = str(entry["st_info"]["type"])
                if symbol_type not in ("STT_FUNC", "STT_NOTYPE", "STT_OBJECT"):
                    continue
                section_index = entry["st_shndx"]
                section_name = str(section_index)
                if isinstance(section_index, int) and section_index < owner.num_sections():
                    section_name = owner.get_section(section_index).name
                rows.append({
                    "name": symbol.name,
                    "value": int(entry["st_value"]),
                    "size": int(entry["st_size"]),
                    "type": symbol_type,
                    "binding": str(entry["st_info"]["bind"]),
                    "sectionIndex": section_index,
                    "section": section_name,
                    "source": source,
                })

        for section in elf.iter_sections():
            if section["sh_type"] in ("SHT_DYNSYM", "SHT_SYMTAB"):
                add_table(section, "dynsym" if section["sh_type"] == "SHT_DYNSYM" else "symtab", elf)
        mini = elf.get_section_by_name(".gnu_debugdata")
        if mini is not None:
            try:
                mini_elf = ELFFile(io.BytesIO(lzma.decompress(mini.data())))
                for section in mini_elf.iter_sections():
                    if section["sh_type"] in ("SHT_DYNSYM", "SHT_SYMTAB"):
                        add_table(section, "mini-symbol", mini_elf)
            except (EOFError, lzma.LZMAError, ELFError, ValueError):
                pass
        priority = {"dynsym": 0, "symtab": 1, "mini-symbol": 2}
        dedup = {}
        for row in rows:
            key = (row["name"], row["value"], row["size"], row["type"])
            if key not in dedup or priority[row["source"]] < priority[dedup[key]["source"]]:
                dedup[key] = row
        return sorted(dedup.values(), key=lambda row: (row["value"], row["size"], row["name"], priority[row["source"]]))

    def _section_data(self, elf: Any, cache: Dict[int, bytes], index: int) -> bytes:
        if index not in cache:
            cache[index] = elf.get_section(index).data()
        return cache[index]

    def _object_at(self, side: str, address: int) -> Optional[Dict[str, Any]]:
        rows = self.old_symbols if side == "old" else self.new_symbols
        matches = [row for row in rows if row["type"] == "STT_OBJECT"
                   and row["value"] <= address < row["value"] + row["size"]]
        return min(matches, key=lambda row: (row["size"], row["source"] != "dynsym", row["name"])) if matches else None

    def _nearby_objects(self, side: str, section_name: str, address: int) -> List[Dict[str, Any]]:
        rows = self.old_symbols if side == "old" else self.new_symbols
        nearby = [row for row in rows if row["type"] == "STT_OBJECT" and row["section"] == section_name
                  and abs(row["value"] - address) <= 64]
        nearby.sort(key=lambda row: (abs(row["value"] - address), row["value"], row["name"]))
        return [{"name": row["name"], "value": hex(row["value"]), "size": row["size"],
                 "source": row["source"], "distance": row["value"] - address,
                 "containsTarget": row["value"] <= address < row["value"] + row["size"]}
                for row in nearby[:12]]

    def _relocations_in(self, im: Any, start: int, size: int) -> List[Dict[str, Any]]:
        return [{"offset": address - start, "type": relocation["type"],
                 "symbol": relocation["symbol"], "addend": relocation["addend"]}
                for address, relocation in sorted(im[3].items()) if start <= address < start + size]

    def _target_data(self, side: str, target: int, width: Optional[int] = None,
                    c_string: bool = False) -> Dict[str, Any]:
        elf = self.old_elf if side == "old" else self.new_elf
        im = self.old_image if side == "old" else self.new_image
        cache = self.old_section_data if side == "old" else self.new_section_data
        object_symbol = self._object_at(side, target)
        for index, section in enumerate(elf.iter_sections()):
            start, size, flags = int(section["sh_addr"]), int(section["sh_size"]), int(section["sh_flags"])
            if not (flags & 2) or flags & 4:
                continue
            if not start <= target < start + size:
                continue
            offset = target - start
            available = size - offset
            if section["sh_type"] == "SHT_NOBITS":
                count = min(width if width is not None else 16, available)
                location = (["zero-fill-object", object_symbol["name"], target - object_symbol["value"], object_symbol["size"]]
                            if object_symbol else ["zero-fill-location", section.name, offset, count])
                return {
                    "resolved": True,
                    "kind": "zero-fill-location",
                    "address": hex(target),
                    "section": section.name,
                    "sectionOffset": offset,
                    "availableBytes": available,
                    "byteCount": count,
                    "initialBytesHex": "00" * count,
                    "objectSymbol": object_symbol,
                    "nearbyObjectSymbolCandidates": self._nearby_objects(side, section.name, target),
                    "dynamicContentsUnknown": True,
                    "comparisonSafe": False,
                    "locationComparable": True,
                    "signature": location,
                }
            raw = self._section_data(elf, cache, index)
            available = min(available, len(raw) - offset)
            if available <= 0:
                return {"resolved": False, "reason": "empty-or-non-file-backed-target", "address": hex(target),
                        "section": section.name}
            probe = raw[offset:offset + min(4096, available)]
            nul = probe.find(b"\0")
            # Printable non-empty NUL-terminated data is compared as a string.
            # An empty prefix is ambiguous unless a proven C-string consumer uses it.
            if width is None and nul >= 0 and (c_string or nul > 0):
                value = probe[:nul]
                try:
                    decoded = value.decode("utf-8")
                except UnicodeDecodeError:
                    decoded = None
                if decoded is not None and all(byte >= 32 for byte in value):
                    data = probe[:nul + 1]
                    kind = "empty-string" if not value else "string"
                    text = decoded
                else:
                    data = probe[:min(16, available)]
                    kind = "literal-prefix"
                    text = None
            else:
                data = probe[:min(width, available)] if width is not None else probe[:min(16, available)]
                kind = "literal-width" if width is not None else "literal-prefix"
                text = None
            object_data = None
            object_relocations = []
            if kind == "literal-prefix" and object_symbol is not None:
                object_start = object_symbol["value"]
                object_size = object_symbol["size"]
                object_offset = object_start - start
                if object_start >= start and object_offset + object_size <= len(raw):
                    object_data = raw[object_offset:object_offset + object_size]
                    object_relocations = self._relocations_in(im, object_start, object_size)
                    data = raw[offset:object_offset + object_size]
                    kind = "named-object"
            relocations = self._relocations_in(im, target, len(data)) if data else []
            comparison_safe = (kind in ("string", "empty-string") or kind == "named-object"
                               or kind == "literal-width" and width is not None and len(data) == width)
            if kind == "named-object":
                relocations = object_relocations
            return {
                "resolved": True,
                "kind": kind,
                "address": hex(target),
                "section": section.name,
                "sectionOffset": offset,
                "availableBytes": available,
                "bytesHex": data.hex(),
                "byteCount": len(data),
                "sha256": digest(data),
                "text": text,
                "objectSymbol": object_symbol if kind == "named-object" else None,
                "objectFullSha256": digest(object_data) if object_data is not None else None,
                "objectFullByteCount": len(object_data) if object_data is not None else None,
                "comparisonSafe": comparison_safe,
                "boundedPrefixOnly": kind == "literal-prefix",
                "emptyString": kind == "empty-string",
                "followingBytesAfterTerminator": probe[nul + 1:nul + 33].hex() if kind == "empty-string" else None,
                "relocations": relocations,
                "signature": (["named-object", object_symbol["name"], object_symbol["size"],
                               target - object_symbol["value"], digest(object_data), object_relocations]
                              if kind == "named-object" and object_symbol is not None and object_data is not None
                              else [kind, data.hex(), relocations]),
            }
        return {"resolved": False, "reason": "target-not-in-file-backed-allocated-data", "address": hex(target)}

    def _instructions(self, side: str, start: int, size: int) -> Tuple[bytes, List[Any]]:
        im = self.old_image if side == "old" else self.new_image
        md = self.old_disasm if side == "old" else self.new_disasm
        data = im[4](start, size)
        instructions = list(md.disasm(data, start))
        if size % 4 or len(instructions) != size // 4 or any(ins.size != 4 for ins in instructions):
            raise ValueError("{} body at {} is not a complete AArch64 instruction sequence".format(side, hex(start)))
        return data, instructions

    def _register_reads_writes(self, ins: Any) -> Tuple[set, set]:
        reads, writes = ins.regs_access()
        return (
            {canonical_register(ins.reg_name(reg)) for reg in reads},
            {canonical_register(ins.reg_name(reg)) for reg in writes},
        )

    def _is_control_flow(self, ins: Any) -> bool:
        return (ins.group(CS_GRP_CALL) or ins.group(CS_GRP_JUMP) or ins.group(CS_GRP_RET)
                or ins.mnemonic in ("br", "blr", "ret", "eret", "retaa", "retab"))

    def _control_flow_successors(self, side: str, start: int, data: bytes, instructions: List[Any]) -> List[List[int]]:
        successors = [[] for _ in instructions]
        end = start + len(data)
        for index, ins in enumerate(instructions):
            word = struct.unpack_from("<I", data, index * 4)[0]
            branch = decode_direct_branch(word, start + index * 4)
            next_index = index + 1 if index + 1 < len(instructions) else None
            if branch is not None:
                target = branch["target"]
                if start <= target < end and (target - start) % 4 == 0:
                    successors[index].append((target - start) // 4)
                if branch["kind"] == "bl" or branch["kind"] not in ("b",):
                    if next_index is not None:
                        successors[index].append(next_index)
                continue
            if ins.mnemonic in ("br", "ret", "eret", "retaa", "retab"):
                continue
            if ins.mnemonic == "blr" and next_index is not None:
                successors[index].append(next_index)
                continue
            if next_index is not None:
                successors[index].append(next_index)
        return successors

    def _reaching_adrp_definitions(self, side: str, start: int, data: bytes,
                                   instructions: List[Any], register: str) -> List[set]:
        cache_key = (side, start, len(data), register)
        if cache_key in self.reaching_cache:
            return self.reaching_cache[cache_key]
        successors = self._control_flow_successors(side, start, data, instructions)
        predecessors = [[] for _ in instructions]
        for source, targets in enumerate(successors):
            for target in targets:
                predecessors[target].append(source)
        incoming = [set() for _ in instructions]
        outgoing = [set() for _ in instructions]
        for _ in range(max(1, len(instructions) * 2)):
            changed = False
            for index, ins in enumerate(instructions):
                new_in = set()
                for predecessor in predecessors[index]:
                    new_in.update(outgoing[predecessor])
                word = struct.unpack_from("<I", data, index * 4)[0]
                if is_adrp(word) and encoded_x_register(word & 31) == register:
                    new_out = {index}
                else:
                    _, writes = self._register_reads_writes(ins)
                    call = ins.group(CS_GRP_CALL) or ins.mnemonic == "blr"
                    caller_saved = register[1:].isdigit() and int(register[1:]) <= 18
                    if register in writes or (call and caller_saved):
                        new_out = set()
                    else:
                        new_out = new_in
                if new_in != incoming[index] or new_out != outgoing[index]:
                    incoming[index], outgoing[index] = new_in, new_out
                    changed = True
            if not changed:
                break
        self.reaching_cache[cache_key] = incoming
        return incoming

    def _adrp_producer_at(self, side: str, start: int, data: bytes, instructions: List[Any],
                          consumer: int, register: str) -> Optional[int]:
        definitions = self._reaching_adrp_definitions(side, start, data, instructions, register)
        candidates = definitions[consumer]
        return next(iter(candidates)) if len(candidates) == 1 else None

    def _adrp_add_refs(self, side: str, start: int, data: bytes, instructions: List[Any]) -> Dict[int, Dict[str, Any]]:
        rows = {}
        for index, ins in enumerate(instructions):
            word = struct.unpack_from("<I", data, index * 4)[0]
            if ins.mnemonic != "add" or not is_add_immediate(word):
                continue
            rd, rn = word & 31, (word >> 5) & 31
            if rd == 31 or rn == 31:
                continue
            register = "x{}".format(rn)
            producer = self._adrp_producer_at(side, start, data, instructions, index, register)
            if producer is None:
                continue
            producer_word = struct.unpack_from("<I", data, producer * 4)[0]
            page = adrp_page(producer_word, start + producer * 4)
            target = add_imm_target(word, page)
            destination = "x{}".format(rd)
            consumer = self._reference_consumer(side, instructions, index, destination)
            rows[index] = {
                "kind": "adrp-add",
                "instructionIndex": index,
                "producerIndex": producer,
                "register": register,
                "destination": destination,
                "target": hex(target),
                "rawAddWord": "0x{:08x}".format(word),
                "rawAdrpWord": "0x{:08x}".format(producer_word),
                "consumerUse": consumer,
                "targetData": self._target_data(side, target,
                                                c_string=consumer.get("kind") == "C-string-argument"),
            }
        return rows

    def _load_width(self, ins: Any) -> int:
        if ins.mnemonic in ("ldrsw", "ldursw"):
            return 4
        if ins.mnemonic in ("ldrsb", "ldursb"):
            return 1
        if ins.mnemonic in ("ldrsh", "ldursh"):
            return 2
        if not ins.operands:
            return 8
        first = ins.operands[0]
        if first.type != arm64_const.ARM64_OP_REG:
            return 8
        name = ins.reg_name(first.reg)
        return {"b": 1, "h": 2, "s": 4, "w": 4, "d": 8, "x": 8, "q": 16}.get(name.rstrip("0123456789"), 8)

    def _address_register(self, ins: Any) -> Optional[Tuple[str, int]]:
        for operand in ins.operands:
            if operand.type == arm64_const.ARM64_OP_MEM:
                base = canonical_register(ins.reg_name(operand.mem.base))
                index = canonical_register(ins.reg_name(operand.mem.index)) if operand.mem.index else ""
                if base in ("sp", "zr") or index:
                    return None
                return base, int(operand.mem.disp)
        return None

    def _adrp_load_refs(self, side: str, start: int, data: bytes, instructions: List[Any]) -> Dict[int, Dict[str, Any]]:
        im = self.old_image if side == "old" else self.new_image
        rows = {}
        for index, ins in enumerate(instructions):
            if not (ins.mnemonic.startswith("ldr") or ins.mnemonic.startswith("ldur")):
                continue
            address_operand = self._address_register(ins)
            if not address_operand:
                continue
            register, displacement = address_operand
            producer = self._adrp_producer_at(side, start, data, instructions, index, register)
            if producer is None:
                continue
            producer_word = struct.unpack_from("<I", data, producer * 4)[0]
            page = adrp_page(producer_word, start + producer * 4)
            target = page + displacement
            rows[index] = {
                "kind": "adrp-load",
                "instructionIndex": index,
                "producerIndex": producer,
                "register": register,
                "target": hex(target),
                "mnemonic": ins.mnemonic,
                "rawWord": "0x{:08x}".format(struct.unpack_from("<I", data, index * 4)[0]),
                "gotReference": next((list(item) for i, item in got_references(im, start, data) if i == index), None),
                "targetData": self._target_data(side, target, self._load_width(ins)),
            }
        return rows

    def _literal_refs(self, side: str, start: int, data: bytes, instructions: List[Any]) -> Dict[int, Dict[str, Any]]:
        rows = {}
        for index, ins in enumerate(instructions):
            word = struct.unpack_from("<I", data, index * 4)[0]
            if not is_literal_load(word):
                continue
            target = literal_target(word, start + index * 4)
            rows[index] = {
                "kind": "literal-load",
                "instructionIndex": index,
                "target": hex(target),
                "mnemonic": ins.mnemonic,
                "rawWord": "0x{:08x}".format(word),
                "targetData": self._target_data(side, target, self._load_width(ins)),
            }
        return rows

    def _string_refs(self, side: str, start: int, data: bytes) -> Dict[int, bytes]:
        im = self.old_image if side == "old" else self.new_image
        return dict(code_with_strings(im, start, data))

    def _call_target_label(self, side: str, target: int) -> Dict[str, Any]:
        im = self.old_image if side == "old" else self.new_image
        symbols = self.old_symbols if side == "old" else self.new_symbols
        try:
            name = imported(im, target)
        except (StopIteration, ValueError):
            name = None
        if name is not None:
            return {"kind": "import", "name": name}
        symbol = self._symbol_at(symbols, target)
        if symbol is not None:
            return {"kind": "symbol", "name": symbol["name"], "offset": target - symbol["value"]}
        return {"kind": "unresolved", "address": hex(target)}

    def _reference_consumer(self, side: str, instructions: List[Any],
                            index: int, destination: str) -> Dict[str, Any]:
        for call_index in range(index + 1, min(len(instructions), index + 33)):
            ins = instructions[call_index]
            branch = decode_direct_branch(struct.unpack("<I", ins.bytes)[0], ins.address)
            if branch is not None and branch["kind"] == "bl":
                target = self._call_target_label(side, branch["target"])
                argument_index = int(destination[1:]) if destination.startswith("x") and destination[1:].isdigit() else None
                kind, length_register = "unknown-call-argument", None
                if target.get("kind") == "import" and target.get("name") in {
                    "strlen", "strcmp", "strcoll", "strcasecmp", "strchr", "strrchr", "strstr",
                    "strspn", "strcspn",
                } and argument_index is not None and argument_index < 2:
                    kind = "C-string-argument"
                elif target.get("kind") == "import" and target.get("name") in ("memcmp", "memchr"):
                    kind, length_register = "bounded-memory-argument", "x2"
                return {"kind": kind, "callInstructionIndex": call_index,
                        "callAddress": hex(ins.address), "callTarget": target,
                        "pointerRegister": destination, "argumentIndex": argument_index,
                        "lengthRegister": length_register,
                        "lengthKnownAtAuditTime": False if length_register else None}
            if self._is_control_flow(ins):
                return {"kind": "no-straight-line-call-before-control-flow", "pointerRegister": destination,
                        "stoppedAt": {"instructionIndex": call_index, "address": hex(ins.address),
                                      "mnemonic": ins.mnemonic, "operands": ins.op_str}}
            _, writes = self._register_reads_writes(ins)
            if destination in writes:
                return {"kind": "pointer-register-clobbered-before-call", "pointerRegister": destination,
                        "clobberedAt": {"instructionIndex": call_index, "address": hex(ins.address),
                                         "mnemonic": ins.mnemonic, "operands": ins.op_str}}
        return {"kind": "no-nearby-call-consumer", "pointerRegister": destination}

    def _got_refs(self, side: str, start: int, data: bytes) -> Dict[int, Tuple[int, str, int]]:
        im = self.old_image if side == "old" else self.new_image
        return dict(got_references(im, start, data))

    def _instruction_view(self, ins: Any, word: int, index: int) -> Dict[str, Any]:
        return {"instructionIndex": index, "address": hex(ins.address), "bytes": ins.bytes.hex(),
                "word": "0x{:08x}".format(word), "mnemonic": ins.mnemonic, "operands": ins.op_str}

    def _symbol_at(self, rows: List[Dict[str, Any]], address: int) -> Optional[Dict[str, Any]]:
        matches = [row for row in rows if row["value"] <= address < row["value"] + row["size"]]
        if not matches:
            return None
        return min(matches, key=lambda row: (row["size"], row["source"] != "dynsym", row["name"]))

    def _fde_cover(self, fdes: Dict[int, int], address: int) -> Optional[Tuple[int, int]]:
        matches = [(start, size) for start, size in fdes.items() if start <= address < start + size]
        if not matches:
            return None
        matches.sort(key=lambda row: row[1])
        if len(matches) > 1 and matches[0][1] == matches[1][1]:
            return None
        return matches[0]

    def _resolve_external_target(self, old_target: int, new_target: int) -> Dict[str, Any]:
        old_import = imported(self.old_image, old_target)
        new_import = imported(self.new_image, new_target)
        if old_import is not None or new_import is not None:
            return {"method": "imported-symbol", "old": old_import, "new": new_import,
                    "equal": old_import is not None and old_import == new_import}
        old_symbol = self._symbol_at(self.old_symbols, old_target)
        new_symbol = self._symbol_at(self.new_symbols, new_target)
        if old_symbol is not None or new_symbol is not None:
            old_offset = old_target - old_symbol["value"] if old_symbol else None
            new_offset = new_target - new_symbol["value"] if new_symbol else None
            equal = (old_symbol is not None and new_symbol is not None
                     and old_symbol["name"] == new_symbol["name"] and old_offset == new_offset)
            if equal:
                return {"method": "dynsym-or-mini-symbol-name+offset", "old": old_symbol, "new": new_symbol,
                        "oldOffset": old_offset, "newOffset": new_offset, "equal": True}
        old_fde = self._fde_cover(self.old_fdes, old_target)
        new_fde = self._fde_cover(self.new_fdes, new_target)
        if old_fde and new_fde and old_target - old_fde[0] == new_target - new_fde[0]:
            old_start, old_size = old_fde
            new_start, new_size = new_fde
            if old_size == new_size:
                body = self._compare_fde(old_start, new_start, "direct-branch-target")
                return {"method": "exact-mapped-FDE-fullbody", "oldFDE": {"start": hex(old_start), "size": old_size},
                        "newFDE": {"start": hex(new_start), "size": new_size}, "targetOffset": old_target - old_start,
                        "bodyStatus": body["status"], "equal": body["passed"]}
        return {"method": "unresolved", "oldImport": old_import, "newImport": new_import,
                "oldSymbol": old_symbol, "newSymbol": new_symbol,
                "oldFDE": {"start": hex(old_fde[0]), "size": old_fde[1]} if old_fde else None,
                "newFDE": {"start": hex(new_fde[0]), "size": new_fde[1]} if new_fde else None,
                "equal": False}

    def _branch_edges(self, old_start: int, new_start: int, old_size: int, new_size: int,
                      old_data: bytes, new_data: bytes, old_ins: List[Any], new_ins: List[Any]) -> List[Dict[str, Any]]:
        rows = []
        count = max(len(old_ins), len(new_ins))
        for index in range(count):
            if index >= len(old_ins) or index >= len(new_ins):
                continue
            old_word = struct.unpack_from("<I", old_data, index * 4)[0]
            new_word = struct.unpack_from("<I", new_data, index * 4)[0]
            old_branch = decode_direct_branch(old_word, old_start + index * 4)
            new_branch = decode_direct_branch(new_word, new_start + index * 4)
            if old_branch is None and new_branch is None:
                continue
            opcode_equal = normalized(struct.pack("<I", old_word))[0] == normalized(struct.pack("<I", new_word))[0]
            row: Dict[str, Any] = {"instructionIndex": index,
                                   "oldInstruction": self._instruction_view(old_ins[index], old_word, index),
                                   "newInstruction": self._instruction_view(new_ins[index], new_word, index),
                                   "oldBranch": old_branch, "newBranch": new_branch,
                                   "branchOpcodeAndRegisterFieldsEqual": opcode_equal}
            if old_branch is None or new_branch is None or old_branch["kind"] != new_branch["kind"] or not opcode_equal:
                row.update({"status": "unresolved", "reason": "direct-branch-opcode-or-unmasked-fields-changed"})
            else:
                old_target, new_target = old_branch["target"], new_branch["target"]
                old_local = old_start <= old_target < old_start + old_size
                new_local = new_start <= new_target < new_start + new_size
                if old_local or new_local:
                    equal = old_local and new_local and old_target - old_start == new_target - new_start
                    row.update({"status": "same-relative-local-edge" if equal else "unresolved",
                                "oldLocal": old_local, "newLocal": new_local,
                                "oldRelativeTarget": old_target - old_start if old_local else None,
                                "newRelativeTarget": new_target - new_start if new_local else None,
                                "equal": equal})
                else:
                    resolved = self._resolve_external_target(old_target, new_target)
                    row.update({"status": "resolved-external-edge" if resolved["equal"] else "unresolved",
                                "targetResolution": resolved, "equal": resolved["equal"]})
            rows.append(row)
        return rows

    def _compare_ref_maps(self, label: str, old_refs: Dict[int, Dict[str, Any]], new_refs: Dict[int, Dict[str, Any]],
                          mask: Optional[int] = None) -> Tuple[List[Dict[str, Any]], Dict[int, List[Dict[str, Any]]]]:
        rows, masks = [], defaultdict(list)
        for index in sorted(old_refs.keys() | new_refs.keys()):
            old, new = old_refs.get(index), new_refs.get(index)
            old_target = old.get("targetData") if old else None
            new_target = new.get("targetData") if new else None
            signature_equal = bool(old_target and new_target and old_target.get("resolved") and new_target.get("resolved")
                                   and old_target.get("signature") == new_target.get("signature"))
            identical_image_same_target = bool(old_target and new_target
                                               and self.old_bytes == self.new_bytes
                                               and old_target.get("address") == new_target.get("address"))
            zero_fill = bool(old_target and new_target and old_target.get("kind") == "zero-fill-location"
                             and new_target.get("kind") == "zero-fill-location")
            safe_data_equal = bool(signature_equal and old_target.get("comparisonSafe")
                                   and new_target.get("comparisonSafe")) or identical_image_same_target
            location_equal = bool(signature_equal and zero_fill)
            prefix_only = bool(old_target and new_target and
                               (old_target.get("boundedPrefixOnly") or new_target.get("boundedPrefixOnly")))
            structure_equal = bool(old and new and old.get("kind") == new.get("kind")
                                   and old.get("instructionIndex") == new.get("instructionIndex")
                                   and old.get("producerIndex") == new.get("producerIndex")
                                   and old.get("register") == new.get("register"))
            if label.startswith("ADRP+ADD"):
                structure_equal = structure_equal and old.get("destination") == new.get("destination")
            if label == "adrp-load":
                old_got, new_got = old.get("gotReference"), new.get("gotReference")
                got_equal = old_got is None and new_got is None or old_got == new_got
                structure_equal = structure_equal and old.get("mnemonic") == new.get("mnemonic") and got_equal
            equal = bool(old and new and structure_equal and safe_data_equal)
            location_match = bool(old and new and structure_equal and location_equal)
            status = ("resolved-equal" if equal else
                      "same-zero-fill-location-dynamic-contents-unknown" if location_match else
                      "bounded-prefix-only-unresolved" if prefix_only else "unresolved")
            row = {"kind": label, "instructionIndex": index, "status": status,
                   "old": old, "new": new, "structureEqual": structure_equal,
                   "targetDataEqual": True if equal else (None if zero_fill else False),
                   "identicalImageSameTarget": identical_image_same_target,
                   "targetLocationEqual": location_match,
                   "dynamicContentsUnknown": bool(location_match or (old_target and old_target.get("dynamicContentsUnknown"))
                                                   or (new_target and new_target.get("dynamicContentsUnknown")))}
            rows.append(row)
            if (equal or location_match) and mask is not None:
                masks[index].append({"kind": label, "mask": "0x{:08x}".format(mask)})
        return rows, masks

    def _simple_refs(self, label: str, old_refs: Dict[int, Any], new_refs: Dict[int, Any],
                     mask: Optional[int]) -> Tuple[List[Dict[str, Any]], Dict[int, List[Dict[str, Any]]]]:
        rows, masks = [], defaultdict(list)
        for index in sorted(old_refs.keys() | new_refs.keys()):
            old, new = old_refs.get(index), new_refs.get(index)
            if isinstance(old, bytes):
                old_json = {"hex": old.hex(), "text": old.decode("utf-8", "replace")}
            else:
                old_json = list(old) if isinstance(old, tuple) else old
            if isinstance(new, bytes):
                new_json = {"hex": new.hex(), "text": new.decode("utf-8", "replace")}
            else:
                new_json = list(new) if isinstance(new, tuple) else new
            equal = old is not None and old == new
            rows.append({"kind": label, "instructionIndex": index,
                         "status": "resolved-equal" if equal else "unresolved",
                         "old": old_json, "new": new_json})
            if equal and mask is not None:
                masks[index].append({"kind": label, "mask": "0x{:08x}".format(mask)})
        return rows, masks

    def _adrp_unhandled(self, side: str, start: int, data: bytes, instructions: List[Any],
                        handled_producers: set, handled_consumers: set) -> List[Dict[str, Any]]:
        rows = []
        for index, ins in enumerate(instructions):
            word = struct.unpack_from("<I", data, index * 4)[0]
            if not is_adrp(word) or index in handled_producers:
                continue
            rd = encoded_x_register(word & 31)
            if rd in ("sp", "zr"):
                continue
            reads_register = False
            for consumer in range(index + 1, len(instructions)):
                candidate = instructions[consumer]
                if self._is_control_flow(candidate):
                    break
                reads, writes = self._register_reads_writes(candidate)
                if rd in reads:
                    reads_register = True
                    if consumer not in handled_consumers:
                        rows.append({"side": side, "producerIndex": index, "consumerIndex": consumer,
                                     "status": "unresolved-ADRP-consumer",
                                     "producer": self._instruction_view(ins, word, index),
                                     "consumer": self._instruction_view(candidate,
                                         struct.unpack_from("<I", data, consumer * 4)[0], consumer),
                                     "reason": "consumer is not a verified string/GOT/literal address reference"})
                if rd in writes:
                    break
            if not reads_register and index not in handled_producers:
                # A changed ADRP page with no bounded consumer is still visible,
                # but identical dead/address setup is not a semantic difference.
                rows.append({"side": side, "producerIndex": index, "status": "unused-ADRP",
                             "producer": self._instruction_view(ins, word, index)})
        return rows

    def _memory_uses_of_adrp(self, side: str, start: int, data: bytes, instructions: List[Any],
                             producer: int, register: str) -> List[Dict[str, Any]]:
        definitions = self._reaching_adrp_definitions(side, start, data, instructions, register)
        producer_word = struct.unpack_from("<I", data, producer * 4)[0]
        page = adrp_page(producer_word, start + producer * 4)
        rows = []
        for index, ins in enumerate(instructions):
            address = self._address_register(ins)
            if not address or address[0] != register or definitions[index] != {producer}:
                continue
            word = struct.unpack_from("<I", data, index * 4)[0]
            rows.append({"instructionIndex": index, "address": hex(start + index * 4),
                         "mnemonic": ins.mnemonic, "operands": ins.op_str,
                         "access": "write" if ins.mnemonic.startswith(("str", "stur")) else "read",
                         "target": hex(page + address[1]), "word": "0x{:08x}".format(word)})
        return rows

    def _compare_body(self, old_start: int, new_start: int, size: int, label: str) -> Dict[str, Any]:
        old_data, old_ins = self._instructions("old", old_start, size)
        new_data, new_ins = self._instructions("new", new_start, size)
        count = size // 4
        old_norm, new_norm = normalized(old_data), normalized(new_data)
        if len(old_norm) != count or len(new_norm) != count:
            raise ValueError("normalizer instruction count differs from body size")

        old_strings, new_strings = self._string_refs("old", old_start, old_data), self._string_refs("new", new_start, new_data)
        old_got, new_got = self._got_refs("old", old_start, old_data), self._got_refs("new", new_start, new_data)
        old_add = self._adrp_add_refs("old", old_start, old_data, old_ins)
        new_add = self._adrp_add_refs("new", new_start, new_data, new_ins)
        old_load = self._adrp_load_refs("old", old_start, old_data, old_ins)
        new_load = self._adrp_load_refs("new", new_start, new_data, new_ins)
        old_literal = self._literal_refs("old", old_start, old_data, old_ins)
        new_literal = self._literal_refs("new", new_start, new_data, new_ins)

        string_rows, _ = self._simple_refs("adjacent-ADRP-ADD-string", old_strings, new_strings, None)
        got_rows, got_masks = self._simple_refs("GOT-reference", old_got, new_got, IMM12_MASK)
        add_rows, add_masks = self._compare_ref_maps("ADRP+ADD-bounded-data", old_add, new_add, IMM12_MASK)
        load_rows, load_masks = self._compare_ref_maps("ADRP+load-bounded-data", old_load, new_load, IMM12_MASK)
        literal_rows, literal_masks = self._compare_ref_maps("PC-relative-literal-load", old_literal, new_literal, None)

        masks: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        for group in (got_masks, add_masks, load_masks, literal_masks):
            for index, entries in group.items():
                masks[index].extend(entries)
        post_old, post_new = list(old_norm), list(new_norm)
        for index, entries in masks.items():
            mask = 0
            for entry in entries:
                mask |= int(entry["mask"], 16)
            post_old[index] &= ~mask
            post_new[index] &= ~mask

        residual = []
        raw_differences = []
        for index in range(count):
            old_word = struct.unpack_from("<I", old_data, index * 4)[0]
            new_word = struct.unpack_from("<I", new_data, index * 4)[0]
            if old_word != new_word:
                raw_differences.append({
                    "instructionIndex": index,
                    "old": self._instruction_view(old_ins[index], old_word, index),
                    "new": self._instruction_view(new_ins[index], new_word, index),
                    "oldNormalized": "0x{:08x}".format(old_norm[index]),
                    "newNormalized": "0x{:08x}".format(new_norm[index]),
                    "oldAfterVerifiedReferences": "0x{:08x}".format(post_old[index]),
                    "newAfterVerifiedReferences": "0x{:08x}".format(post_new[index]),
                    "verifiedReferenceMasks": masks.get(index, []),
                })
            if post_old[index] != post_new[index]:
                residual.append({
                    "instructionIndex": index,
                    "old": self._instruction_view(old_ins[index], old_word, index),
                    "new": self._instruction_view(new_ins[index], new_word, index),
                    "oldNormalizedAfterReferences": "0x{:08x}".format(post_old[index]),
                    "newNormalizedAfterReferences": "0x{:08x}".format(post_new[index]),
                    "registerImmediateDifferencePreserved": True,
                })

        branch_edges = self._branch_edges(old_start, new_start, size, size, old_data, new_data, old_ins, new_ins)
        handled_old_producers = {row["producerIndex"] for row in list(old_add.values()) + list(old_load.values())}
        handled_new_producers = {row["producerIndex"] for row in list(new_add.values()) + list(new_load.values())}
        handled_old_consumers = set(old_add) | set(old_load)
        handled_new_consumers = set(new_add) | set(new_load)
        adrp_unhandled = (
            self._adrp_unhandled("old", old_start, old_data, old_ins, handled_old_producers, handled_old_consumers)
            + self._adrp_unhandled("new", new_start, new_data, new_ins, handled_new_producers, handled_new_consumers)
        )
        references = string_rows + got_rows + add_rows + load_rows + literal_rows
        accepted_ref_statuses = {"resolved-equal", "same-zero-fill-location-dynamic-contents-unknown"}
        unresolved_refs = [row for row in references if row["status"] not in accepted_ref_statuses]
        unresolved_edges = [row for row in branch_edges if row["status"] == "unresolved"]
        # A helper can recognize an adjacent string/GOT reference even when the
        # richer bounded address analysis cannot. Keep it visible as unresolved.
        unresolved = []
        unresolved.extend({"category": "instruction-residual", **row} for row in residual)
        unresolved.extend({"category": "reference", **row} for row in unresolved_refs)
        unresolved.extend({"category": "branch-edge", **row} for row in unresolved_edges)
        unresolved.extend({"category": "unhandled-ADRP", **row} for row in adrp_unhandled
                          if row["status"] != "unused-ADRP")
        context_windows = []
        for index in sorted({row["instructionIndex"] for row in residual}):
            left = max(0, index - 10)
            right = min(count, left + 20)
            left = max(0, right - 20)
            rows = []
            for instruction_index in range(left, right):
                old_word = struct.unpack_from("<I", old_data, instruction_index * 4)[0]
                new_word = struct.unpack_from("<I", new_data, instruction_index * 4)[0]
                rows.append({"instructionIndex": instruction_index,
                             "old": self._instruction_view(old_ins[instruction_index], old_word, instruction_index),
                             "new": self._instruction_view(new_ins[instruction_index], new_word, instruction_index),
                             "rawEqual": old_word == new_word})
            context_windows.append({"centerInstructionIndex": index, "instructionCount": len(rows),
                                    "old": hex(old_start + left * 4), "new": hex(new_start + left * 4),
                                    "instructions": rows})
        zero_fill_uses = []
        for ref_group, side, start, data, instructions in (
            (old_load, "old", old_start, old_data, old_ins),
            (new_load, "new", new_start, new_data, new_ins),
        ):
            for item in ref_group.values():
                target_data = item.get("targetData") or {}
                if target_data.get("kind") != "zero-fill-location":
                    continue
                producer = item["producerIndex"]
                register = item["register"]
                zero_fill_uses.append({"side": side, "target": item["target"],
                                       "sectionOffset": target_data["sectionOffset"],
                                       "producerIndex": producer, "register": register,
                                       "accessesInComparedFunction": self._memory_uses_of_adrp(
                                           side, start, data, instructions, producer, register)})
        return {
            "label": label,
            "oldStart": hex(old_start), "newStart": hex(new_start),
            "sizeBytes": size, "oldInstructionCount": len(old_ins), "newInstructionCount": len(new_ins),
            "normalizedDifferenceCountBeforeReferenceResolution": sum(a != b for a, b in zip(old_norm, new_norm)),
            "normalizedResidualDifferenceCountAfterReferenceResolution": len(residual),
            "rawInstructionDifferenceCount": len(raw_differences),
            "branchEdgeCount": len(branch_edges),
            "branchEdgesResolved": len(branch_edges) - len(unresolved_edges),
            "referenceCounts": {
                "adjacentStrings": len(string_rows), "GOT": len(got_rows),
                "adrpAdd": len(add_rows), "adrpLoads": len(load_rows), "literalLoads": len(literal_rows),
            },
            "resolvedReferenceCount": sum(row["status"] in accepted_ref_statuses for row in references),
            "unresolvedDifferenceCount": len(unresolved),
            "registerAndImmediateFieldsEqualAfterVerifiedReferences": not residual and not unresolved_edges
                and not unresolved_refs and not any(row["status"] != "unused-ADRP" for row in adrp_unhandled),
            "references": references,
            "contextWindowsAroundResiduals": context_windows,
            "zeroFillAddressUseContexts": zero_fill_uses,
            "adrpUnmatchedOrUnused": adrp_unhandled,
            "branchEdges": branch_edges,
            "rawInstructionDifferences": raw_differences,
            "normalizedResidualDifferences": residual,
            "unresolvedDifferences": unresolved,
        }

    def _compare_fde(self, old_start: int, new_start: int, reason: str) -> Dict[str, Any]:
        key = (old_start, new_start)
        if key in self.fde_results:
            return self.fde_results[key]
        if key in self.fde_in_progress:
            return {"status": "recursive-pair-in-progress", "passed": True, "reason": "cycle edge to body under full comparison"}
        if len(self.fde_results) + len(self.fde_in_progress) >= self.max_fde_checks:
            return {"status": "FDE-check-limit", "passed": False, "reason": "maximum exact mapped FDE checks reached"}
        old_size, new_size = self.old_fdes.get(old_start), self.new_fdes.get(new_start)
        if old_size is None or new_size is None:
            return {"status": "no-exact-FDE-entry", "passed": False,
                    "oldStart": hex(old_start), "newStart": hex(new_start), "oldSize": old_size, "newSize": new_size}
        if old_size != new_size:
            return {"status": "FDE-size-mismatch", "passed": False,
                    "oldStart": hex(old_start), "newStart": hex(new_start), "oldSize": old_size, "newSize": new_size}
        self.fde_in_progress.add(key)
        try:
            result = self._compare_body(old_start, new_start, old_size, reason)
            result["passed"] = result["unresolvedDifferenceCount"] == 0
            result["status"] = "fullbody-static-match" if result["passed"] else "fullbody-unresolved-differences"
            self.fde_results[key] = result
            return result
        finally:
            self.fde_in_progress.discard(key)

    def compare_root(self, label: str, old_start: int, new_start: int, expected_size: int) -> Dict[str, Any]:
        old_size, new_size = self.old_fdes.get(old_start), self.new_fdes.get(new_start)
        if old_size != expected_size or new_size != expected_size:
            raise ValueError("{} FDE size does not match engine-audit.json: old={} new={} receipt={}".format(
                label, old_size, new_size, expected_size))
        return self._compare_fde(old_start, new_start, label)


def self_check(old_path: Path, audit: Dict[str, Any]) -> Dict[str, Any]:
    row = next(item for item in audit["directHooks"] if item["label"] == "MiaNode::init")
    address, size = int(row["oldFunction"], 16), int(row["functionSize"])
    checker = BodyAuditor(old_path, old_path)
    result = checker.compare_root("self-check MiaNode::init old vs itself", address, address, size)
    if not result["passed"]:
        raise AssertionError("identical-input self-check found unresolved differences")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-json", type=Path, default=AUDIT_JSON)
    parser.add_argument("--old-engine", type=Path, default=OLD_PATH)
    parser.add_argument("--new-engine", type=Path, default=NEW_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        receipt_path = args.audit_json.resolve(strict=True)
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        old_path, new_path = args.old_engine.resolve(strict=True), args.new_engine.resolve(strict=True)
        old_hash, new_hash = digest(old_path.read_bytes()), digest(new_path.read_bytes())
        if old_hash != receipt["oldEngine"]["sha256"] or new_hash != receipt["newEngine"]["sha256"]:
            raise ValueError("engine input hashes differ from engine-audit.json")
        if args.self_test:
            checked = self_check(old_path, receipt)
            print("self-check: identical MiaNode::init body passed ({} instructions)".format(checked["oldInstructionCount"]))
            return 0

        checker = BodyAuditor(old_path, new_path)
        bodies = []
        for label in FUNCTION_LABELS:
            entry = next(item for item in receipt["directHooks"] if item["label"] == label)
            body = checker.compare_root(label, int(entry["oldFunction"], 16),
                                        int(entry["newFunction"], 16), int(entry["functionSize"]))
            body["hookAddressOld"] = entry["old"]
            body["hookAddressNew"] = entry["new"]
            body["entrySymbol"] = entry["symbol"]
            bodies.append(body)

        fde_checks = list(checker.fde_results.values())
        branch_rows = [edge for body in bodies for edge in body["branchEdges"]]
        all_unresolved = [item for body in bodies for item in body["unresolvedDifferences"]]
        report = {
            "schemaVersion": 1,
            "scope": "offline static instruction/data-reference comparison; no runtime equivalence claim",
            "inputs": {
                "engineAuditJson": str(receipt_path),
                "engineAuditSha256": digest(receipt_path.read_bytes()),
                "oldEngine": {"path": str(old_path), "sha256": old_hash, "buildId": checker.old_image[1]},
                "newEngine": {"path": str(new_path), "sha256": new_hash, "buildId": checker.new_image[1]},
            },
            "method": {
                "instructionPairing": "full FDE body by relative instruction index; AArch64 little-endian words",
                "baseNormalization": "existing audit_series_engine.normalized plus existing code_with_strings/got_references/imported helpers",
                "addressReferences": "ADRP+ADD and ADRP+load pairs require unclobbered base/no intervening control flow; resolved targets compared as bounded strings/literal bytes and relocation signatures",
                "externalDirectEdges": "same imported symbol, same dynsym/mini-symbol name+offset, or recursive exact mapped FDE fullbody comparison",
                "unmaskedFields": "registers, receiver/argument registers, stack/object offsets, constants, opcode and all non-reference immediate bits",
            },
            "functions": bodies,
            "mappedFDEFullbodyChecks": fde_checks,
            "aggregate": {
                "rootFunctionCount": len(bodies),
                "rootFDEBytes": sum(body["sizeBytes"] for body in bodies),
                "rootInstructions": sum(body["oldInstructionCount"] for body in bodies),
                "directBranchEdges": len(branch_rows),
                "resolvedDirectBranchEdges": sum(edge["status"] != "unresolved" for edge in branch_rows),
                "rootRawInstructionDifferences": sum(body["rawInstructionDifferenceCount"] for body in bodies),
                "rootNormalizedResidualDifferences": sum(body["normalizedResidualDifferenceCountAfterReferenceResolution"] for body in bodies),
                "rootUnresolvedDifferences": len(all_unresolved),
                "exactMappedFDEChecks": len(fde_checks),
                "failedMappedFDEChecks": sum(not item.get("passed", False) for item in fde_checks),
                "runtimeTested": False,
            },
        }
        output = args.output.resolve(strict=False)
        protected = [old_path, new_path, receipt_path,
                     ROOT / ".codex/tasks/current.md",
                     ROOT / "work/history306-20261025/candidate307/module"]
        if any(output == path or (path.is_dir() and path.resolve() in output.parents) for path in protected):
            raise ValueError("refusing to write output under a protected source tree")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, StopIteration, ELFError) as exc:
        print("audit_engine_bodies: {}".format(exc), file=sys.stderr)
        return 2
    for body in bodies:
        print("{}: {} bytes / {} instructions; normalized residuals={} refs={} branches={} unresolved={}".format(
            body["label"], body["sizeBytes"], body["oldInstructionCount"],
            body["normalizedResidualDifferenceCountAfterReferenceResolution"],
            body["resolvedReferenceCount"], body["branchEdgesResolved"], body["unresolvedDifferenceCount"]))
    print("exact mapped FDE checks: {}; failed: {}".format(
        report["aggregate"]["exactMappedFDEChecks"], report["aggregate"]["failedMappedFDEChecks"]))
    print("JSON: {}".format(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
