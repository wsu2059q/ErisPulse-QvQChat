#!/usr/bin/env bash

set -euo pipefail

# 支持从仓库根目录或 demo 目录调用
if [ -d "$PWD/QvQChat" ]; then
  REPO_ROOT="$PWD"
  DEMO_DIR="$REPO_ROOT/demo"
else
  REPO_ROOT="$(cd .. && pwd)"
  DEMO_DIR="$PWD"
fi
STATIC_DIR="$REPO_ROOT/QvQChat/dashboard/static"

if [ ! -f "$STATIC_DIR/index.html" ]; then
  echo "!! missing frontend build output: $STATIC_DIR/index.html" >&2
  exit 1
fi

echo "==> Syncing frontend assets..."
rm -rf "$DEMO_DIR/assets"
cp -r "$STATIC_DIR/assets" "$DEMO_DIR/assets"
cp "$STATIC_DIR/mock.js" "$DEMO_DIR/mock.js"
cp "$STATIC_DIR/mock-config.js" "$DEMO_DIR/mock-config.js"

echo "==> Rewriting /QvQChat/static/ prefixes in js/css..."
find "$DEMO_DIR/assets" -type f \( -name "*.js" -o -name "*.css" \) -print0 |
  xargs -0 sed -i 's|/QvQChat/static/|/|g'

if [ -x "$REPO_ROOT/.venv/Scripts/python.exe" ]; then PY="$REPO_ROOT/.venv/Scripts/python.exe"
elif [ -x "$REPO_ROOT/.venv/bin/python" ]; then PY="$REPO_ROOT/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then PY=python3
elif command -v python >/dev/null 2>&1; then PY=python
elif command -v python.exe >/dev/null 2>&1; then PY=python.exe
else echo "!! python not found in PATH" >&2; exit 1; fi

echo "==> Generating index.html..."
STATIC_DIR="$STATIC_DIR" DEMO_DIR="$DEMO_DIR" "$PY" - <<'PYEOF'
import os
import re

static = os.environ["STATIC_DIR"]
demo = os.environ["DEMO_DIR"]

with open(os.path.join(static, "index.html"), encoding="utf-8") as f:
    html = f.read()

html = html.replace("/QvQChat/static/", "/")
html = re.sub(
    r"<script>\s*// 地址含.*?</script>",
    '<script src="mock-config.js"></script><script src="mock.js"></script>',
    html,
    count=1,
    flags=re.S,
)
if "mock.js" not in html or "mock-config.js" not in html:
    raise SystemExit("index.html mock loader not found")
html = html.replace("<title>QvQChat</title>", "<title>QvQChat Demo</title>")

with open(os.path.join(demo, "index.html"), "w", encoding="utf-8", newline="") as f:
    f.write(html)

print("✓ index.html generated")
PYEOF

echo "==> Build complete!"
