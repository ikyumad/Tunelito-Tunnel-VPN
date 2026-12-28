#!/usr/bin/env bash
# Tunelito — prepara o Ubuntu do WSL2: systemd, NetworkManager, CLI oficial do
# Proton VPN e o proxy SOCKS preso ao tunel do Proton.
# Uso (como root, dentro do WSL):  bash setup_proton_wsl.sh
# Codigo de saida 42 = systemd acabou de ser ativado; rode "wsl --shutdown" e
# execute o script de novo.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
  SUDO="sudo"
else
  SUDO=""
fi

# 1) systemd
if [ "$(ps -p 1 -o comm= 2>/dev/null || true)" != "systemd" ]; then
  echo "[1/6] Ativando systemd no WSL..."
  if ! grep -q '^systemd=true' /etc/wsl.conf 2>/dev/null; then
    if grep -q '^\[boot\]' /etc/wsl.conf 2>/dev/null; then
      $SUDO sed -i '/^\[boot\]/a systemd=true' /etc/wsl.conf
    else
      printf '\n[boot]\nsystemd=true\n' | $SUDO tee -a /etc/wsl.conf >/dev/null
    fi
  fi
  echo "SYSTEMD_ENABLED"
  exit 42
fi
echo "[1/6] systemd OK."

# 2) pacotes basicos
echo "[2/6] Instalando dependencias (curl, wget, network-manager, gnome-keyring...)..."
$SUDO apt-get update -y
$SUDO apt-get install -y \
  curl wget ca-certificates gnome-keyring network-manager dbus-x11 iproute2 tar

# 3) NetworkManager (dependencia obrigatoria do CLI do Proton)
echo "[3/6] Configurando NetworkManager (eth0 fora do NM para nao conflitar com o WSL)..."
$SUDO mkdir -p /etc/NetworkManager/conf.d
if [ ! -f /etc/NetworkManager/conf.d/wsl.conf ]; then
  $SUDO tee /etc/NetworkManager/conf.d/wsl.conf >/dev/null <<'EOF'
[keyfile]
unmanaged-devices=interface-name:eth0
EOF
fi
$SUDO systemctl enable --now NetworkManager
$SUDO systemctl restart NetworkManager
sleep 2
nmcli -t -f RUNNING general 2>/dev/null || true

# 3b) polkit: no WSL2 a sessao do logind nao tem seat, entao o polkit nega ao
# usuario comum adicionar conexoes no NetworkManager ("Insufficient privileges").
# O CLI do Proton VPN sempre cria uma conexao temporaria de kill switch ao
# conectar; esta regra permite ao grupo sudo gerenciar conexoes do NetworkManager.
echo "[3b/6] Configurando regra do polkit para o NetworkManager..."
$SUDO mkdir -p /etc/polkit-1/rules.d
$SUDO tee /etc/polkit-1/rules.d/50-proton-vpn-nm.rules >/dev/null <<'EOF'
polkit.addRule(function(action, subject) {
    if (action.id.indexOf("org.freedesktop.NetworkManager.") === 0 &&
        subject.isInGroup("sudo")) {
        return polkit.Result.YES;
    }
});
EOF
$SUDO chmod 644 /etc/polkit-1/rules.d/50-proton-vpn-nm.rules
$SUDO systemctl restart polkit

# 4) CLI oficial do Proton VPN (repositorio oficial)
echo "[4/6] Instalando o CLI oficial do Proton VPN..."
cd /tmp
if ! command -v protonvpn >/dev/null 2>&1; then
  wget -q -O protonvpn-stable-release_1.0.10_all.deb \
    https://repo.protonvpn.com/debian/dists/stable/main/binary-all/protonvpn-stable-release_1.0.10_all.deb
  echo "c8a9fffb4ebdd63db08ce7f11c9b0ac394064ae6a210feb9ab63a0f7d8d060a7  protonvpn-stable-release_1.0.10_all.deb" | sha256sum --check -
  $SUDO dpkg -i ./protonvpn-stable-release_1.0.10_all.deb
  $SUDO apt-get update -y
  if apt-cache show proton-vpn-cli >/dev/null 2>&1; then
    $SUDO apt-get install -y proton-vpn-cli
  else
    $SUDO apt-get install -y proton-vpn-gnome-desktop
  fi
fi
if command -v protonvpn >/dev/null 2>&1; then
  echo "protonvpn encontrado em: $(command -v protonvpn)"
else
  echo "AVISO: comando protonvpn nao encontrado. Veja a saida da instalacao acima."
fi

# 5) sing-box (proxy SOCKS preso a interface do tunel)
echo "[5/6] Instalando sing-box (proxy SOCKS)..."
if [ ! -x /usr/local/bin/sing-box ]; then
  cd /tmp
  wget -q -O sing-box.tar.gz \
    https://github.com/SagerNet/sing-box/releases/download/v1.14.11/sing-box-1.14.11-linux-amd64.tar.gz
  tar -xzf sing-box.tar.gz
  $SUDO install -m 0755 sing-box-1.14.11-linux-amd64/sing-box /usr/local/bin/sing-box
fi
/usr/local/bin/sing-box version | head -1

# 6) servico systemd do proxy
echo "[6/6] Criando o servico proton-socks..."
$SUDO mkdir -p /opt/proton-socks
$SUDO tee /opt/proton-socks/run_proxy.sh >/dev/null <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
# Interface do tunel do Proton: proton0 (WireGuard). Exclui as interfaces dummy
# do kill switch/leak protection (pvpnksintrf0, ipv6leakintrf0).
IFACE="$(ip -o link show up | awk -F': ' '{print $2}' | grep -E '^(proton|tun|wg)' | grep -v -E 'killswitch|ipv6leak|ksintrf' | head -1 || true)"
if [ -z "$IFACE" ]; then
  echo "Tunel do Proton VPN nao esta ativo (interface proton*/tun*/wg* ausente)." >&2
  exit 1
fi
# MTU do tunel: o eth0 do WSL pode herdar um MTU menor do Windows (1420 com o
# app Proton VPN do Windows conectado, 1280 com Tailscale/VPN no Windows). O
# WireGuard do Proton encapsula cada pacote com mais 60/80 bytes; se o proton0
# ficar com MTU igual ou maior que o eth0, os pacotes grandes (TLS, paginas)
# nao cabem no caminho. MTU = eth0 - 80, no maximo 1340 e no minimo 1000 (o
# WireGuard aceita MTU abaixo de 1280).
ETH_MTU="$(cat /sys/class/net/eth0/mtu 2>/dev/null || echo 1500)"
MTU=$((ETH_MTU - 80))
[ "$MTU" -gt 1340 ] && MTU=1340
[ "$MTU" -lt 1000 ] && MTU=1000
ip link set dev "$IFACE" mtu "$MTU" 2>/dev/null || true
cat > /opt/proton-socks/sing-box.json <<JSON
{
  "log": {"level": "info", "output": "/var/log/proton-socks.log", "timestamp": true},
  "inbounds": [{"type": "socks", "tag": "socks-in", "listen": "0.0.0.0", "listen_port": 10808}],
  "outbounds": [{"type": "direct", "tag": "direct", "bind_interface": "$IFACE"}],
  "route": {"final": "direct"}
}
JSON
exec /usr/local/bin/sing-box run -c /opt/proton-socks/sing-box.json
EOF
$SUDO chmod +x /opt/proton-socks/run_proxy.sh
$SUDO tee /etc/systemd/system/proton-socks.service >/dev/null <<'EOF'
[Unit]
Description=Proxy SOCKS5 preso ao tunel do Proton VPN (WSL2)
After=network-online.target NetworkManager.service
Wants=network-online.target
StartLimitIntervalSec=0

[Service]
Type=simple
ExecStart=/opt/proton-socks/run_proxy.sh
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
$SUDO systemctl daemon-reload
$SUDO systemctl enable proton-socks.service

# 7) MTU do tunel sempre que o proton0 sobe (NetworkManager dispatcher) e
# variaveis do keyring no perfil do usuario do WSL.
echo "[6b/6] Ajustando o MTU do tunel e o keyring do CLI..."
$SUDO tee /etc/NetworkManager/dispatcher.d/50-proton-mtu >/dev/null <<'EOF'
#!/usr/bin/env bash
# Ajusta o MTU do tunel do Proton para caber no caminho do WSL (eth0).
IFACE="$1"
ACTION="$2"
case "$IFACE" in proton*|tun*|wg*) ;; *) exit 0 ;; esac
case "$ACTION" in up|vpn-up) ;; *) exit 0 ;; esac
ETH_MTU="$(cat /sys/class/net/eth0/mtu 2>/dev/null || echo 1500)"
MTU=$((ETH_MTU - 80))
[ "$MTU" -gt 1340 ] && MTU=1340
[ "$MTU" -lt 1000 ] && MTU=1000
ip link set dev "$IFACE" mtu "$MTU" 2>/dev/null || true
exit 0
EOF
$SUDO chmod 755 /etc/NetworkManager/dispatcher.d/50-proton-mtu

WSL_USER_HOME="$(getent passwd tunelito | cut -d: -f6 || true)"
if [ -n "$WSL_USER_HOME" ] && [ -d "$WSL_USER_HOME" ]; then
  if ! grep -q 'PROTON_LOADER_OVERRIDES' "$WSL_USER_HOME/.profile" 2>/dev/null; then
    printf '\nexport PROTON_LOADER_OVERRIDES=keyring=json\nexport PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring\n' >> "$WSL_USER_HOME/.profile"
  fi
  $SUDO chown tunelito:tunelito "$WSL_USER_HOME/.profile" 2>/dev/null || true
fi

echo "SETUP_OK"
