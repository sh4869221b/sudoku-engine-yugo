#!/usr/bin/env bash
# Download the locked Linux x86-64 toolchain into this checkout, never globally.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
[[ "$(uname -s)/$(uname -m)" == Linux/x86_64 ]] || {
  echo 'The bootstrap is for Debian 13 x86-64 only; see README for manual setup.' >&2
  exit 1
}
mkdir -p build/toolchain
cd build/toolchain
fetch() {
  local url=$1 digest=$2 file=$3
  if [[ ! -f "$file" ]] || ! printf '%s  %s\n' "$digest" "$file" | sha256sum -c --status; then
    local tmp
    tmp=$(mktemp)
    if ! curl --proto '=https' --fail --silent --show-error --location --retry 2 --max-time 180 "$url" -o "$tmp"; then
      rm -f -- "$tmp"
      return 1
    fi
    if ! printf '%s  %s\n' "$digest" "$tmp" | sha256sum -c --status; then
      rm -f -- "$tmp"
      echo "Checksum mismatch: $file" >&2
      return 1
    fi
    mv -- "$tmp" "$file"
  fi
}
fetch https://github.com/serjective/yugo/releases/download/v0.1.0/yugo-linux-x64.tar.gz 5ffa392abf44b72fcd9bbd63b8f246f75b6b80b356bd992963dbbc91cd99b373 yugo-linux-x64.tar.gz
base=https://apt.llvm.org/trixie/pool/main/l/llvm-toolchain-22
suffix='22.1.8~++20260613092233+e80beda6e255-1~exp1~20260613092250.77_amd64.deb'
fetch "$base/libllvm22_$suffix" 66cc3d293cb9ed0684e6141ded06e4e34bf04e80e1e49e919b0dc87a08cfe8d7 libllvm22.deb
fetch "$base/lld-22_$suffix" fb44974a74635efa1045c80d657c98dd600083b79ce8f0cb2d7fa4e4b680eb42 lld-22.deb
fetch https://files.pythonhosted.org/packages/21/c9/bb51a96af0091324c81b803f16c49f719f9f6ea0b0bb52200f5c97ec4892/z3_solver-4.15.4.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl 7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e z3.whl
tar -xzf yugo-linux-x64.tar.gz --no-same-owner --no-same-permissions
mkdir -p llvm
dpkg-deb -x libllvm22.deb llvm
dpkg-deb -x lld-22.deb llvm
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile
with ZipFile("z3.whl") as wheel:
    target = Path("z3")
    target.write_bytes(wheel.read("z3_solver-4.15.4.0.data/data/bin/z3"))
    target.chmod(0o755)
PY
root=$PWD
cat > env.sh <<ENV
export LD_LIBRARY_PATH="$root/llvm/usr/lib/x86_64-linux-gnu\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
export YUGOC="$root/yugo-linux-x64/bin/yugoc"
export YUGO_LINKER="$root/llvm/usr/lib/llvm-22/bin/ld.lld"
export Z3="$root/z3"
ENV
source env.sh
"$YUGOC" --version
"$YUGO_LINKER" --version
"$Z3" --version
