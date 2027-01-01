#!/usr/bin/env bash
set -euo pipefail
test "$#" -eq 1 || { echo 'Usage: hyperdebloat_unpack.sh android16|android17'; exit 2; }
profile="$1"
case "$profile" in android16|android17) ;; *) exit 2;; esac
test -f build.sh && test -f hyperdebloat.py
test ! -e build/baserom/images || { echo 'Refusing to overwrite an extracted firmware workspace'; exit 1; }
readarray -t config < <(python3 - "$profile" <<'PY'
import json,sys
p=json.load(open('hyperdebloat_profiles.json'))[sys.argv[1]]
print(p['ota'])
print(p['md5'])
PY
)
url="${config[0]}"
archive="${url##*/}"
[[ "$archive" == haotian-ota_full-*.zip ]]
if [[ ! -f "$archive" ]]; then
    aria2c -c -s16 -x16 --file-allocation=none "$url"
fi
printf '%s  %s\n' "${config[1]}" "$archive" | md5sum -c
# Use only the audited unpack prefix, never HyperMOS's later patch stages.
prefix=$(mktemp)
trap 'rm -f "$prefix"' EXIT
python3 - "$prefix" <<'PY'
from pathlib import Path
import sys
s=Path('build.sh').read_text()
stop='python3 "$work_dir/bin/ddevice/cronch_profile.py" prepare'
assert s.count(stop)==1
s=s.split(stop)[0]
assert 'fetchINFO.sh' in s
assert 'bin/package/patchpackage.sh' not in s
Path(sys.argv[1]).write_text(s+'\nexit 0\n')
PY
HYPERMOS_FASTBOOTD_ONLY=1 bash "$prefix" "$archive" local xiaomi ""
python3 hyperdebloat.py inventory --profile "$profile"
