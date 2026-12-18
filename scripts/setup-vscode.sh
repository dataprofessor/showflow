#!/bin/bash
# Install a pinned, checksum-verified VS Code build in the user data directory.
set -euo pipefail
base="${XDG_DATA_HOME:-$HOME/.local/share}/showflow"
mkdir -p "$base"
cd "$base"
[[ $(uname -sm) == "Linux x86_64" ]] || { echo 'Set VSCODE_SERVER to a compatible build for this platform.' >&2; exit 1; }
mkdir -p .tools
dest=.tools/openvscode-1.109.5
if [[ -x $dest/bin/openvscode-server ]]; then exit 0; fi
temp=$(mktemp -d .tools/download.XXXXXXXX)
trap 'rm -rf -- "$temp"' EXIT
curl -fsSL https://github.com/gitpod-io/openvscode-server/releases/download/openvscode-server-v1.109.5/openvscode-server-v1.109.5-linux-x64.tar.gz -o "$temp/server.tar.gz"
echo "b433bf4f0227321a7014d8460d10a8f958adc0f45aa79bd889e84e65e8f88363  $temp/server.tar.gz" | sha256sum -c -
mkdir "$temp/server"
tar xzf "$temp/server.tar.gz" --strip-components=1 -C "$temp/server"
mv -T "$temp/server" "$dest"
