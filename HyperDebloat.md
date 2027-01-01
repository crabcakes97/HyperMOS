# HyperDebloat — CRONCH Labs
A separate, stock-looking HyperOS family for Xiaomi 15 Pro (haotian). No unrelated themes, toolbox, signature spoof, Magisk, extra overlays, AI assistant or framework patches. Two profiles:
| Edition | Base | Android |
| --- | --- | --- |
| HyperDebloat 16 | OS3.0.309.0.WOBCNXM, China, last listed Android 16 stable | 16 / API 36 |
| HyperDebloat 17 | OS4.0.4.0.XOBCNXM, China | 17 / API 37 |
Both official stock payload identities and published archive checksums are pinned in `hyperdebloat_profiles.json`. Do not substitute other devices, regions, or firmware versions. OS4.0.4.0 is not Android 16.

## What this branch does
- Real extracted-image inventory and apply code. Removes selected ordinary Xiaomi/third-party app containers by exact package name, moving them into a recoverable quarantine. Ambiguous, privileged, vendor, framework, provider, security, emergency telephony, launcher, input method and camera-dependent containers remain. Stock Google services and system permissions remain untouched. No removal of unknown packages.
- Target suite: Play Store, Play services, Google Services Framework, Phone, Messages, Contacts, Calendar, Gboard, Gmail, Maps, Photos, Drive, YouTube, Chrome, Google search, Files, Clock, Calculator, Meet, YouTube Music, Keep, Translate, Wallet. Wallet functionality is not guaranteed on modified software. No extra Xiaomi utilities unless required or held for dependency testing.
- Separate Android-matched **Pixel LiteGApps** candidates (1.2 GB each); published hashes pinned, but not yet downloaded, unpacked, or fully checked. Do not execute their installer scripts or redistribute their APKs. No claim every requested package is included. Use a legitimately sourced private staging folder, verify each APK against independently trusted publisher certificates and hashes. Preserve stock core GMS/permissions; fail if incomplete; no privileged grants, fake signatures or certificate bypasses.
- Full suite apply refuses missing, duplicate, mixed, unknown or incompatible package inputs. Stock phone, SMS and keyboard remain fallback until real-device testing; Google default roles may be selected normally after boot.
- No HyperMOS framework/security patch stage, partition-table edits, bootloader changes, firmware downgrade, or auto-flash.

## Use in a disposable extracted-rom workspace
```sh
python3 test_hyperdebloat.py
bash hyperdebloat_unpack.sh android16
# or android17
python3 hyperdebloat.py inventory --profile android16
python3 hyperdebloat.py apply --profile android16 --google-stage /private/authorized-google-apks
```
The private staging `manifest.json` contains sdk (36 or 37), arch ("arm64"), apps (array, each package, file, sha256, cert_sha256). Only verified standalone ordinary APKs; split APKs and privileged dependencies need their own validated integration. Do not commit payloads. Inventory/apply verifies exact firmware props. The report identifies removable, retained, and unresolved packages; an applied tree is **not** a flashable ROM.

## Status
Host fixtures pass; physical device, Google suite, partition packing/signing, full ROM boot and Skyward are unverified. The workflow is a manual source/inventory QA pipeline and does not publish or flash images. Before full ROM packing: check both real inventories, verify Google bundle and signature/permissions, validate actual per-partition metadata, preserve original boot chain and test rollback. No public release of proprietary firmware.
