# 389 candidate rationale (2026-11-04)

388 was installed as ready:17185:0.388 and rejected after first M9 35 mm bokeh photo IMG_20261104_010821.jpg: 16 MiB / 1080x1440 smallPicture, then SourceSetLegendMeta pc 0x3a428 null fault 0x24. Restored frozen 387, ready:31746:0.387. No 388 release ZIP.

In 388 phone-tests/serial35-v388-M9/hal.log, line 14193 disables AnchorForMFNR under preAnchorProc(0). Lines 14273/14277 show RAW tee -> newMemcpy -> virtual0. Lines 15565–15636 deliver eight RAW frames to both depth and memcpy. Lines 15741–15742 show memcpy inputNum8/outputNum1. AIO lines 16301–16308 show frame order eight but mergeInputNum1; 16712–16715 and 17401–17404 show single-frame processing and remaining order. DepthA receives both physical RAW inputs. Thus moving the extra tee merely made the problematic virtual-to-virtual chain occur on the first shot too.

389 removes that extra tee and connects the depth RAW reference to unused port 2 on the existing OEM fanout (Legend virtual0, Mono virtualAnchorToGainmap). Exactly one node and one edge are removed, two retained edges are retargeted. No algorithm/native, metadata, source/aux, masks, format fields, or feature-pipeline changes. Graphs independently reviewed by audit380; mode15_contract reviewed logs and OEM precedent.

OEM precedent: work/release231-20261018/myron/odm/etc/camera/xiaomi/dualbokehsnapshot.json has SourceBuffer0 -> AnchorInstance1 -> virtualInstance4 with RAW10 fanout to DepthA input1 and DepthM input0. This is a structural precedent only: its mask560 differs from current mask512. Earlier legend347 graph is a port-development artifact, not unmodified OEM evidence. Runtime format/metadata pairing and M3 path remain unproven.

Acceptance: no main RAW count collapse; AIO receives actual complete frame set; DepthA keeps real physical main/aux metadata; first and second final saved photos pass strict validator with stable provider. A placeholder before Home alone is not final acceptance or rejection. No cloud enhancement in scope.
