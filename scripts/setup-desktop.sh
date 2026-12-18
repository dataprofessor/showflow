#!/bin/bash
# Local install for the Linux x64 desktop recorder. No system packages are changed.
set -euo pipefail
base="${XDG_DATA_HOME:-$HOME/.local/share}/showflow"
mkdir -p "$base"
cd "$base"
[[ $(uname -sm) == 'Linux x86_64' ]] || { echo 'Linux x86-64 required' >&2; exit 1; }
mkdir -p .tools
temp=$(mktemp -d .tools/desktop.XXXXXXXX)
trap 'rm -rf -- "$temp"' EXIT
if [[ ! -x .tools/vscode-desktop/code && -z ${VSCODE_DESKTOP:-} ]] && ! command -v code >/dev/null; then
  curl -fsSL https://update.code.visualstudio.com/1.151.0/linux-x64/stable -o "$temp/code.tar.gz"
  echo "ce460d23c1e556c9f14030c19fbd056ca0224f1028c05b8833fcd9933472eac2  $temp/code.tar.gz" | sha256sum -c -
  mkdir "$temp/code"
  tar xzf "$temp/code.tar.gz" --strip-components=1 -C "$temp/code"
  mv -T "$temp/code" .tools/vscode-desktop
fi
if [[ ! -x .tools/screen/usr/bin/Xvfb && -z ${XVFB:-} ]] && ! command -v Xvfb >/dev/null; then
  grep -q '^VERSION_CODENAME=trixie' /etc/os-release || { echo 'Install Xvfb with your system package manager.' >&2; exit 1; }
  curl -fsSL https://deb.debian.org/debian/pool/main/x/xorg-server/xvfb_21.1.16-1.3+deb13u4_amd64.deb -o "$temp/screen.deb"
  echo "893d87bf159b6de077a929fc796a73c39f837d45310b2076e3eeebebb80552b6  $temp/screen.deb" | sha256sum -c -
  dpkg-deb -x "$temp/screen.deb" "$temp/screen"
  mv -T "$temp/screen" .tools/screen
fi
for tool in xauth xkbcomp; do command -v "$tool" >/dev/null || { echo "Install $tool" >&2; exit 1; }; done
