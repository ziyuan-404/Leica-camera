#!/usr/bin/env python3
"""Build an isolated, one-contract PM mode-2 CFA policy overlay from frozen 303."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
FROZEN = ROOT / "work/pmfix303-20261025/candidate303/module/profiles/popsicle-os4050"
OUT = ROOT / "work/color304-20261025/pm-policy-overlay"
JS_REL = Path("profiles/popsicle-os4050/scripts/raw-cfa.js")
COVERAGE_REL = Path("profiles/popsicle-os4050/cfa-coverage.json")
TEST_REL = Path("tests/check_pm304_contract.js")

INPUT_HASHES = {
    "scripts/raw-cfa.js": "ab9c31dc1dea6f2da20376c81f34999acfcda4c0847057ac4cfa4e38b3a57e63",
    "cfa-coverage.json": "3e67ab6917e74c7c774c5e4e363ac2deba63744ae96ef658b4b48b2b7a6e41be",
    "profile.json": "0b9a9e913c317448625d529ad44061a8b48a2f00294769d98eeb802121f9cad2",
}
ORIGINAL_CONTRACTS = [
    {"sensorType": 3, "sensorMode": 0, "rawType": 2, "width": 4096, "height": 3072, "savedOutputBayer": 2, "transform": "identity"},
    {"sensorType": 1, "sensorMode": 0, "rawType": 0, "width": 4096, "height": 3072, "savedOutputBayer": 2, "transform": "phase-shift"},
    {"sensorType": 2, "sensorMode": 0, "rawType": 0, "width": 4096, "height": 3072, "savedOutputBayer": 1, "transform": "phase-shift-x"},
]
NEW_CONTRACT = {
    "sensorType": 1,
    "sensorMode": 2,
    "rawType": 0,
    "width": 4096,
    "height": 3072,
    "savedOutputBayer": 2,
    "transform": "phase-shift",
}

NODE_TEST = r'''#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const jsPath = path.join(root, 'profiles/popsicle-os4050/scripts/raw-cfa.js');
const coveragePath = path.join(root, 'profiles/popsicle-os4050/cfa-coverage.json');
const source = fs.readFileSync(jsPath, 'utf8');
const match = source.match(/^const savedOutputContracts=(\[[^;]+\]);$/m);
assert.ok(match, 'savedOutputContracts literal exists');
const contracts = JSON.parse(match[1]);
const original = [
  {sensorType:3,sensorMode:0,rawType:2,width:4096,height:3072,savedOutputBayer:2,transform:'identity'},
  {sensorType:1,sensorMode:0,rawType:0,width:4096,height:3072,savedOutputBayer:2,transform:'phase-shift'},
  {sensorType:2,sensorMode:0,rawType:0,width:4096,height:3072,savedOutputBayer:1,transform:'phase-shift-x'},
];
const added = {sensorType:1,sensorMode:2,rawType:0,width:4096,height:3072,savedOutputBayer:2,transform:'phase-shift'};
assert.equal(contracts.length, 4);
assert.equal(JSON.stringify(contracts.slice(0, 3)), JSON.stringify(original), 'the three existing contracts are byte-for-byte equivalent as data');
assert.equal(JSON.stringify(contracts[3]), JSON.stringify(added), 'the added contract is exact');

const context = vm.createContext({});
vm.runInContext(`const savedOutputContracts=${match[1]}; globalThis.select=p=>savedOutputContracts.find(r=>r.sensorType===p.sensorType&&r.sensorMode===p.sensorMode&&r.rawType===p.rawType&&r.width===p.width&&r.height===p.height);`, context);
const select = context.select;
assert.equal(JSON.stringify(select({sensorType:1,sensorMode:2,rawType:0,width:4096,height:3072})), JSON.stringify(added));
for (const p of [
  {sensorType:1,sensorMode:1,rawType:0,width:4096,height:3072},
  {sensorType:1,sensorMode:2,rawType:1,width:4096,height:3072},
  {sensorType:1,sensorMode:2,rawType:0,width:4000,height:3072},
  {sensorType:1,sensorMode:2,rawType:0,width:4096,height:3000},
]) assert.equal(select(p), undefined, `refused ${JSON.stringify(p)}`);

const coverage = JSON.parse(fs.readFileSync(coveragePath, 'utf8'));
assert.equal(JSON.stringify(coverage.savedOutputContracts), JSON.stringify(contracts), 'coverage contract list matches runtime table');
assert.equal(coverage.scriptSHA256, crypto.createHash('sha256').update(fs.readFileSync(jsPath)).digest('hex'), 'coverage script hash matches overlay');
assert.equal(coverage.runtimeVerified, false);
assert.equal(coverage.imageVerified, false);
assert.equal(coverage.releaseReady, false);
console.log(JSON.stringify({result:'PASS', exactMode2Hit:true, rejectedBoundaries:4, preservedExistingContracts:3, coverageInSync:true}));
'''


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    source_js = (FROZEN / "scripts/raw-cfa.js").read_bytes()
    source_coverage = (FROZEN / "cfa-coverage.json").read_bytes()
    source_profile = (FROZEN / "profile.json").read_bytes()
    for name, data in (
        ("scripts/raw-cfa.js", source_js),
        ("cfa-coverage.json", source_coverage),
        ("profile.json", source_profile),
    ):
        actual = sha256(data)
        if actual != INPUT_HASHES[name]:
            raise SystemExit(f"Frozen 303 input changed: {name} SHA256 {actual}")

    coverage = json.loads(source_coverage)
    profile = json.loads(source_profile)
    if coverage["scriptSHA256"] != INPUT_HASHES["scripts/raw-cfa.js"]:
        raise SystemExit("Frozen coverage does not bind the frozen CFA script")
    if coverage["device"] != "popsicle" or profile["device"] != "popsicle-os4050":
        raise SystemExit("Unexpected source profile identity")
    if any(profile.get(key) is not False for key in ("deviceTested", "runtimeTested", "runtimeVerified", "imageVerified")):
        raise SystemExit("Frozen source unexpectedly claims PM device/runtime/image validation")

    text = source_js.decode("utf-8")
    match = re.search(r"^const savedOutputContracts=(\[[^;]+\]);$", text, re.M)
    if not match:
        raise SystemExit("Could not find the exact runtime savedOutputContracts declaration")
    js_contracts = json.loads(match.group(1))
    if js_contracts != ORIGINAL_CONTRACTS or coverage["savedOutputContracts"] != ORIGINAL_CONTRACTS:
        raise SystemExit("Frozen runtime/coverage contracts differ from the audited three-contract baseline")
    mode2_rows = [row for row in coverage["rows"] if row.get("role") == "main" and row.get("sensorType") == 1 and row.get("sensorMode") == 2]
    if len(mode2_rows) != 1 or not mode2_rows[0].get("candidateEnabled") or mode2_rows[0].get("runtimeVerified") or mode2_rows[0].get("imageVerified"):
        raise SystemExit("Expected one unverified main mode-2 candidate row in profile coverage")

    if NEW_CONTRACT in js_contracts:
        raise SystemExit("New contract already present in frozen source")
    updated_contracts = js_contracts + [NEW_CONTRACT]
    replacement = "const savedOutputContracts=" + json.dumps(updated_contracts, separators=(",", ":")) + ";"
    updated_js = text[:match.start()] + replacement + text[match.end():]
    if updated_js.replace(replacement, match.group(0), 1) != text:
        raise SystemExit("Unexpected JavaScript changes outside the contract declaration")

    updated_coverage = copy.deepcopy(coverage)
    updated_coverage["savedOutputContracts"].append(NEW_CONTRACT)
    updated_coverage["scriptSHA256"] = sha256(updated_js.encode("utf-8"))
    for key, value in coverage.items():
        if key not in ("savedOutputContracts", "scriptSHA256") and updated_coverage[key] != value:
            raise SystemExit(f"Unexpected coverage change at {key}")

    js_out = OUT / JS_REL
    coverage_out = OUT / COVERAGE_REL
    test_out = OUT / TEST_REL
    js_out.parent.mkdir(parents=True, exist_ok=True)
    js_out.write_text(updated_js, encoding="utf-8")
    write_json(coverage_out, updated_coverage)
    test_out.parent.mkdir(parents=True, exist_ok=True)
    test_out.write_text(NODE_TEST, encoding="utf-8")

    manifest = {
        "candidate": "PM OS4.0.5.0 saved-output CFA policy overlay",
        "status": "isolated_candidate_only_not_merged",
        "source": "frozen303",
        "device": "popsicle-os4050",
        "tuple": NEW_CONTRACT,
        "evidenceBasis": [
            "Original RAW red-sign diagnostic favors RGGB over BGGR",
            "Same-capture PM4050 physicalBayer=0 and explicit saved-output contract skip",
        ],
        "validation": {
            "pmNewShot": False,
            "oemCloudDiagnosticAccepted": False,
            "runtimeVerified": False,
            "imageVerified": False,
        },
        "restrictions": [
            "Only the exact sensorType=1, sensorMode=2, rawType=0, 4096x3072 tuple is added",
            "Native CFA code, runtime guards, static mode mapping, and other profiles are untouched",
            "Frozen 303 input and production source are untouched",
        ],
        "inputsSHA256": INPUT_HASHES,
        "outputsSHA256": {
            str(JS_REL): sha256(js_out.read_bytes()),
            str(COVERAGE_REL): sha256(coverage_out.read_bytes()),
            str(TEST_REL): sha256(test_out.read_bytes()),
        },
        "generatorSHA256": sha256(Path(__file__).read_bytes()),
    }
    write_json(OUT / "manifest.json", manifest)
    print(json.dumps({"result": "prepared", "overlay": str(OUT), "contractCount": len(updated_contracts), "coverageRowAdded": False, "nativeChanged": False, "manifest": str(OUT / "manifest.json")}, indent=2))


if __name__ == "__main__":
    main()
