#!/bin/sh
# The quant desk's numbers and the day's size, from one exact commit of PR 22. Read its changes before moving COMMIT.
COMMIT=cad84b1fbc932d8a88b2a9f6b8c70f34d42c4adb
cd "$(dirname "$0")/.." || exit 0
{ git cat-file -e $COMMIT 2>/dev/null || git fetch -q origin $COMMIT; } && rm -rf /tmp/quant && mkdir /tmp/quant &&
  git archive $COMMIT quant_desk mini_prop_os | tar -x -C /tmp/quant &&
  timeout 90 python3 -W ignore /tmp/quant/quant_desk/report.py "$1" || echo "QUANT skipped"
