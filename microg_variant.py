#!/usr/bin/env python3
"""Apply the separate AOSP-app/microG profile to disposable extracted firmware."""
import argparse, json, re, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path
from hyperdebloat import (PROFILES, GOOGLE_APPS, CORE, MODIFIABLE, inspect,
                          package, check_base, sha, apply)

# Only explicit Google end-user and Play-service identities. Do not remove
# permission controllers, package installers, boot-critical providers or WebView.
PROPRIETARY = GOOGLE_APPS | CORE | frozenset("""
com.google.android.gsf.login com.google.android.backuptransport
com.google.android.feedback com.google.android.onetimeinitializer
com.google.android.partnersetup com.google.android.configupdater
com.google.android.setupwizard com.google.android.apps.restore
com.google.android.googlequicksearchbox com.google.android.syncadapters.contacts
com.google.android.syncadapters.calendar com.google.android.apps.wellbeing
com.google.android.apps.pixelmigrate com.google.android.apps.subscriptions.red
com.google.android.projection.gearhead com.google.ar.core
com.google.android.apps.turbo com.google.android.marvin.talkback
com.google.android.apps.magazines com.google.android.apps.nexuslauncher
com.google.android.gms.policy_sidecar_aps com.google.android.printservice.recommendation
""".split())
# Android system infrastructure (not the optional Google app suite).
PLATFORM_GOOGLE = frozenset("""
com.google.android.webview com.google.android.permissioncontroller
com.google.android.packageinstaller com.google.android.modulemetadata
com.google.android.ext.shared com.google.android.ext.services
com.google.android.captiveportallogin com.google.android.networkstack
com.google.android.networkstack.tethering com.google.android.networkstack.permissionconfig
com.google.android.documentsui com.google.android.provision
""".split())
# These are target user applications from corresponding AOSP source.
# Stock Xiaomi Phone, Camera, keyboard and launcher stay until device QA shows
# replacement/emergency/first boot working; no impersonation of OEM packages.
AOSP_REQUIRED = frozenset("""
com.android.dialer com.android.messaging com.android.contacts
com.android.calendar com.android.inputmethod.latin com.android.deskclock
com.android.calculator2 com.android.gallery3d
""".split())
AOSP_OPTIONAL = frozenset("com.android.launcher3 com.android.music".split())
MICROG = {
    "com.google.android.gms": ("com.google.android.gms-252432038.apk", "9538d04e2a9dec0d4bc6bf1fdc6f10fa1d538633b5c2bef828f4225ab3fe2390"),
    "com.android.vending": ("com.android.vending-85222538.apk","8d4cd000ea32321e6a26f5aa81781d38f9a245420a46061122564b7d284fc82e")
}
REL = "https://github.com/microg/GmsCore/releases/download/v0.3.19.252432/"
MICROG_CERT = "9bd06727e62796c0130eb6dab39b73157451582cbd138e86c468acc395d14165"
def checked_apk(path, pkg, digest, sdk, cert=None):
    if path.is_symlink() or not path.is_file() or sha(path)!=digest: raise ValueError("APK missing, symlink or expected hash mismatch: "+pkg)
    if package(path)!=pkg: raise ValueError("APK identity mismatch: "+pkg)
    b=subprocess.run(["aapt","dump","badging",str(path)],capture_output=True,text=True,check=True).stdout
    if re.search(r"^package: .*\bsplit=",b,re.M): raise ValueError("Split APK not supported here: "+pkg)
    m=re.search(r"^sdkVersion:'(\d+)'",b,re.M)
    if m and int(m[1])>sdk: raise ValueError("APK requires newer Android: "+pkg)
    r=subprocess.run(["apksigner","verify","--print-certs",str(path)],capture_output=True,text=True,check=True)
    digests=re.findall(r"certificate SHA-256 digest: ([0-9a-fA-F]{64})",r.stdout)
    if len(digests)!=1 or (cert and digests[0].lower()!=cert.lower()): raise ValueError("Unexpected APK signature: "+pkg)
    return digests[0].lower()
def degoogle(rows):
    """Change only exact named containers, even privileged GMS; never vendor."""
    for row in rows:
        pkg=row["package"]
        if pkg is None: raise ValueError("Unidentified or mixed container; inspect before removal: "+row["path"])
        if pkg.startswith("com.google.") and pkg not in PROPRIETARY|PLATFORM_GOOGLE:
            raise ValueError("Unclassified Google package; audit before claiming a Google-app-free image: "+pkg)
        if pkg in PROPRIETARY:
            if row["partition"] not in MODIFIABLE: raise ValueError("Google package on protected hardware partition: "+row["path"])
            row["decision"]="remove"
    return rows
def aosp_apps(stage, rows, profile):
    manifest=json.loads((stage/"manifest.json").read_text())
    if manifest.get("sdk")!=PROFILES[profile]["sdk"] or manifest.get("arch")!="arm64": raise ValueError("AOSP build API/architecture mismatch")
    apps={}
    for item in manifest["apps"]:
        p=item["package"]
        if p not in AOSP_REQUIRED|AOSP_OPTIONAL or p in apps: raise ValueError("Unexpected or repeated AOSP app")
        # Manifest records independently trusted source-built artifact hashes and certs.
        cert=item["cert_sha256"]
        if not re.fullmatch("[0-9a-fA-F]{64}",cert): raise ValueError("Missing expected certificate digest")
        file=stage/item["file"]
        if file.resolve().parent!=stage: raise ValueError("AOSP source path outside validated stage")
        checked_apk(file,p,item["sha256"],PROFILES[profile]["sdk"],cert)
        matches=[x for x in rows if x["package"]==p and x["decision"]=="keep"]
        if matches:
            # Only exact existing APK qualifies as already installed; reject an OEM
            # package collision instead of breaking shared UIDs or system role holders.
            if len(matches)!=1 or set(matches[0]["apk_sha256"].values())!={item["sha256"]}:
                raise ValueError("AOSP package collision requires separate dependency audit: "+p)
            apps[p]=None
        else: apps[p]=file
    if not AOSP_REQUIRED<=apps.keys(): raise ValueError("AOSP source app set incomplete")
    return {p:v for p,v in apps.items() if v is not None}
def fetch_microg(stage):
    stage.mkdir(parents=True,exist_ok=True)
    for p,(name,digest) in MICROG.items():
        target=stage/name
        if not target.exists():
            part=target.with_suffix(".partial")
            try:
                with urllib.request.urlopen(REL+name,timeout=60) as src,part.open("wb") as dst: shutil.copyfileobj(src,dst)
                if sha(part)!=digest: raise ValueError("Published microG SHA256 mismatch")
                part.rename(target)
            finally: part.unlink(missing_ok=True)
        if target.is_symlink() or sha(target)!=digest: raise ValueError("microG source hash mismatch")
def staged_microg(stage, profile):
    fetch_microg(stage)
    result={}
    for pkg,(name,digest) in MICROG.items():
        f=stage/name
        # Publisher SHA256 pins the complete authentic APK; no resigned packages.
        checked_apk(f,pkg,digest,PROFILES[profile]["sdk"],MICROG_CERT)
        result[pkg]=f
    return result
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("action",choices=["inventory","apply"])
    a.add_argument("--profile",choices=PROFILES,required=True)
    a.add_argument("--microg",choices=["off","optional"],default="off")
    a.add_argument("--root",type=Path,default=Path.cwd())
    a.add_argument("--aosp-stage",type=Path)
    a.add_argument("--microg-stage",type=Path)
    z=a.parse_args(); root=z.root.resolve();check_base(root,z.profile)
    img=root/"build/baserom/images"
    rows=degoogle(inspect(img));report=root/"build/reports/hyperdebloat-microg";report.mkdir(parents=True,exist_ok=True)
    (report/"inventory.json").write_text(json.dumps({"profile":z.profile,"mode":z.microg,"packages":rows},indent=2)+"\n")
    if z.action=="apply":
        if z.aosp_stage is None: raise ValueError("Provide private, authenticated AOSP source app stage")
        supplied=aosp_apps(z.aosp_stage.resolve(),rows,z.profile)
        if z.microg=="optional":
            if z.microg_stage is None: raise ValueError("Provide private official microG download directory")
            supplied.update(staged_microg(z.microg_stage.resolve(),z.profile))
        apply(img,rows,root/"build/microg-quarantine",supplied)
        final=inspect(img)
        expected=set(MICROG) if z.microg=="optional" else set()
        for p in PROPRIETARY:
            found=[r for r in final if r["package"]==p]
            if p in expected:
                if len(found)!=1 or set(found[0]["apk_sha256"].values())!={MICROG[p][1]}: raise ValueError("Authentic microG pair not confirmed")
            elif found: raise ValueError("Proprietary Google package survived: "+p)
        (report/"applied.json").write_text(json.dumps({"mode":z.microg,"profile":z.profile,"removed":[x for x in rows if x["decision"]=="remove"],"new_apps":sorted(supplied),"microg_self_check":"not tested","flashable":False},indent=2)+"\n")
        print("Applied to extracted tree; not a flashable ROM.")
if __name__=="__main__":
    try: main()
    except (ValueError,OSError,KeyError,subprocess.CalledProcessError) as e: print(str(e),file=sys.stderr);sys.exit(1)
