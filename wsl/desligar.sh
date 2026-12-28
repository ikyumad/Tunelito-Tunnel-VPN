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

# Limpa sobras do kill switch (conexoes e interfaces). Se ficarem para tras, o
# proximo "protonvpn connect" pode falhar com timeout de 10s no CLI.
echo "Limpando sobras do kill switch..."
for con in pvpn-killswitch-ipv6 pvpn-killswitch-ipv6-perm pvpn-killswitch pvpn-killswitch-perm; do
  sudo nmcli con delete "$con" >/dev/null 2>&1 || true
done
for iface in ipv6leakintrf0 ipv6leakintrf1 pvpnksintrf0 pvpnksintrf1 proton0 dummy0; do
  sudo ip link del "$iface" >/dev/null 2>&1 || true
done

echo "Pronto. O tunel do Proton e o proxy foram desligados."
