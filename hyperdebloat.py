#!/usr/bin/env python3
"""HyperDebloat extracted-stock-image transformer. Never executes payload scripts."""
from pathlib import Path
import argparse, hashlib, json, re, shutil, subprocess, sys

PROFILES = json.loads(Path(__file__).with_name("hyperdebloat_profiles.json").read_text())
# Exact package identifiers only. Essential Xiaomi service packages, camera,
# gallery/camera-provider integration, security, updater and launcher stay.
OPTIONAL = frozenset("""
com.xiaomi.market com.xiaomi.gamecenter com.xiaomi.gamecenter.sdk.service
com.miui.player com.miui.video com.miui.videoplayer com.miui.radio
com.mi.globalbrowser com.miui.browser com.android.browser
com.miui.notes com.miui.compass com.miui.calculator com.miui.weather2
com.xiaomi.smarthome com.duokan.phone.remotecontroller com.xiaomi.mirecycle
com.xiaomi.shop com.xiaomi.youpin com.xiaomi.vipaccount com.xiaomi.channel
com.miui.personalassistant com.miui.newhome com.miui.yellowpage
com.miui.msa.global com.miui.systemAdSolution com.miui.analytics
com.miui.hybrid com.miui.hybrid.accessory com.miui.contentcatcher
com.xiaomi.aiasst.service com.xiaomi.aiasst.vision com.miui.voiceassist
com.miui.translationservice com.miui.translation.kingsoft
com.miui.translation.xmcloud com.miui.translation.youdao
com.miui.fm com.miui.bugreport com.miui.cleanmaster
com.xiaomi.scanner com.duokan.reader com.miui.virtualsim
com.miui.miservice com.miui.email com.miui.miwallpaper.mars
com.facebook.appmanager com.facebook.services com.facebook.system
com.linkedin.android com.microsoft.office.officehubrow cn.wps.moffice_eng
""".split())
# Some packages have OEM integrations on this device; don't remove those
# until retested. Do not touch privileged containers automatically either.
DEPENDENCY_HOLD = frozenset("""
com.miui.contentcatcher com.miui.yellowpage com.miui.personalassistant
com.miui.cleanmaster com.miui.virtualsim com.miui.hybrid.accessory
com.miui.compass com.miui.bugreport com.miui.hybrid
com.xiaomi.gamecenter.sdk.service com.miui.voiceassist
""".split())
# Retain stock phone/messaging and IME as fallbacks, even if alternatives
# are installed; Android roles remain under user control.
CORE = frozenset("com.google.android.gms com.google.android.gsf com.android.vending".split())
GOOGLE_APPS = frozenset("""
com.google.android.dialer com.google.android.apps.messaging
com.google.android.contacts com.google.android.calendar
com.google.android.inputmethod.latin com.google.android.gm
com.google.android.apps.maps com.google.android.apps.photos
com.google.android.apps.docs com.google.android.youtube
com.android.chrome com.google.android.googlequicksearchbox
com.google.android.apps.nbu.files com.google.android.deskclock
com.google.android.calculator com.google.android.apps.tachyon
com.google.android.apps.youtube.music com.google.android.keep
com.google.android.apps.translate com.google.android.apps.walletnfcrel
""".split())
PARTS = ("system", "system_ext", "product", "mi_ext", "mi_product", "vendor", "odm")
MODIFIABLE = frozenset(("system", "system_ext", "product", "mi_ext", "mi_product"))
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()
def run(*cmd):
    return subprocess.run(cmd, text=True, capture_output=True, check=False)
def package(apk):
    r=run("aapt","dump","badging",str(apk))
    m=re.search(r"^package: name='([^']+)'",r.stdout,re.M)
    if m: return m.group(1)
    r=run("aapt","dump","xmltree",str(apk),"AndroidManifest.xml")
    m=re.search(r'A: package="([A-Za-z0-9_.]+)"',r.stdout)
    return m.group(1) if m else None
def no_symlinks(p):
    return not p.is_symlink() and not any(x.is_symlink() for x in p.rglob("*")) if p.is_dir() else not p.is_symlink()
def roots(img):
    for part in PARTS:
        for parent in (img/part, img/part/"system"):
            for kind in ("app","priv-app","data-app"):
                p=parent/kind
                if p.is_dir() and p.resolve()==p: yield part,kind,p
def inspect(img, identity=package):
    rows=[]
    for part,kind,root in roots(img):
        for p in sorted(root.iterdir()):
            if p.is_symlink(): continue
            apks=sorted(p.rglob("*.apk")) if p.is_dir() else ([p] if p.suffix==".apk" else [])
            if not apks: continue
            ids={identity(x) for x in apks if not x.is_symlink()}
            valid=no_symlinks(p) and len(ids)==1 and None not in ids
            pkg=next(iter(ids)) if valid else None
            remove=valid and part in MODIFIABLE and kind in ("app","data-app") and pkg in OPTIONAL-DEPENDENCY_HOLD
            rows.append({"path":str(p.relative_to(img)), "partition":part,"kind":kind,"package":pkg,
                         "decision":"remove" if remove else "keep",
                         "bytes":sum(x.stat().st_size for x in apks if not x.is_symlink()),
                         "apk_sha256":{str(x.relative_to(img)):sha(x) for x in apks if not x.is_symlink()}})
    return rows
def check_base(root,profile):
    p=PROFILES[profile]; info=root/"bin/ddevice"
    for file,expected in (("base_rom_code.txt",p["rom"]),("device_f.txt",p["device"]),("androidver.txt",str(p["android"])),("sdkLevel.txt",str(p["sdk"])),("rom_source.txt","china")):
        if (info/file).read_text().strip()!=expected: raise ValueError("Incorrect firmware identity: "+file)
    props=root/"build/baserom/images/system/system/build.prop"
    s=props.read_text()
    if not re.search(r"(?m)^ro.system.build.version.sdk="+str(p["sdk"])+r"\s*$",s): raise ValueError("Extracted system SDK mismatch")
def validate_google(img, rows, stage, profile):
    """Require installed stock GMS and authorized, pinned ordinary APKs only."""
    manifest=json.loads((stage/"manifest.json").read_text())
    if manifest.get("sdk")!=PROFILES[profile]["sdk"] or manifest.get("arch")!="arm64": raise ValueError("Google payload SDK/ABI mismatch")
    installed={r["package"] for r in rows if r["package"]}
    if not CORE<=installed: raise ValueError("Stock Google services/Play Store incomplete; privileged integration must be validated separately")
    supplied={}
    for p in manifest["apps"]:
        name=p["package"]
        if name not in GOOGLE_APPS or name in supplied: raise ValueError("Unexpected or repeated Google package")
        path=stage/p["file"]
        if path.resolve().parent!=stage or path.is_symlink() or path.suffix!=".apk" or sha(path)!=p["sha256"]: raise ValueError("Untrusted APK path or hash")
        if package(path)!=name: raise ValueError("APK package mismatch")
        b=run("aapt","dump","badging",str(path)).stdout
        if re.search(r"^package: .*\bsplit=",b,re.M): raise ValueError("Split payload requires separate verified integration")
        minimum=re.search(r"^sdkVersion:'(\d+)'",b,re.M)
        if minimum and int(minimum.group(1))>PROFILES[profile]["sdk"]: raise ValueError("Incompatible Android API")
        signed=run("apksigner","verify","--print-certs",str(path))
        certs=re.findall(r"certificate SHA-256 digest: ([0-9a-fA-F]{64})",signed.stdout)
        if signed.returncode or len(certs)!=1 or certs[0].lower()!=p["cert_sha256"].lower(): raise ValueError("APK signing certificate mismatch")
        if name in installed: raise ValueError("Refusing duplicate Google app; use existing authorized stock app or obtain compatible update")
        supplied[name]=path
    if not GOOGLE_APPS <= installed|supplied.keys(): raise ValueError("Full Google suite incomplete: "+", ".join(sorted(GOOGLE_APPS-installed-supplied.keys())))
    return supplied
def apply(img,rows,quarantine,supplied):
    if quarantine.exists(): raise ValueError("Quarantine already exists")
    quarantine.mkdir(parents=True)
    dests=[]
    moves=[]
    try:
        for r in rows:
            if r["decision"]!="remove": continue
            source=img/r["path"]
            if not no_symlinks(source) or any(sha(img/name)!=d for name,d in r["apk_sha256"].items()): raise ValueError("APK changed since inventory")
            target=quarantine/r["path"];target.parent.mkdir(parents=True,exist_ok=True)
            source.rename(target);moves.append((source,target))
        for pkg,src in supplied.items():
            target=img/"product"/"app"/("CRONCH_"+pkg)
            if target.exists(): raise ValueError("Google container already exists")
            if target.parent.resolve()!=target.parent: raise ValueError("Unexpected product app path")
            target.mkdir();dests.append(target);shutil.copy2(src,target/(pkg+".apk"))
        for r in rows:
            if r["decision"]=="keep":
                if any(sha(img/name)!=d for name,d in r["apk_sha256"].items()): raise ValueError("Protected stock container changed")
    except Exception:
        for target in reversed(dests): shutil.rmtree(target)
        for src,dest in reversed(moves): dest.rename(src)
        raise
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("action",choices=["inventory","apply"])
    a.add_argument("--profile",choices=PROFILES,required=True)
    a.add_argument("--root",type=Path,default=Path.cwd())
    a.add_argument("--google-stage",type=Path)
    z=a.parse_args(); root=z.root.resolve();check_base(root,z.profile)
    img=root/"build/baserom/images"; rows=inspect(img)
    report=root/"build/reports/hyperdebloat";report.mkdir(parents=True,exist_ok=True)
    (report/"inventory.json").write_text(json.dumps({"profile":z.profile,"packages":rows},indent=2)+"\n")
    print("Removable ordinary containers:",sum(r["decision"]=="remove" for r in rows))
    if z.action=="apply":
        if z.google_stage is None: raise ValueError("Provide a private verified Google suite with manifest.json")
        supplied=validate_google(img,rows,z.google_stage.resolve(),z.profile)
        apply(img,rows,root/"build/hyperdebloat-quarantine",supplied)
        (report/"applied.json").write_text(json.dumps({"removed":[r for r in rows if r["decision"]=="remove"],"new_google_apps":sorted(supplied)},indent=2)+"\n")
        print("Applied; extracted trees only. Not a flashable ROM.")
if __name__=="__main__":
    try: main()
    except (ValueError,OSError,KeyError) as e: print(str(e),file=sys.stderr);sys.exit(1)
