#!/bin/sh
# Morning tools for the ten-agent team. Usage: sh team_tools/run.sh /mnt/project-files/
# The bots come from one exact, read commit of Carm1ne6/quant-strategies (MIT). Read its changes before moving COMMIT.
COMMIT=0338f66
HERE="$(cd "$(dirname "$0")" && pwd)"; WORK=/tmp/team_tools; mkdir -p $WORK
[ -d $WORK/repo ] || git clone -q https://github.com/Carm1ne6/quant-strategies $WORK/repo || exit 1
git -C $WORK/repo checkout -q $COMMIT || exit 1
[ -x $WORK/v/bin/python ] || python3 -m venv $WORK/v || exit 1
$WORK/v/bin/python -c "import yfinance, gs_quant, scipy, lxml, openpyxl, curl_cffi" 2>/dev/null ||
  $WORK/v/bin/pip install -q pandas numpy scipy requests lxml openpyxl yfinance curl_cffi certifi gs-quant || exit 1
exec $WORK/v/bin/python -W ignore "$HERE/brief.py" "$1" $WORK/repo
