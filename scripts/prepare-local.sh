#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
project_dir=$PWD
local_dir=$project_dir/.local
mkdir -p "$local_dir"

checkout_revision() {
    local url=$1 path=$2 revision=$3
    if [[ ! -d "$path/.git" ]]; then
        git clone --no-checkout "$url" "$path"
    fi
    if ! git -C "$path" cat-file -e "$revision^{commit}"; then
        git -C "$path" fetch origin "$revision"
    fi
    git -C "$path" checkout --detach "$revision"
}

checkout_revision https://github.com/tapparelj/gr-lora_sdr.git \
    "$local_dir/gr-lora_sdr" 862746dd1cf635c9c8a4bfbaa2c3a0ec3a5306c9
checkout_revision https://github.com/brianwiddas/meshcore-pi.git \
    "$local_dir/meshcore-pi" 85de8dc2f567ab02777869d46ad1c14528c85c7f

export UV_CACHE_DIR="$local_dir/uv-cache"
export UV_PYTHON_INSTALL_DIR="$local_dir/python"
export UV_PYTHON_BIN_DIR="$local_dir/bin"
uv venv --allow-existing --python 3.11.14 "$local_dir/meshcore-venv"
uv pip sync --python "$local_dir/meshcore-venv/bin/python" config/meshcore-requirements.txt

export PYTHONNOUSERSITE=1
cmake -S "$local_dir/gr-lora_sdr" -B "$local_dir/gr-lora-build" \
    -DCMAKE_INSTALL_PREFIX="$local_dir/gr-lora-prefix" \
    -DPYTHON_EXECUTABLE=/usr/bin/python3 -DENABLE_PYTHON=ON
cmake --build "$local_dir/gr-lora-build" -j 3
cmake --install "$local_dir/gr-lora-build"
