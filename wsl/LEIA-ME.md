# Tunelito — lado Linux (WSL2/Ubuntu)

O **assistente do Tunelito** faz tudo isto automaticamente na primeira execução. Este documento
explica o que ele faz e como repetir os passos manualmente, se precisar.

## O que o assistente configura

1. **WSL2** (`wsl --install --no-distribution`) e **Ubuntu** (`wsl --install -d Ubuntu --no-launch`).
2. Um usuário Linux (padrão `tunelito`, no grupo `sudo`) e o `systemd` ativado em `/etc/wsl.conf`.
3. O script [`setup_proton_wsl.sh`](setup_proton_wsl.sh), que instala:
   - dependências (`curl`, `wget`, `ca-certificates`, `gnome-keyring`, `network-manager`,
     `dbus-x11`, `iproute2`, `tar`);
   - o **CLI oficial do Proton VPN** (`proton-vpn-cli`) a partir do repositório oficial da Proton;
   - uma regra de **polkit** (`/etc/polkit-1/rules.d/50-proton-vpn-nm.rules`) para o NetworkManager
     funcionar no WSL2 (sem seat do logind);
   - o **sing-box** (linux-amd64, v1.14.11) em `/usr/local/bin/sing-box` e o serviço systemd
     **`proton-socks`** (`/opt/proton-socks/run_proxy.sh`), um proxy SOCKS5 em `0.0.0.0:10808`
     preso à interface do túnel do Proton (`proton0`).
4. O **login** no CLI do Proton (`protonvpn signin <email> --totp`) com a sessão guardada no
   backend JSON (`PROTON_LOADER_OVERRIDES=keyring=json`), para não depender do gnome-keyring depois
   que o WSL reinicia. O assistente conversa com o CLI por um pseudo-terminal
   ([`signin_pty.py`](signin_pty.py)) e pede o código de 2FA ou a verificação no navegador quando
   o Proton solicita.
5. A **conexão** (`protonvpn connect`) e o teste do proxy SOCKS.

## Repetir manualmente (dentro do Ubuntu)

```bash
# 1) preparar (como root); se pedir systemd, rode "wsl --shutdown" no Windows e repita
sudo bash /caminho/para/wsl/setup_proton_wsl.sh

# 2) entrar no Proton (a senha é digitada por você e não aparece na tela)
PROTON_LOADER_OVERRIDES=keyring=json protonvpn signin SEU_EMAIL_PROTON

# 3) conectar e testar
PROTON_LOADER_OVERRIDES=keyring=json protonvpn connect
systemctl status proton-socks --no-pager
curl -s -m 20 --socks5-hostname 127.0.0.1:10808 https://api.ipify.org
```

Para desligar o túnel e o proxy dentro do WSL:

```bash
bash /caminho/para/wsl/desligar.sh
```

## Observações

- O app Proton VPN do **Windows** precisa ficar desconectado enquanto o Tunelito estiver ligado.
- O proxy SOCKS é preso à interface do túnel (`bind_interface`): se o túnel do Proton cair, o
  proxy para de funcionar em vez de vazar tráfego direto.
- O `sing-box` usado no WSL é o binário oficial linux-amd64 v1.14.11 (GPL-3.0); veja
  [`../THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md).
- Se a sessão do Proton expirar, abra o assistente do Tunelito (**Abrir assistente**) e entre de
  novo.
