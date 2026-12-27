#!/usr/bin/env bash
# Qualify the working tree with the real Hermes launcher inside an entirely disposable profile.
set -euo pipefail
base=${RUNNER_TEMP:-${TMPDIR:-/tmp}}
scratch=$(mktemp -d "$base/job.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
export TMPDIR="$scratch" TMP="$scratch" TEMP="$scratch"
export PYTEST_DEBUG_TEMPROOT="$scratch" UV_CACHE_DIR="$scratch/uv-cache"
export PYTHONDONTWRITEBYTECODE=1 XDG_CACHE_HOME="$scratch/cache"
source_root=${1:-${HERMES_SOURCE:-}}
[[ "$source_root" = /* && -f "$source_root/hermes_cli/plugins_loader.py" ]] || {
    echo 'Pass the absolute read-only Hermes source directory as the first argument.' >&2
    exit 1
}
launcher=${HERMES_CLI:-$source_root/.hermes/bin/hermes}
[[ -x "$launcher" ]] || { echo 'Real Hermes launcher unavailable' >&2; exit 1; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export NDX_HERMES_OWNER_HOME=${HERMES_HOME:-$HOME/.hermes}
export HOME="$scratch/home" HERMES_HOME="$scratch/profile"
export HERMES_INSTALL_STATE_DIR="$scratch/install-state"
export NDX_HERMES_PROBE="$repo/scripts/qualify_hermes_probe.py"
export NDX_HERMES_PLUGIN="$HERMES_HOME/plugins/ndx-sentinel"
mkdir -p "$HOME" "$NDX_HERMES_PLUGIN" "$HERMES_INSTALL_STATE_DIR"
cp "$repo/__init__.py" "$repo/plugin.yaml" "$NDX_HERMES_PLUGIN/"
cp -R "$repo/ndx_sentinel" "$repo/skills" "$NDX_HERMES_PLUGIN/"
cat > "$HERMES_HOME/config.yaml" <<'YAML'
plugins:
  enabled: [ndx-sentinel]
  isolation: in_process
YAML
cd "$scratch"
"$repo/.venv/bin/python" "$repo/scripts/qualify_hermes_driver.py" "$source_root" "$launcher"
