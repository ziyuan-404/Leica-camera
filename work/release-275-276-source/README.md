# Release 275 / 276 source snapshot

This directory keeps the source inputs and host-side recipes for Full 275 and Lite 276. It is a source snapshot, not a built or device-verified release. The app source trees are copied from the isolated 275 Full and 276 Lite candidates; provenance and per-file SHA-256 values are in `SOURCE_MANIFEST.json`.

`full/app-src/` contains the Full Java/resources. `lite/app-src/` contains the separately transformed Lite Java/resources. `recipes/` contains the app builder, package finalizer, exact Full/Lite transformations, native/service transformation source and receipts, plus the legacy template dependencies. `build-inputs/full/` and `build-inputs/lite/` keep the generated Java sources, manifest, R8 rules, scope XML, and small build receipts for each version. `review/` keeps lightweight review diffs, receipts, and the final phone-state record. Small launcher artwork is retained as source; generated APKs, ZIPs, `controls.zip`, native libraries, payload archives, model files, compiled classes, and private-key material are excluded.

`module-source/full275/` and `module-source/lite276/` contain the exact finalized package scripts, profile configuration, and text source files. They omit APKs, ZIPs (including controls.zip), shared libraries, payload/model archives, loader binaries, compiled outputs, and integrity seals. The manifest records each copied file with its source path, size, and SHA-256; it excludes itself from its file list.

The final phone-state receipt records the device on installed version 274, ready and enforcing with keyguard showing and screen off; temporary JSON and the Gallery capability XML were restored. Full 275 and Lite 276 candidates were not installed or device-tested.

Reproduction still depends on external proprietary and toolchain inputs: JDK/Android SDK and build-tools, Xposed API, original camera/profile payloads and model assets, signing material, and host-specific paths. This snapshot does not claim that a clean checkout can build either candidate by itself.
