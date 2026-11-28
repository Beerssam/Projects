#!/bin/sh
# apply-supermon.sh -- restore Sam's customized SuperMon 7.4+ files
# onto AllStar node 625730 (KF0RIZ) after a rebuild.
#
# Run as root ON the node, from inside the folder that holds this script
# and the customized files (allmon.ini, global.inc, supermon.css,
# background.jpg.b64, index.html, rotator-data.php, rotator.js,
# rotator.css, header.inc):
#   sh apply-supermon.sh
#
# It backs up the current (stock) files first, then copies the customized
# ones into place. No service restart is needed — these are web files.
# After running, you MUST put the real AMI password on the two passwd=
# lines in /var/www/html/supermon/allmon.ini (the repo copy has a
# placeholder on purpose — never commit the real password).
#
# The banner image is stored as background.jpg.b64 (base64 text) because
# the GitHub push tool only handles UTF-8 text files. This script decodes
# it back to background.jpg before installing.

DATE=$(date +%Y%m%d-%H%M%S)
SM=/var/www/html/supermon

if [ "$(id -u)" != "0" ]; then
  echo "ERROR: run this as root on the node."
  exit 1
fi

if [ ! -f allmon.ini ] || [ ! -f global.inc ] || [ ! -f supermon.css ] || [ ! -f index.html ] || [ ! -f rotator-data.php ] || [ ! -f rotator.js ] || [ ! -f rotator.css ] || [ ! -f header.inc ]; then
  echo "ERROR: one or more customized files are missing from this folder."
  echo "Expected here: allmon.ini global.inc supermon.css index.html"
  echo "  rotator-data.php rotator.js rotator.css header.inc"
  echo "  plus background.jpg.b64 (or background.jpg)"
  exit 1
fi

if [ ! -f background.jpg.b64 ] && [ ! -f background.jpg ]; then
  echo "ERROR: no banner image found (need background.jpg.b64 or background.jpg)."
  exit 1
fi

# --- backups -------------------------------------------------------------
for f in "$SM/allmon.ini" "$SM/global.inc" "$SM/supermon.css" "$SM/background.jpg" "$SM/rotator-data.php" "$SM/rotator.js" "$SM/rotator.css" "$SM/header.inc" /var/www/html/index.html; do
  if [ -e "$f" ] || [ -L "$f" ]; then
    cp -a "$f" "$f.bak-$DATE" && echo "backup: $f.bak-$DATE"
  fi
done

# --- banner: decode from base64 if needed ----------------------------------
if [ -f background.jpg.b64 ]; then
  base64 -d background.jpg.b64 > background.jpg
  echo "decoded background.jpg from background.jpg.b64"
fi

# --- install ---------------------------------------------------------------
# background.jpg may be a symlink (stock points it at Cape_Coral_yard.jpg);
# remove the link itself, not its target, then install the real file.
if [ -L "$SM/background.jpg" ]; then
  rm "$SM/background.jpg"
  echo "removed background.jpg symlink (target untouched)"
fi
cp allmon.ini "$SM/allmon.ini"
cp global.inc "$SM/global.inc"
cp supermon.css "$SM/supermon.css"
cp background.jpg "$SM/background.jpg"
cp rotator-data.php "$SM/rotator-data.php"
cp rotator.js "$SM/rotator.js"
cp rotator.css "$SM/rotator.css"
cp header.inc "$SM/header.inc"
cp index.html /var/www/html/index.html
echo "installed customized files"

# --- verify ----------------------------------------------------------------
echo "--- verify ---"
for f in "$SM/allmon.ini" "$SM/global.inc" "$SM/supermon.css" "$SM/background.jpg" "$SM/rotator-data.php" "$SM/rotator.js" "$SM/rotator.css" "$SM/header.inc" /var/www/html/index.html; do
  echo "$f : $(ls -l "$f" | awk '{print $5, "bytes"}')"
done
echo "menu sections in allmon.ini: $(grep -c '^\[' "$SM/allmon.ini")"
echo "passwd lines still placeholder: $(grep -c 'YOUR_AMI_PASSWORD_HERE' "$SM/allmon.ini") (want 2)"
echo ""
echo "NEXT STEP (do this now): edit $SM/allmon.ini and put the real AMI"
echo "password on the two passwd= lines (nodes 625730 and 1999)."
echo "Then open https://625730.nodes.allstarlink.org/supermon/ to confirm."
