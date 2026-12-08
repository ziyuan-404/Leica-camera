#!/usr/bin/env python3
"""Prepare fingerprint-isolated OS4020 candidates; device acceptance remains required."""
from prepare_pandora_ota import prepare_ota, E

CORES = {
    'pudding': 'fe5b36c328f61e60dc85c0a258dcfbb933d7f5633e1fab941a0e9d6efa9c8b34',
    'popsicle': '7f8cfccd86f76784218c5c82f41af21f34bfbdf5978e12c223499d82f2ff4c9e',
}


def main():
    for device, core in CORES.items():
        prepare_ota(device, E/'install-20261015'/('os4020-'+device), core)


if __name__ == '__main__':
    main()
