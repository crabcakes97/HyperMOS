#!/usr/bin/env python3
"""Explicit non-root ADB toggle of the two exact pinned microG APKs only."""
import argparse, subprocess, tempfile
from pathlib import Path
from microg_variant import MICROG
from hyperdebloat import sha
def adb(*args):
    return subprocess.run(["adb","-d",*args],text=True,capture_output=True,check=True).stdout.strip()
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("state",choices=["enable","disable","status"]);z=a.parse_args()
    # Verify both installed packages before toggling either; never toggle Google
    # Play Services/Play Store based solely on their shared package names.
    with tempfile.TemporaryDirectory() as d:
        for pkg,(filename,digest) in MICROG.items():
            paths=adb("shell","pm","path",pkg).splitlines()
            if len(paths)!=1 or not paths[0].startswith("package:"): raise SystemExit("Not a verified single-APK microG install")
            dest=Path(d)/filename
            adb("pull",paths[0][8:],str(dest))
            if sha(dest)!=digest: raise SystemExit("APK hash differs from pinned official microG; stopping without changes.")
    disabled=set(adb("shell","pm","list","packages","-d","--user","0").splitlines())
    old={p: "package:"+p in disabled for p in MICROG}
    if z.state=="status":
        for p,off in old.items(): print(p, "disabled" if off else "enabled")
        return
    verb="enable" if z.state=="enable" else "disable-user"
    changed=[]
    try:
        for p in MICROG:
            if old[p] == (z.state=="disable"): continue
            print(adb("shell","pm",verb,"--user","0",p));changed.append(p)
        now=set(adb("shell","pm","list","packages","-d","--user","0").splitlines())
        if any(("package:"+p in now)!=(z.state=="disable") for p in MICROG): raise RuntimeError("Toggle not confirmed")
    except Exception:
        for p in reversed(changed):
            adb("shell","pm","disable-user" if old[p] else "enable","--user","0",p)
        raise
if __name__=="__main__": main()
