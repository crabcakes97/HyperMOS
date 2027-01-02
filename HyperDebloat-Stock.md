# HyperDebloat Stock QA — CRONCH Labs

For Xiaomi 15 Pro (haotian), two exact China firmware bases only:
* Android 16: OS3.0.309.0.WOBCNXM ([stock OTA](https://cdnorg.d.miui.com/OS3.0.309.0.WOBCNXM/haotian-ota_full-OS3.0.309.0.WOBCNXM-user-16.0-f9387d12d7.zip)), MD5 f9387d12d70919d0fd8b1d25ac8dbb7c.
* Android 17: OS4.0.4.0.XOBCNXM ([stock OTA](https://cdnorg.d.miui.com/OS4.0.4.0.XOBCNXM/haotian-ota_full-OS4.0.4.0.XOBCNXM-user-17.0-42c1452dc3.zip)), MD5 42c1452dc38f2c0d2eebd6abdfd4f1c2.

This is a rootless stock configuration kit, **not a flashable custom ROM**. It leaves boot, vbmeta, system and all other images untouched, preserves the current bootloader state, and does not promise a locked/green device if it was already unlocked or modified. Do not relock or downgrade based on this kit. No root, remount, flash, signature spoofing, security/permission override, data wipe, or bundled proprietary APKs.

## Linux / Windows / macOS
Install Python 3.9+ and Google's official [platform tools](https://developer.android.com/tools/releases/platform-tools). Enable USB debugging on your own phone and approve the computer. Back up your data. Install the appropriate stock firmware only through your usual supported Xiaomi update path; no update is needed if you are already on that exact build. Never downgrade just to use this kit.

1. Review the read-only plan: `python3 hyperdebloat_stock.py plan --profile bare`
2. Start with the smaller four-package profile if unsure: `python3 hyperdebloat_stock.py plan --profile core`
3. When ready: `python3 hyperdebloat_stock.py apply --profile bare --confirm` (or core). The tool records original package settings before changes. Keep hyperdebloat-undo.json private; it contains the device serial.
4. Restore on the same build: `python3 hyperdebloat_stock.py restore`. If interrupted, retain the journal and restore before attempting another apply. Disable debugging when finished.

Core: Analytics, ads service, Xiaomi Market, VIP account. Bare also disables the additional nine audited optional app containers including Mi Remote, Weather, Smart Home, Notes, Calculator, Scanner and Xiaomi AI-related apps. These are not proven independent of every Xiaomi function; if you use an included feature, use core or restore. No packages are uninstalled, and no stock image storage is reclaimed. Test calls, SMS, camera, updates and notifications after applying.

## Google experience
On compatible stock China builds, enable Basic Google Services in Settings if available, then install/update Google apps through the official Play Store. Set Google Phone, Messages and Gboard via the normal default app/input settings. Other Google apps can be installed from Play separately. Android 16's audited stock image included the Google core APKs. Android 17's audited stock image lacked full GMS and had a Play Store updater stub; the OEM Google setup must actually provision a working service before Play is usable. This kit does not promise that setup will work. No GApps archive is installed, no Google permission grants are substituted, and Xiaomi stock fallbacks remain. Adding Google apps at system-image level would require a different boot trust design.

## Validation
Both exact ROM input and APK inventory jobs passed; seven mock-device tests cover preflight planning, undo, prior states, interrupted changes, absent packages, serial mismatch and small profile. No physical phone tested.
- [Stock input audit](https://github.com/crabcakes97/HyperMOS/actions/runs/53206405638)
- [APK audit](https://github.com/crabcakes97/HyperMOS/actions/runs/53210085571)
- [Android package manager documentation](https://developer.android.com/tools/adb)
- [Android Verified Boot](https://source.android.com/docs/security/features/verifiedboot)
