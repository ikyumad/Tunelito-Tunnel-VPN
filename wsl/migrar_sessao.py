"""Copia a sessão do Proton VPN do gnome-keyring para o backend JSON do CLI (sem prompt de senha)."""
import base64
import json
import os
import sys

from keyring.backends import SecretService


def main() -> int:
    b = SecretService.Keyring()
    idx_raw = b.get_password("Proton", "proton-sso-accounts")
    if not idx_raw:
        print("NO_SESSION")
        return 1
    idx = json.loads(idx_raw)
    outdir = os.path.expanduser("~/.config/Proton")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "keyring-proton-sso-accounts.json"), "w", encoding="utf-8") as f:
        json.dump(idx, f)
    n = 0
    for acct in idx:
        enc = base64.b32encode(acct.lower().encode()).decode().rstrip("=").lower()
        key = "proton-sso-account-" + enc
        v = b.get_password("Proton", key)
        if v:
            with open(os.path.join(outdir, f"keyring-{key}.json"), "w", encoding="utf-8") as f:
                json.dump(json.loads(v), f)
            n += 1
    print(f"MIGRATED {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
