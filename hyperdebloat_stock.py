#!/usr/bin/env python3
"""Reversible per-user debloating on exact stock haotian firmware."""
import argparse, json, os, re, subprocess, sys
from pathlib import Path

SUPPORTED = {"OS3.0.309.0.WOBCNXM": "36", "OS4.0.4.0.XOBCNXM": "37"}
# Exact package names found in both audited stock firmware versions.
CORE = ("com.miui.analytics", "com.miui.systemAdSolution",
        "com.xiaomi.market", "com.xiaomi.vipaccount")
OPTIONAL = ("com.xiaomi.aiasst.vision", "com.xiaomi.aiasst.service",
            "com.miui.miservice", "com.miui.calculator", "com.miui.notes",
            "com.miui.weather2", "com.xiaomi.scanner", "com.xiaomi.smarthome",
            "com.duokan.phone.remotecontroller")
ALL = CORE + OPTIONAL
STATE = {0: "default-state", 1: "enable"}
class Refuse(RuntimeError): pass

class Adb:
    def __init__(self, serial=None):
        out = self.run("adb", "devices")
        connected = [line.split()[0] for line in out.splitlines()[1:]
                     if len(line.split()) == 2 and line.split()[1] == "device"]
        if serial is None and len(connected) == 1: serial = connected[0]
        if serial not in connected: raise Refuse("Connect exactly one authorized device or specify --serial.")
        self.serial = serial
    @staticmethod
    def run(*args):
        return subprocess.run(args, check=True, text=True, capture_output=True, timeout=45).stdout.strip()
    def shell(self, *args):
        return self.run("adb", "-s", self.serial, "shell", *args)
    def prop(self, key):
        return self.shell("getprop", key)
    def identity(self):
        device = self.prop("ro.product.device")
        version = self.prop("ro.build.version.incremental")
        sdk = self.prop("ro.build.version.sdk")
        if device != "haotian" or SUPPORTED.get(version) != sdk:
            raise Refuse("Unsupported device or build: " + repr((device, version, sdk)))
        if self.shell("am", "get-current-user") != "0":
            raise Refuse("Switch to the primary Android user (0).")
        if self.prop("sys.boot_completed") != "1":
            raise Refuse("Wait for Android to finish booting.")
        return {"device": device, "version": version, "sdk": sdk,
                "serial": self.serial, "verified_boot": self.prop("ro.boot.verifiedbootstate")}
    def packages(self):
        return {line.removeprefix("package:").strip() for line in
                self.shell("pm", "list", "packages", "--user", "0").splitlines()
                if line.startswith("package:")}
    def state(self, pkg):
        result = self.shell("dumpsys", "package", pkg)
        matching = re.findall(r"(?m)^\s*User 0:.*?\benabled=(\d+)\b", result)
        if len(matching) != 1 or int(matching[0]) not in range(5):
            raise Refuse("Cannot establish original enabled state: " + pkg)
        return int(matching[0])
    def set(self, pkg, command):
        if pkg not in ALL or command not in ("disable-user", "default-state", "enable"):
            raise Refuse("Unexpected package or action.")
        self.shell("pm", command, "--user", "0", pkg)

def save(path, record):
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("x") as f:
        json.dump(record, f, indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)

def make_plan(adb, ident, profile):
    installed = adb.packages()
    rows = []
    for pkg in CORE if profile == "core" else ALL:
        state = adb.state(pkg) if pkg in installed else None
        rows.append({"package":pkg,"original":state,"action":"disable" if state in STATE else "skip"})
    return {"format":1,"identity":ident,"profile":profile,"plan":rows,"journal":[]}

def check_record(record, identity):
    if record.get("format") != 1 or record.get("identity") != identity:
        raise Refuse("Journal does not match this exact phone, firmware or boot state.")
    seen=set()
    for entry in record["journal"]:
        if entry["package"] not in ALL or entry["package"] in seen or entry["original"] not in STATE:
            raise Refuse("Invalid undo journal.")
        seen.add(entry["package"])

def apply(adb, ident, profile, path):
    if path.exists() or path.with_name(path.name+".tmp").exists():
        raise Refuse("Existing journal: restore first, or choose a fresh path.")
    record = make_plan(adb, ident, profile)
    save(path, record)
    for row in record["plan"]:
        if row["action"] != "disable": continue
        pkg, prior = row["package"], row["original"]
        if adb.state(pkg) != prior: raise Refuse("Package state changed; stop: "+pkg)
        record["journal"].append({"package":pkg,"original":prior,"status":"pending"})
        save(path, record)
        adb.set(pkg, "disable-user")
        if adb.state(pkg) != 3: raise Refuse("Disable not confirmed: "+pkg)
        record["journal"][-1]["status"]="disabled"
        save(path, record)
        print("Disabled",pkg)
    return record

def restore(adb, ident, path):
    record=json.loads(path.read_text())
    check_record(record, ident)
    for row in reversed(record["journal"]):
        if row["status"] == "restored": continue
        pkg, prior = row["package"], row["original"]
        now = adb.state(pkg)
        if now != prior:
            if now != 3: raise Refuse("Unexpected package state; manual review: "+pkg)
            adb.set(pkg, STATE[prior])
            if adb.state(pkg) != prior: raise Refuse("Restore not confirmed: "+pkg)
        row["status"]="restored"; save(path, record)
        print("Restored",pkg)
    return record

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["plan","apply","restore"], nargs="?",default="plan")
    p.add_argument("--profile", choices=["core","bare"],default="core")
    p.add_argument("--serial")
    p.add_argument("--journal",type=Path,default=Path("hyperdebloat-undo.json"))
    p.add_argument("--confirm",action="store_true",help="Required for apply; review plan first.")
    a=p.parse_args()
    adb=Adb(a.serial); ident=adb.identity()
    if a.action=="plan": print(json.dumps(make_plan(adb,ident,a.profile),indent=2))
    elif a.action=="apply":
        if not a.confirm: raise Refuse("Run plan first, then repeat with --confirm.")
        apply(adb,ident,a.profile,a.journal)
        print("Keep the undo journal. Test calls, camera, notifications and Google apps.")
    else: restore(adb,ident,a.journal)
if __name__=="__main__":
    try: main()
    except (Refuse, OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        print("STOP:",str(e),file=sys.stderr)
        print("If apply was interrupted, retain the journal and use restore on the same build.",file=sys.stderr)
        sys.exit(1)
