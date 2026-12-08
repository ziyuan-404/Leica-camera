#!/usr/bin/env python3
"""Prepare reviewed OS4.0.4.0 native candidates from verified offline OTA extracts."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from prepare_pandora_ota import prepare_ota
from prepare_series_ota_native import chi_query, prepare as prepare_native


PROJECT = Path(__file__).resolve().parents[2]
WORK = PROJECT.parent / 'os4040-20261017'
PREPARATION = {
    'pudding': {
        'coreSha256': 'f572f77efbe2c912b8b2c5541c47aa013d6cf9befa76a58793caa1b49dc1faf6',
        'chiSha256': '6837add0ba30f1a3ec8c798bac6903034579b5551faa8fa5fa165f9026364002',
        'chiDevice': 'pudding-os4040',
        'profileDecision': 'new pudding fingerprint candidate; profile generation remains a separate reviewed step',
    },
    'popsicle': {
        'coreSha256': '7f8cfccd86f76784218c5c82f41af21f34bfbdf5978e12c223499d82f2ff4c9e',
        'chiSha256': '3f9af28081f961d1f9cbdd365b4e19a3f5798bacbb68bfbcc5c69f5ac45cf076',
        'chiDevice': 'popsicle-os4040',
        'profileDecision': 'reuse frozen226 popsicle-os4020; no new profile is generated',
    },
}
ARTIFACTS = (
    'engine-function-candidates.json',
    'adapted/engine-addresses.json',
    'adapted/engine-call-targets.json',
    'adapted/pruner-relocations.json',
    'adapted/native-contracts.json',
    'adapted/chi-query-table.json',
    'adapted/chi-legend-ei-tags.so',
    'adapted/chi-legend-ei-tags.json',
    'adapted/runtime-candidate.json',
    'adapted/tuning-manifest.json',
)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def properties(path):
    rows = {}
    for line in path.read_text(errors='replace').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            key, value = line.split('=', 1)
            rows[key] = value
    return {key: rows.get(key) for key in (
        'ro.product.build.fingerprint', 'ro.product.build.id',
        'ro.product.build.version.incremental', 'ro.product.build.version.sdk',
        'ro.build.version.security_patch')}


def prepare(device):
    expected = PREPARATION[device]
    bundle = (WORK / 'firmware' / device).resolve()
    odm = bundle / 'odm'
    product = bundle / 'product'
    partition_receipt = WORK / 'receipts' / device / 'partition-verification.json'
    receipt = json.loads(partition_receipt.read_text())
    assert receipt['device'] == device and receipt['allSelectedPartitionExitCodesZero']
    assert receipt['payloadDumperGoDefaultSelectedPartitionVerification'] and receipt['noNoVerifyFlag']
    assert {row['partition'] for row in receipt['partitions']} == {'odm', 'product'}
    core = odm / 'lib64/hw/camera.qcom.core.so'
    chi = odm / 'lib64/hw/com.qti.chi.override.so'
    assert digest(core) == expected['coreSha256'], ('core SHA256', device)
    query = chi_query(chi)
    assert query['sha256'] == expected['chiSha256'], ('CHI SHA256', device)
    assert (odm / 'etc/camera').is_dir() and (odm / 'etc/build.prop').is_file()
    assert (product / 'etc/build.prop').is_file()
    fingerprint = properties(product / 'etc/build.prop')
    assert fingerprint['ro.product.build.version.sdk'] == '37'
    assert device in (fingerprint['ro.product.build.fingerprint'] or '')

    prepare_native(device, bundle)
    port_script = Path(__file__).with_name('port_legend_tags.py')
    subprocess.run([
        sys.executable, str(port_script), '--device', expected['chiDevice'],
        '--bundle', str(bundle), '--expected-sha256', expected['chiSha256'],
    ], check=True)
    prepare_ota(device, bundle, expected['coreSha256'])

    contracts = json.loads((bundle / 'adapted/native-contracts.json').read_text())
    engine = json.loads((bundle / 'adapted/engine-addresses.json').read_text())
    runtime = json.loads((bundle / 'adapted/runtime-candidate.json').read_text())
    assert len(contracts['coreWindows']) == 13
    assert contracts['wrappers']['com.xiaomi.stats.awb.so']['tableRelocationsUnchanged']
    assert contracts['wrappers']['com.xiaomi.stats.aec.so']['tableRelocationsUnchanged']
    assert len(engine['addresses']) == 13
    assert all(row.get('branchTargetsReviewed') for row in engine['addresses'].values() if 'bytes' in row)
    assert runtime['runtimeTested'] is False and runtime['releaseReady'] is False
    artifacts = []
    for relative in ARTIFACTS:
        path = bundle / relative
        assert path.is_file(), ('missing native preparation artifact', relative)
        artifacts.append({'path': relative, 'bytes': path.stat().st_size, 'sha256': digest(path)})
    result = {
        'device': device,
        'firmwareProperties': fingerprint,
        'partitionVerificationReceipt': str(partition_receipt),
        'expectedCoreSha256': expected['coreSha256'],
        'actualCoreSha256': digest(core),
        'expectedChiSha256': expected['chiSha256'],
        'chiQuery': query,
        'profileDecision': expected['profileDecision'],
        'checks': {
            'hiddenFunctionCandidateAudit': 'PASS',
            'normalizedFunctionAndBranchTargetChecks': 'PASS',
            'prunerRelocationAudit': 'PASS',
            'coreWindows': len(contracts['coreWindows']),
            'chiInterfaceTableAndRelocations': 'PASS',
            'adapterAndHalPolicyFullShaChecks': 'PASS',
            'runtimeTested': False,
            'releaseReady': False,
        },
        'artifacts': artifacts,
    }
    output = bundle / 'adapted/native-4040-preparation.json'
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(device, 'OS4.0.4.0 native offline candidate checks passed; runtime untested')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', choices=tuple(PREPARATION), default='pudding')
    args = parser.parse_args()
    prepare(args.device)


if __name__ == '__main__':
    main()
