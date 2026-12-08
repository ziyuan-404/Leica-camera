# Harbo private-config relocation candidate

The live read-only probe confirmed that the exact private HDSR module
(`BuildID 9981c82ca9f85707d462979a94594ce2bb0803f2`, source SHA-256
`f323c95e7ddcf420a27b6ddb13b2651f64176498f0c88990013103f5c82676e4`) contains
`/odm/etc/camera/harbo_sr_config.json` at RVA `0x2b0b99` in an `r--` mapping.
The existing 274 relocation at RVA `0x18a5fc` already reads
`leica_sr_config.json` and remains unchanged.

`make_harbo_relocation_candidate.py` verifies the live probe script SHA and
receipt, audits all eight profiles for the same exact HDSR identity and
loader block, and emits only the current live `pandora-os4020` candidate.
The candidate adds one block after the exact private HDSR module load and
before provider alias setup. It checks module path/BuildID/manifest SHA,
module and mapped-range bounds, exact original bytes and `r--` protection;
temporarily changes the page to `rw-`, writes the NUL-terminated
`/data/vendor/lc/harbo.json` padded to the original 37-byte width, restores
`r--`, and verifies both bytes and protection. It does not change service
staging, tone, or the existing HDSR config route. The other seven profiles are
audited but left untouched pending device-specific validation.

Timing boundary: this insertion runs after `android_dlopen_ext` returns, so
ELF constructors have run. It precedes per-file provider alias setup and the
later camera algorithm initialization. Existing evidence does not establish
whether an ELF constructor reads the Harbo path; the candidate does not claim
to run before ELF constructors.

Validation passed: the Python transform's exact-baseline/single-insertion
self-check, eight-profile contract audit, live-probe receipt checks, and
`node --check` on the generated candidate. This is a host-only candidate; no
APK was built and no phone action was performed.

Candidate SHA-256: `11e589070aba5d1da03e2e885bc88d1b2c86538ced24ef217a029134a9bff1e8`.
