# Avisos de terceiros / Third-party notices

O **Tunelito** é distribuído sob a **GNU General Public License v3.0** (veja [`LICENSE`](LICENSE)).
Ele usa e redistribui os seguintes componentes de terceiros:

## sing-box 1.14.11

- Projeto: <https://github.com/SagerNet/sing-box> — documentação: <https://sing-box.sagernet.org/>
- Licença: **GNU General Public License v3.0** (veja o texto em [`LICENSE`](LICENSE)).
- Uso no Tunelito:
  - **Windows**: o binário oficial `sing-box.exe` (windows-amd64, v1.14.11) é renomeado para
    `tunelito-tunnel.exe` e recebe um recurso de versão/ícone do Tunelito (o código não é alterado).
    Ele é iniciado pelo `Tunelito.exe --watchdog` para criar o adaptador TUN e rotear apenas os
    aplicativos marcados.
  - **WSL2/Ubuntu**: o binário oficial `sing-box` (linux-amd64, v1.14.11) é instalado em
    `/usr/local/bin/sing-box` pelo script `wsl/setup_proton_wsl.sh` e roda como o serviço
    `proton-socks` (proxy SOCKS5 preso à interface do túnel do Proton VPN).
- Código-fonte correspondente: <https://github.com/SagerNet/sing-box/tree/v1.14.11>
  (o binário distribuído é o release oficial sem modificações de código; apenas o nome do arquivo
  e os recursos de versão/ícone do executável do Windows foram alterados).

## Proton VPN CLI (Linux)

- Projeto: <https://protonvpn.com/support/linux-vpn-setup/> (pacote oficial `proton-vpn-cli` do
  repositório da Proton).
- Licença: **GPL-3.0** (veja <https://github.com/ProtonVPN/linux-cli>).
- Uso no Tunelito: instalado dentro do WSL2/Ubuntu pelo script `wsl/setup_proton_wsl.sh` a partir
  do repositório oficial da Proton. O Tunelito não redistribui nem modifica o CLI.

## Python, Tkinter, Pillow e PyInstaller

- **Python** (<https://www.python.org/>, PSF License) e **Tcl/Tk** (BSD-style) são empacotados
  pelo PyInstaller dentro do `Tunelito.exe`.
- **Pillow** (<https://python-pillow.org/>, MIT-CMU License) é usado para desenhar a interface.
- **PyInstaller** (<https://pyinstaller.org/>, GPL-2.0 com exceção para bootloader) é usado apenas
  no build; o bootloader é empacotado no executável.

## Bandeirinhas

- As imagens em `assets/flags/` foram derivadas de bandeiras do <https://flagcdn.com/> (domínio
  público / CC0) e normalizadas com Pillow.

## Ícone e logotipo

- O tatu-bola e a logotipo do **Tunelito** são arte original do projeto (GPL-3.0).
