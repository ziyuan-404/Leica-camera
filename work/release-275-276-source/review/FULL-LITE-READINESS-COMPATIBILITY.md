# Full/Lite readiness transform compatibility

The updated Full controls were passed as input to the existing Lite transform:

```sh
python3 work/ai-sdsr274-20261022/prepare_lite.py \
  --module work/ai-sdsr274-20261022/full-controls-candidate \
  --out-root work/ai-sdsr274-20261022/lite-readiness-compat2
```

The transform passed its own hardlink, control archive, and shell-syntax
checks. It removed `editor-install.sh`, the provider-holder workflow, and the
Full readiness path. A separate scan found no `leica_camera_gallery_ready_v1`,
`gallery_provider_health`, `gallery_health_bundle_pid`,
`gallery_refresh_capabilities`, `provider-health`, or
`media_editor_capabilities.xml` references in the generated Lite Java or shell
files.

To preserve this compatibility, `prepare_lite.py` now accepts either the
original 274 readiness comment or the reviewed Full readiness comment before
removing the holder section. Its default 274 input remains supported. The
compatibility output is a source/control review candidate only; it is not
built, sealed, installed, or device-tested.
