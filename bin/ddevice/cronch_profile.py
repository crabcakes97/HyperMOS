#!/usr/bin/env python3
"""CRONCH utility retention and optional GApps-free build; never change signing or device identity."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

UTILS = {"XMRemoteController", "SmartHome", "Stk", "Stk1", "FidoAuthen", "FidoAuthen2",
         "MiuiPasswords", "MiuiPassword", "MIUIMiDrive", "MIUIEmail", "MIUIVirtualSim",
         "DownloadProviderUi", "BasicDreams", "Healthkit", "MIUIHealthGlobal", "MiMover", "MiMoverGlobal", "MIUIHuanji", "MiuiTransfer", "MIUITransfer"}
CONFLICTS = {"com.google.android.gms", "com.android.vending", "com.google.android.gsf",
             "com.google.android.gsf.login", "com.google.android.backuptransport",
             "com.google.android.feedback", "com.google.android.onetimeinitializer",
             "com.google.android.partnersetup", "com.google.android.googlequicksearchbox",
             "com.google.android.configupdater"}
PARTS = ("system", "system_ext", "product", "mi_ext", "mi_product", "vendor", "odm")
def roots(images, kinds=("app", "priv-app", "data-app")):
    for part in PARTS:
        for base in (images / part, images / part / "system"):
            for kind in kinds:
                p = base / kind
                if p.is_dir() and not p.is_symlink():
                    yield p

def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()

def utilities(images):
    found = {}
    for root in roots(images):
        for app in sorted(root.iterdir()):
            if app.name not in UTILS or app.is_symlink() or not app.is_dir(): continue
            for apk in sorted(app.rglob("*.apk")):
                if apk.is_file() and not apk.is_symlink():
                    found[str(apk.relative_to(images))] = sha(apk)
    return found

def package(apk):
    p = subprocess.run(["aapt","dump","badging",str(apk)], capture_output=True,text=True)
    m = re.search(r"^package: name='([^']+)'",p.stdout,re.M)
    if not m:
        # Some system helpers fail badging (resources/launch metadata), despite a readable manifest.
        p = subprocess.run(["aapt","dump","xmltree",str(apk),"AndroidManifest.xml"],capture_output=True,text=True)
        m = re.search(r'^\s*A: package(?:\([^)]*\))?="([A-Za-z0-9_.]+)"',p.stdout,re.M)
    if not m: raise RuntimeError(f"Cannot identify APK package: {apk.name}")
    return m.group(1)

def google_containers(images, remove=False):
    found = {}
    # Collect entire app containers, not partial split APKs. Reject mixed identities.
    for root in roots(images):
        for app in sorted(root.iterdir()):
            if app.is_symlink(): continue
            apks = [app] if app.is_file() and app.suffix == ".apk" else (list(app.rglob("*.apk")) if app.is_dir() else [])
            if not apks: continue
            identities = {package(apk) for apk in apks if apk.is_file() and not apk.is_symlink()}
            match = identities & CONFLICTS
            if not match: continue
            if identities - CONFLICTS: raise RuntimeError(f"Mixed app container {app.name}; not removing")
            found[str(app.relative_to(images))] = sorted(identities)
    if remove:
        for name in found:
            path = images / name
            if path.is_dir(): shutil.rmtree(path)
            else: path.unlink()
    return found

def overlay_inventory(images):
    # Only visual research. No overlay disabled or replaced.
    result = []
    for root in roots(images, ("overlay",)):
        for apk in sorted(root.rglob("*.apk")):
            if apk.is_symlink(): continue
            p = subprocess.run(["aapt","dump","xmltree",str(apk),"AndroidManifest.xml"],capture_output=True,text=True)
            m = re.search(r'targetPackage[^\n]*?="([^"]+)"',p.stdout)
            result.append({"path":str(apk.relative_to(images)),"target":m.group(1) if m else None})
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["prepare","verify"])
    parser.add_argument("--root",type=Path,default=Path.cwd())
    args=parser.parse_args()
    root=args.root.resolve(); images=root/"build/baserom/images"; reports=root/"build/reports/cronch-profile"
    profile=os.environ.get("CRONCH_GOOGLE_SERVICES","gapps")
    if profile not in ("gapps","stock","none"): raise RuntimeError("Unknown Google services profile")
    if not images.is_dir(): raise RuntimeError("Missing extracted images")
    if profile in ("stock","none"):
        for rel, expected in {"androidver.txt":"17","device_f.txt":"haotian","rom_source.txt":"china","base_rom_code.txt":"OS4.0.4.0.XOBCNXM"}.items():
            if (root/"bin/ddevice"/rel).read_text().strip()!=expected: raise RuntimeError(f"Vanilla QA restricted to exact haotian A17 base: {rel}")
    reports.mkdir(parents=True,exist_ok=True)
    if args.action=="prepare":
        baseline=utilities(images)
        if (root/"bin/ddevice/device_f.txt").read_text().strip()=="haotian" and not any("XMRemoteController/" in x for x in baseline): raise RuntimeError("Stock Mi Remote missing; refusing to promise retention")
        removed=google_containers(images,remove=True) if profile=="none" else {}
        metadata={}
        if profile=="stock":
            p=images/"product/etc/permissions/cn.google.services.xml"
            if not p.is_file(): raise RuntimeError("Stock China Google opt-in XML absent; toggle compatibility unverified")
            metadata[str(p.relative_to(images))]=sha(p)
        (reports/"baseline.json").write_text(json.dumps({"profile":profile,"utility_sha256":baseline,"removed_conflicts":removed,"stock_google_metadata":metadata},indent=2)+"\n")
    else:
        baseline=json.loads((reports/"baseline.json").read_text())
        if baseline["profile"]!=profile: raise RuntimeError("Profile changed during build")
        now=utilities(images)
        if any(now.get(k)!=v for k,v in baseline["utility_sha256"].items()): raise RuntimeError("Stock utility was modified or lost")
        if profile=="stock":
            # No fake property: retain actual stock GMS metadata (including regional opt-in XML).
            for name,digest in baseline.get("stock_google_metadata",{}).items():
                p=images/name
                if not p.is_file() or sha(p)!=digest: raise RuntimeError("Stock Google opt-in metadata was modified: "+name)
            if not (images/"product/app/MiType/MiType.apk").is_file(): raise RuntimeError("Stock input method missing")
        if profile=="none":
            conflicts=google_containers(images)
            if conflicts: raise RuntimeError("Google system packages still present: "+str(conflicts))
            # Set truthful capability property only. No signature or integrity spoofing.
            for path in (images/"system/system/build.prop",images/"product/etc/build.prop",images/"system_ext/etc/build.prop",images/"vendor/build.prop"):
                if not path.is_file(): continue
                s=path.read_text()
                fixed=re.sub(r"(?m)^ro\.miui\.has_gmscore=.*$","ro.miui.has_gmscore=0",s)
                if fixed!=s: path.write_text(fixed)
            stock_ime=images/"product/app/MiType/MiType.apk"
            if not stock_ime.is_file(): raise RuntimeError("Stock input method missing in Google-free ROM")
        baseline["retained"]=len(now)
        baseline["overlay_inventory"]=overlay_inventory(images)
        baseline["microg_selfcheck"]="not tested"
        (reports/"final.json").write_text(json.dumps(baseline,indent=2)+"\n")
    print(f"CRONCH profile {profile}: {args.action} complete")
if __name__=="__main__":
    try: main()
    except (OSError,RuntimeError,ValueError) as e: print(str(e),file=sys.stderr); sys.exit(1)
