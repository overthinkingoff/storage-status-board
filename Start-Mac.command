#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.10 이상이 필요합니다. 자동 설치는 하지 않습니다."
  exit 1
fi
exec python3 -B dashboard.py --open
