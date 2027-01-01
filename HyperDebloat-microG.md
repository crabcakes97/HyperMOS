# HyperDebloat-microG — CRONCH Labs
A distinct fifth branch derived from HyperDebloat, not the AOSP styling branch. Two stock Xiaomi 15 Pro input profiles: Android 16 (OS3.0.309.0.WOBCNXM) and Android 17 (OS4.0.4.0.XOBCNXM). HyperOS boot and device foundations stay; the target user apps are AOSP source-built alternatives. No GApps bundle, Magisk, KernelSU, root, broad signature bypass, or toolbox.

## Two service modes
- **off (default):** remove recognized proprietary Google apps and Play service containers from the extracted stock tree. Refuse unclassified Google packages until reviewed. Necessary Android system infrastructure such as WebView and permission controller stays where required. No microG.
- **optional:** same cleanup, plus the authentic open-source microG Services and Companion pair, unmodified normal packages in product/app. Pinned official release v0.3.19.252432, both publisher SHA-256s, both APK certs independently verified (SHA-256 9bd06727e62796c0130eb6dab39b73157451582cbd138e86c468acc395d14165). No Google Play Store binary. Package identifiers are intentionally shared; no duplicate GMS installation.

Official sources: https://github.com/microg/GmsCore/releases/tag/v0.3.19.252432 and https://github.com/microg/GmsCore/wiki/Prerequisites. Full compatibility requires a ROM-side signature policy scoped solely to the authentic microG signer and API-version-specific testing. See https://github.com/microg/GmsCore/wiki/Signature-Spoofing. No such Xiaomi framework patch has been implemented or verified. An optional preloaded pair is **not** proof that sign-in, push, maps or microG Self-Check function. No Google Wallet/Play Integrity claims.

## Sources and testing
AOSP source app set: Dialer, Messaging, Contacts, Calendar, LatinIME, DeskClock, Calculator, Gallery2; Launcher3/Music optional. Keep essential Xiaomi device services, camera/emergency calling and fallback role holders until physical validation. No pretending Xiaomi packages are AOSP; package collisions fail closed. In a private signed app stage provide manifest.json (sdk 36/37, arch arm64, apps array of package, file, sha256, cert_sha256); authenticate the build outputs, do not export private keys. Source-built app payload not yet created for either API, and no device boot tested.

```sh
python3 test_hyperdebloat.py && python3 test_microg_variant.py
bash hyperdebloat_unpack.sh android16
python3 microg_variant.py inventory --profile android16
python3 microg_variant.py apply --profile android16 --microg off --aosp-stage /private/aosp-apps
# Alternative, authentic official pair downloaded and verified automatically:
python3 microg_variant.py apply --profile android16 --microg optional --aosp-stage /private/aosp-apps --microg-stage /private/microg
```
Use separate fresh extracted images for each apply; removed containers are quarantined outside the image tree. No proprietary APKs, signing keys, or full ROMs committed. No flashable package is produced by this entrypoint.

## Non-root user control
When the exact optional microG pair is installed, use Android Settings > Apps to disable/enable them if the system allows it. The included host helper is an explicit, non-root ADB alternative. It authenticates both installed APK hashes before changing either, rejects stock Google apps and unexpected app versions, and only changes the current owner user (0). It is not an in-ROM settings switch; device validation pending.
```sh
python3 microg_control.py status
python3 microg_control.py disable
python3 microg_control.py enable
```
The source QA workflow runs host fixtures only, with separate A16/A17 and off/optional choices. No automatic flash or build. Repack/signing, real extracted inventories, AOSP payload build, runtime toggle and microG self-check must pass before a daily-driver release.
