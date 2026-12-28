"""Forca o CLI do Proton VPN a usar WireGuard (protocolo que funciona no WSL2).

O CLI 7.0.0 passou a escolher "protun-smart" por padrao para contas gratis
quando a flag LinuxProtunDefaultForFree esta ligada para a conta. No WSL2 o
plugin protun conecta e cai em seguida (DeviceDisconnected), e a interface do
tunel (proton0) nunca aparece. Gravar "protocol": "wireguard" em
~/.config/Proton/VPN/settings.json faz o CLI usar o WireGuard, que funciona.
As outras configuracoes do arquivo (kill-switch, ipv6 etc.) sao preservadas.
"""
import json
import os
import sys


def main() -> int:
    path = os.path.expanduser("~/.config/Proton/VPN/settings.json")
    data = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            data = loaded
    except Exception:
        data = {}
    if data.get("protocol") == "wireguard":
        print("PROTOCOL_ALREADY_WIREGUARD")
        return 0
    data["protocol"] = "wireguard"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    os.replace(tmp, path)
    print("PROTOCOL_SET_WIREGUARD")
    return 0


if __name__ == "__main__":
    sys.exit(main())
