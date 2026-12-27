#!/usr/bin/env bash
# Tunelito — desliga o proxy SOCKS e desconecta o Proton VPN dentro do WSL2.
# Rode DENTRO do Ubuntu (WSL).
set -euo pipefail

echo "Parando o proxy SOCKS..."
sudo systemctl stop proton-socks.service || true

echo "Desconectando o Proton VPN..."
if command -v protonvpn >/dev/null 2>&1; then
  PROTON_LOADER_OVERRIDES=keyring=json PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring protonvpn disconnect || true
fi

echo "Pronto. O tunel do Proton e o proxy foram desligados."
