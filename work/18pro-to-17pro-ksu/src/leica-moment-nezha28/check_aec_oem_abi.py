#!/usr/bin/env python3
"""Verify the OEM ABI mismatch against both original firmware binaries. No writes to phone."""
import json
import struct
from pathlib import Path
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT

BASE = ROOT / "evidence/leica-moment-nezha28/phone-integration"

def main():
    source = elf(BASE / "official-strategy-source/odm/lib64/camera/components/com.xiaomi.stats.aec.so")
    target = elf(BASE / "target-awb-20261008/com.xiaomi.stats.aec.so")
    assert source[1] == "67800205035694d8d125f9fd7e787a7b"
    assert target[1] == "79f5549a5f321654097c187903547003"
    src = [0x140cc + 4*x for x in struct.unpack("<31H", source[4](0x2254, 62))]
    dst = [0x12f24 + 4*x for x in struct.unpack("<28H", target[4](0x1e5e, 56))]
    assert src[7] == 0x1548c and src[8] == 0x15450 and dst[7] == 0x14710
    # Actual source write at the crash PC; target case7 has no array-count loop.
    assert source[4](0x154f4, 4).hex() == "c95200b9"
    assert src[24] == 0x151e0 and dst[23] == 0x13a60
    assert src[25] == 0x14bcc and dst[24] == 0x13e74
    # Source checks real optical zoom before any new MasterLive-only fields.
    assert source[4](0x151f4,4).hex() == '401b40bd'
    assert source[4](0x15200,16).hex() == '15c0201ea1c2221e2020711e04340054'
    assert source[4](0x15284,4).hex() == '442740f9'

    # AISeg raw payload is unchanged: 0x24-byte header, 4800 byte labels,
    # then 4800 float confidences. Source SettingsManager chooses its own map.
    assert source[4](0x14be0, 4).hex() == '93bc8b52'  # extent 0x5de4
    assert source[4](0x14c18, 12).hex() == '14ec49b9865c8252c8920091'
    assert target[4](0x13e7c, 4).hex() == '825c8252'  # confidence offset 0x12e4
    assert target[4](0x13e8c, 4).hex() == '0a910091'  # labels offset 0x24
    assert target[4](0x13eb0, 4).hex() == '0d588252'  # 4800 entries
    result = {
        "sourceBuildId": source[1], "targetBuildId": target[1],
        "sourceOemPointers":31,"targetOemPointers":28,
        "caseEntries": {"source":[hex(x) for x in src],"target":[hex(x) for x in dst]},
        "candidateIndexMap": {str(i): i if i<7 else i+1 for i in range(28)},
        "sourceOnlyIndices": [7,29,30],
        "knownPayloadLayoutDifferences": [{"target":23,"source":24}],
        "rawPayloadVerified": {"target24ToSource25": {"size":0x5de4,"labels":4800,"confidenceOffset":0x12e4,
            "labelConversion":"Original source code and real SettingsManager flag; never rewrite labels."}},
        "mappingReadyForNativeUse":False,
        "reason":"Index mapping alone is insufficient; nested payload layouts and source-only fields need original-code verification."
    }
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
