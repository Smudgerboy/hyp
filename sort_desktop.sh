#!/usr/bin/env bash
# sort_desktop.sh
# Organizes Desktop files into categorized subfolders by file type.

set -euo pipefail

DESKTOP="${HOME}/Desktop"

if [[ ! -d "$DESKTOP" ]]; then
  echo "Desktop directory not found: $DESKTOP"
  exit 1
fi

declare -A CATEGORIES=(
  [Images]="jpg jpeg png gif bmp svg webp tiff ico heic"
  [Videos]="mp4 mkv avi mov wmv flv webm m4v mpg mpeg"
  [Audio]="mp3 wav flac aac ogg m4a wma opus"
  [Documents]="pdf doc docx txt rtf odt md csv xls xlsx ppt pptx"
  [Archives]="zip tar gz bz2 xz 7z rar tar.gz tar.bz2"
  [Code]="sh py js ts rb go java c cpp h rs php html css json yaml yml toml"
  [Executables]="app exe dmg deb rpm AppImage"
)

moved=0
skipped=0

for file in "$DESKTOP"/*; do
  # Skip directories and this script itself
  [[ -d "$file" ]] && continue
  [[ "$(basename "$file")" == "sort_desktop.sh" ]] && continue

  ext="${file##*.}"
  ext="${ext,,}"  # lowercase

  matched=false
  for category in "${!CATEGORIES[@]}"; do
    for pattern in ${CATEGORIES[$category]}; do
      if [[ "$ext" == "$pattern" ]]; then
        dest="$DESKTOP/$category"
        mkdir -p "$dest"
        mv "$file" "$dest/"
        echo "Moved: $(basename "$file") -> $category/"
        ((moved++))
        matched=true
        break 2
      fi
    done
  done

  if ! $matched; then
    dest="$DESKTOP/Other"
    mkdir -p "$dest"
    mv "$file" "$dest/"
    echo "Moved: $(basename "$file") -> Other/"
    ((moved++))
  fi
done

echo ""
echo "Done. Moved $moved file(s)."
