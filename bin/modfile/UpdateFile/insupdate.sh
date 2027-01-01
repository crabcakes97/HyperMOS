#!/usr/bin/env bash
set -euo pipefail

work_dir=$(pwd)
source "$work_dir/functions.sh"

mods "Starting Update File..."
TARGET_DIR="$work_dir/bin/modfile/UpdateFile"

# Only module entrypoints are executed here. Helpers such as
# Emoji/install-emoji.sh and TNM/tnm-hostsctl.sh must never be run
# standalone: their owning update.sh supplies the required arguments
# and stages them in the correct ROM location.
# Only module entrypoints; never auto-run nested OS3 and OS4.
mapfile -t scripts < <(find "$TARGET_DIR" -mindepth 2 -maxdepth 2 -type f -name "update.sh" | LC_ALL=C sort)

if (( ${#scripts[@]} == 0 )); then
    error "UpdateFile: no module update.sh entrypoints found"
    exit 1
fi

for script in "${scripts[@]}"; do
    if [[ "${CRONCH_GOOGLE_SERVICES:-gapps}" != gapps ]]; then
        case "$script" in
          "$TARGET_DIR/GoogleKeybroad/update.sh"|"$TARGET_DIR/Settings_GoogleShowUpCN/update.sh"|"$TARGET_DIR/System_CircleToSearch/update.sh")
            mods "CRONCH: skip Google-dependent customization: $script"; continue ;;
        esac
    fi
    # Preserve the China region's own GMS toggle conditions in the stock profile.
    if [[ "${CRONCH_GOOGLE_SERVICES:-gapps}" == stock && "$script" == "$TARGET_DIR/MiuiOsBuild_is_international_build/update.sh" ]]; then
        mods "CRONCH: retain China-region build property for stock Google services"
        continue
    fi
    if ! bash "$script"; then
        error "UpdateFile mod failed: $script"
        exit 1
    fi
done
