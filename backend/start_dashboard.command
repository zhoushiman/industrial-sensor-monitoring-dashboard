#!/bin/bash

cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then
  python3 start_dashboard.py
else
  python start_dashboard.py
fi
