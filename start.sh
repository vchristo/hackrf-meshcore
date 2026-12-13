#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
prefix="$project_dir/.local/gr-lora-prefix"
python=/usr/bin/python3

export PYTHONNOUSERSITE=1
unset PYTHONHOME PYTHONPATH
read -r python_version multiarch < <("$python" -s -c '
import sys, sysconfig
print(f"{sys.version_info.major}.{sys.version_info.minor}", sysconfig.get_config_var("MULTIARCH"))
')
export PYTHONPATH="$prefix/local/lib/python$python_version/dist-packages:$prefix/lib/python$python_version/site-packages"
export LD_LIBRARY_PATH="$prefix/lib/$multiarch:$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

runtime_ready() {
    "$python" -s -c '
import osmosdr
from gnuradio import gr, lora_sdr
from scipy.signal import resample_poly
from src.meshcore_protocol import check_protocol_runtime
check_protocol_runtime()
'
}

# Keep the caller's working directory, including for relative --config paths.
export PYTHONPATH="$project_dir:$PYTHONPATH"
if ! runtime_ready >/dev/null 2>&1; then
    bash "$project_dir/scripts/prepare-local.sh" >&2
    runtime_ready
fi

if (( $# == 0 )); then
    set -- rx
fi
exec "$python" -s -m src.meshcore_cli "$@"
