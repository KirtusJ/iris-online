#!/usr/bin/env bash
# Copy the current PENSTOCK version into iris-online's docs/maps/penstock/ (Z4 experimental work).
#   stage_repo.sh MAP_DIR REPO_DIR VERSION_OUT   e.g. stage_repo.sh /home/user/z4/map /home/user/iris-online out/v11
set -euo pipefail
M="$1"; R="$2/docs/maps/penstock"; V="$M/$3"
mkdir -p "$R"/{scripts,scripts/v1_0,blend,blend/v1_0,checks,presentation/img,book}
cp "$M"/README.md "$M"/ACR_G*.md "$M"/FROZEN_BRIEF.sha256 "$R"/
cp "$M"/penstock/*.py "$M"/penstock/*.sh "$M"/penstock/print_book.js "$M"/penstock/site_template.html "$R"/scripts/
cp "$M"/penstock_v1_0/build_penstock.py "$R"/scripts/v1_0/
if [ ! -f "$R/blend/v1_0/penstock_3v3.blend" ] && [ -f "$R/blend/penstock_3v3.blend" ]; then   # keep v1.0 beside v1.1, once
  git -C "$2" mv "docs/maps/penstock/blend/penstock_3v3.blend" "docs/maps/penstock/blend/v1_0/penstock_3v3.blend"
  git -C "$2" mv "docs/maps/penstock/blend/penstock_6v6.blend" "docs/maps/penstock/blend/v1_0/penstock_6v6.blend"
fi
cp "$V"/penstock_3v3.blend "$V"/penstock_6v6.blend "$R"/blend/
VN="$(basename "$V")"
rm -rf "$R/checks/runs_$VN" "$R"/checks/runs_v10_rechecked
mkdir -p "$R/checks/runs_$VN" "$R"/checks/runs_v10_rechecked
cp "$V"/runs/*.json "$R/checks/runs_$VN/"
cp "$M"/out/v10c/runs/*.json "$R"/checks/runs_v10_rechecked/
cp "$V"/judgment.json "$R/checks/judgment_$VN.json"; cp "$V"/judgment.md "$R/checks/judgment_$VN.md"; cp "$V"/plan.json "$R/checks/plan_$VN.json"
cp "$M"/site/index.html "$M"/site/PENSTOCK_Map_Book.pdf "$R"/presentation/
cp "$M"/site/img/*.jpg "$R"/presentation/img/
cp "$M"/book/PENSTOCK_Map_Book.pdf "$M"/book/book.css "$R"/book/
echo "STAGED $(find "$R" -type f | wc -l) files, $(du -sh "$R" | cut -f1)"
