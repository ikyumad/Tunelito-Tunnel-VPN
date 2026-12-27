# Tunelito — Proton VPN

[Português (Brasil)](#português-brasil) · [English](#english)

Ferramenta simples para Windows 11 que usa o **Proton VPN somente nos aplicativos marcados**.
Exemplo: marque o **Microsoft Edge** e ligue o VPN → só o tráfego do Edge passa pelo Proton VPN;
o resto do computador continua na conexão normal.

---

## Português (Brasil)

### O que é

O **Tunelito** é um aplicativo de bandeja/janela para Windows 11 que cria um túnel dividido por
aplicativo:

- **Modo WSL2 Proton (grátis)** (padrão): o CLI oficial do Proton VPN roda dentro do WSL2 (Ubuntu)
  e um proxy SOCKS5 local (sing-box) preso à interface do túnel do Proton é usado só pelos apps
  marcados. Funciona com o plano **Free** do Proton VPN.
- **Modo WireGuard .conf (Plus)**: usa um arquivo `.conf` WireGuard baixado da conta Proton VPN
  (plano pago) para os apps marcados.

A janela lista os aplicativos instalados e em execução com interruptores, tem botão
**LIGAR VPN / DESLIGAR VPN**, tema claro/escuro, 20 idiomas e um **watchdog de fail-open**: se o
túnel cair, o processo do túnel fechar, o app for encerrado ou o Windows reiniciar, os aplicativos
voltam para a conexão normal em vez de ficar sem internet. O **X** esconde o Tunelito na bandeja
do sistema; para encerrar de vez, use o botão direito no ícone → **Sair**.

### Instalação (usuário final)

1. Baixe e execute `Tunelito-Setup-1.0.0.exe` (Windows 11 x64).
2. Siga o instalador (ele cria os atalhos **Tunelito** na Área de Trabalho e no Menu Iniciar e a
   tarefa agendada elevada que evita o UAC a cada uso).
3. Na primeira vez, o **assistente** abre e configura tudo sozinho, sem terminal:
   - instala o **WSL2** e o **Ubuntu** (pode pedir permissão de administrador e reiniciar o Windows);
   - prepara o Ubuntu (pacotes, NetworkManager, regra do polkit, CLI oficial do Proton VPN e o
     proxy SOCKS);
   - pede o **e-mail e a senha do Proton VPN** numa janela do próprio assistente (a senha é usada
     só para entrar no CLI oficial dentro do WSL e não é guardada pelo Tunelito);
   - conecta o Proton VPN e testa o proxy.
4. Quando o status ficar **"Pronto — Proton conectado (servidor, IP)"**, marque os aplicativos
   (ex.: Microsoft Edge, Capy) e clique em **LIGAR VPN**.

O app Proton VPN do Windows deve ficar **desconectado** enquanto o Tunelito estiver em uso (o
Tunelito desconecta o app do Windows automaticamente ao abrir; se não conseguir, avisa e oferece o
botão **Desconectar Proton VPN**).

### Onde ficam os arquivos

| O quê | Onde |
|---|---|
| Programa | `%ProgramFiles%\Tunelito\` (`Tunelito.exe`, `bin\tunelito-tunnel.exe`, `_internal\`) |
| Dados (config, logs, runtime) | `%LOCALAPPDATA%\Tunelito\` |
| Atalhos | Área de Trabalho e Menu Iniciar → **Tunelito** |
| Tarefa agendada | **Tunelito** (executa `Tunelito.exe` com privilégios elevados) |

Para desinstalar: **Configurações → Aplicativos → Aplicativos instalados → Tunelito → Desinstalar**
(ou o atalho **Desinstalar Tunelito** no Menu Iniciar). A desinstalação remove a tarefa agendada,
os atalhos e os dados em `%LOCALAPPDATA%\Tunelito`. O Ubuntu/WSL não é removido.

### Gerenciador de Tarefas

O Tunelito aparece como **Tunelito** no Gerenciador de Tarefas (não como "Python"):

- `Tunelito.exe` — janela/bandeja (interface gráfica);
- `Tunelito.exe --watchdog ...` — o watchdog roda no **mesmo executável**, então o Gerenciador
  agrupa os dois processos como **Tunelito**;
- `tunelito-tunnel.exe` — o sing-box empacotado é renomeado e recebe os metadados/ícone do
  Tunelito (também aparece como **Tunelito**);
- o executável tem metadados de versão (`ProductName`/`FileDescription` **Tunelito**,
  `CompanyName` **Tunelito**, versão `1.0.0.0`) e o ícone do tatu-bola, visíveis nas
  propriedades do arquivo, em **Aplicativos instalados** e no Gerenciador de Tarefas.

### Como funciona

- O **watchdog** (`Tunelito.exe --watchdog`) inicia o `tunelito-tunnel.exe` (sing-box) dentro de um
  *Job Object* do Windows com `KILL_ON_JOB_CLOSE` e verifica a saúde do túnel a cada 5 segundos
  (teste de latência pelo endpoint WireGuard no modo WireGuard; teste do proxy SOCKS no modo WSL2).
  No modo WSL2 ele também desliga se o app Proton VPN do Windows aparecer conectado.
- O sing-box cria um adaptador TUN (`CapySplitTun`) que captura o tráfego e regras por
  **nome do processo** (`process_name`): conexões dos apps marcados vão para o túnel (SOCKS ou
  WireGuard); as demais vão para a saída **direct** presa à interface física (Ethernet/Wi-Fi).
- DNS por aplicativo: apps marcados resolvem nomes pelo DNS do túnel; os demais usam o DNS local.
- Endereços da rede local, loopback, a sub-rede do WSL e o IP do servidor WireGuard ficam fora do
  TUN.
- **Fail-open**: o sing-box é encerrado (e o TUN removido pelo Windows, restaurando as rotas
  normais) quando o túnel para de responder (3 falhas seguidas), o processo do sing-box fecha
  sozinho, a janela da ferramenta fecha ou o watchdog é encerrado (o Job Object mata o sing-box
  junto), o tempo máximo configurado expira ou o Windows reinicia.
- O app Proton VPN não é alterado: no modo WireGuard a ferramenta só usa o arquivo `.conf` que você
  forneceu; no modo WSL2 ela só conversa com o proxy SOCKS local.

### Interface, bandeja, tema e idiomas

- **Janela**: cabeçalho com a logotipo **Tunelito**, botão de idioma (globo + bandeira + nome) e
  botão de tema (lua/sol). Cartão de status com pílula (**Desligado / Preparando... / Ligado /
  Atenção**), chips (túnel ativo/inativo + interface física, apps no túnel), botão grande
  **LIGAR VPN / DESLIGAR VPN**, linha de detalhe e botões **Tentar de novo / Reconectar / Abrir
  assistente** quando necessário. Cartão **Aplicativos** com busca, **Atualizar**, **Adicionar
  app**, lista com ícone extraído do `.exe`, nome, executável, pílula **Em execução** e
  interruptor. Cartão **Registro** com log colorido e botão **Avançado**.
- **Cantos arredondados** desenhados com Pillow em supersampling 4× e animações suaves de
  hover/press/switch.
- **Bandeja do sistema**: ícone do tatu-bola (Win32 `Shell_NotifyIcon`). O **X** esconde a janela
  na bandeja; clique reabre; botão direito → **Abrir Tunelito** / **Sair**. Instância única.
- **Tema claro/escuro** e **20 idiomas** (Português (Brasil), English, 简体中文, हिन्दी, Español,
  Français, العربية, বাংলা, Русский, اردو, Bahasa Indonesia, Deutsch, 日本語, Kiswahili, Türkçe,
  Tiếng Việt, 한국어, Italiano, فارسی, ไทย). As traduções ficam em `locales/<código>.json`.
  O assistente de primeiro uso também está traduzido nos 20 idiomas.
- **Limitação de RTL**: árabe, persa e urdu aparecem traduzidos, mas o layout continua LTR.

### Modo WireGuard .conf (Plus)

1. Entre em <https://account.protonvpn.com> com a conta do Proton VPN (plano pago).
2. Vá em **Downloads → WireGuard configuration**, escolha um servidor e clique em **Create**.
3. Baixe o arquivo `.conf`.
4. Na ferramenta, abra **Avançado**, escolha o modo **WireGuard .conf (Plus)**, clique em
   **Escolher arquivo .conf...** e selecione o arquivo (ele é copiado para
   `%LOCALAPPDATA%\Tunelito\config\proton.conf`).

> O arquivo `.conf` contém a chave privada da sua conexão WireGuard. Não compartilhe nem envie
> esse arquivo para ninguém.

### Compilar a partir do código

Requisitos: Windows 11 x64, Python 3.11+ (testado com 3.13), Pillow, PyInstaller 6 e
[Inno Setup 6](https://jrsoftware.org/isinfo.php) (para o instalador).

```powershell
python -m pip install --user pillow pyinstaller
python scripts/build.py              # gera dist\Tunelito\ (Tunelito.exe + tunelito-tunnel.exe + docs)
python scripts/build.py --installer  # gera tambem dist\Tunelito-Setup-1.0.0.exe
```

O build baixa o release oficial do **sing-box 1.14.11** (com verificação de SHA-256) e o
**rcedit**, renomeia o sing-box para `tunelito-tunnel.exe` e aplica o ícone/metadados do Tunelito.
O `Tunelito.exe` é gerado com PyInstaller (`--onedir --windowed`), com o arquivo de versão
`build/version_info.txt` e o ícone `assets/icon.ico`.

Para rodar direto do código (modo desenvolvimento, precisa de Python + Pillow):

```powershell
python vpn_por_app.py
```

Estrutura do projeto:

```
vpn_por_app.py        interface gráfica (Tk + Pillow), bandeja, watchdog, wizard
wizard.py             assistente de primeiro uso (WSL2/Ubuntu/Proton CLI/login)
motor.py              rede, config WireGuard/sing-box, apps, caminhos (dev vs exe)
preparo.py            preparo automático do WSL2/Proton, login via pty, proxy
watchdog.py           watchdog fail-open (roda como Tunelito.exe --watchdog)
i18n.py               traduções (20 idiomas)
proton_ctl.ps1        desconecta o app Proton VPN do Windows via UI Automation
abrir_vpn.vbs         atalho → tarefa agendada Tunelito (sem UAC por uso)
instalar_atalhos.ps1  registra a tarefa agendada Tunelito
assets/               ícone (18 frames), logotipo, bandeiras, gerador de ícones
locales/              traduções (pt_BR, en, ... 20 idiomas)
wsl/                  setup do Ubuntu (systemd, Proton CLI, proxy SOCKS), login pty
installer/            script do Inno Setup
scripts/build.py      build do exe, do tunelito-tunnel.exe e do instalador
build/version_info.txt  metadados de versão do Tunelito.exe
```

### Solução de problemas

- **O assistente não instala o WSL2 / pede reinício**: reinicie o Windows e abra o Tunelito de
  novo; o assistente continua de onde parou.
- **Login do Proton falhou**: confira e-mail e senha; se a conta tiver verificação em duas etapas,
  digite o código do aplicativo autenticador (ou código de recuperação) quando o assistente pedir.
  Se o Proton pedir verificação no navegador, abra o link e clique em **Já verifiquei**.
- **O app Proton VPN do Windows está conectado**: desconecte-o (ou use o botão **Desconectar
  Proton VPN** em **Avançado**); o modo WSL2 exige o app do Windows desconectado.
- **Proxy SOCKS não responde**: clique em **Reconectar**; se continuar, abra o assistente e rode
  **Configurar tudo automaticamente** de novo.
- **Logs**: `%LOCALAPPDATA%\Tunelito\logs\app.log`, `watchdog.log` e `sing-box.log`.

### Limitações conhecidas

- Windows 11 x64 apenas (o TUN usa o driver wintun embutido no sing-box).
- O modo WSL2 depende do WSL2 + Ubuntu e do CLI oficial do Proton VPN (instalados pelo
  assistente); o plano Free do Proton VPN funciona, mas a velocidade depende dos servidores Free.
- O app Proton VPN do Windows precisa ficar desconectado durante o uso.
- O layout não é invertido para idiomas RTL (árabe, persa, urdu).

### Avisos legais

- O **Tunelito** é um projeto independente e **não é afiliado, patrocinado ou endossado pela
  Proton AG**. "Proton", "Proton VPN" e os logotipos da Proton são marcas registradas da Proton AG.
- O Tunelito **não fornece nem compartilha contas do Proton VPN**: ele usa a **conta do próprio
  usuário** (o plano **Free** funciona no modo WSL2) e o CLI oficial do Proton VPN para Linux,
  instalado a partir do repositório oficial da Proton dentro do WSL2.
- O Tunelito não burla limites, anúncios, assinaturas nem termos de uso do Proton VPN; ele apenas
  encaminha o tráfego dos aplicativos escolhidos pelo túnel do Proton VPN ao qual o usuário já tem
  acesso.
- O **sing-box** empacotado é distribuído sob **GPL-3.0**; veja [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).
- O uso do Tunelito é de responsabilidade do usuário e deve respeitar os termos de serviço do
  Proton VPN e a legislação aplicável.

### Licença

**GNU General Public License v3.0** — veja [`LICENSE`](LICENSE). Avisos de terceiros (sing-box,
Proton VPN CLI, Python/Tk/Pillow/PyInstaller, bandeiras) em
[`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).

---

## English

### What it is

**Tunelito** is a Windows 11 tray/window app that routes **only the selected applications**
through Proton VPN:

- **WSL2 Proton mode (free)** (default): the official Proton VPN CLI runs inside WSL2 (Ubuntu) and
  a local SOCKS5 proxy (sing-box) bound to the Proton tunnel interface is used only by the selected
  apps. Works with the Proton VPN **Free** plan.
- **WireGuard .conf mode (Plus)**: uses a WireGuard `.conf` file downloaded from your Proton VPN
  account (paid plan) for the selected apps.

The window lists installed and running apps with switches, has a **CONNECT / DISCONNECT VPN**
button, light/dark theme, 20 languages and a **fail-open watchdog**: if the tunnel drops, the
tunnel process exits, the app is closed or Windows restarts, the apps fall back to the normal
connection instead of losing internet. The **X** hides Tunelito to the system tray; right-click the
tray icon → **Exit** to quit.

### Installation (end user)

1. Download and run `Tunelito-Setup-1.0.0.exe` (Windows 11 x64).
2. Follow the installer (it creates the **Tunelito** Desktop/Start Menu shortcuts and the elevated
   scheduled task that avoids UAC on every launch).
3. On first run, the **wizard** sets everything up without a terminal:
   - installs **WSL2** and **Ubuntu** (may ask for administrator permission and restart Windows);
   - prepares Ubuntu (packages, NetworkManager, polkit rule, official Proton VPN CLI and the SOCKS
     proxy);
   - asks for your **Proton VPN email and password** in a wizard dialog (the password is used only
     to sign in to the official CLI inside WSL and is not stored by Tunelito);
   - connects Proton VPN and tests the proxy.
4. When the status shows **"Ready — Proton connected (server, IP)"**, select the apps (e.g.,
   Microsoft Edge, Capy) and click **CONNECT VPN**.

Keep the Windows Proton VPN app **disconnected** while Tunelito is in use (Tunelito disconnects it
automatically on startup; if it cannot, it warns and offers the **Disconnect Proton VPN** button).

### Files

| What | Where |
|---|---|
| Program | `%ProgramFiles%\Tunelito\` (`Tunelito.exe`, `bin\tunelito-tunnel.exe`, `_internal\`) |
| Data (config, logs, runtime) | `%LOCALAPPDATA%\Tunelito\` |
| Shortcuts | Desktop and Start Menu → **Tunelito** |
| Scheduled task | **Tunelito** (runs `Tunelito.exe` elevated) |

Uninstall via **Settings → Apps → Installed apps → Tunelito → Uninstall** (or the **Uninstall
Tunelito** Start Menu shortcut). Uninstall removes the scheduled task, shortcuts and the data in
`%LOCALAPPDATA%\Tunelito`. Ubuntu/WSL is not removed.

### Task Manager

Tunelito shows up as **Tunelito** in Task Manager (not as "Python"):

- `Tunelito.exe` — window/tray (GUI);
- `Tunelito.exe --watchdog ...` — the watchdog runs in the **same executable**, so Task Manager
  groups both processes as **Tunelito**;
- `tunelito-tunnel.exe` — the bundled sing-box is renamed and carries Tunelito's metadata/icon
  (also shows as **Tunelito**);
- the executable has version metadata (`ProductName`/`FileDescription` **Tunelito**,
  `CompanyName` **Tunelito**, version `1.0.0.0`) and the armadillo icon, visible in file
  properties, **Installed apps** and Task Manager.

### How it works

- The **watchdog** (`Tunelito.exe --watchdog`) starts `tunelito-tunnel.exe` (sing-box) inside a
  Windows *Job Object* with `KILL_ON_JOB_CLOSE` and checks tunnel health every 5 seconds (latency
  test through the WireGuard endpoint in WireGuard mode; SOCKS proxy test in WSL2 mode). In WSL2
  mode it also stops if the Windows Proton VPN app becomes connected.
- sing-box creates a TUN adapter (`CapySplitTun`) that captures traffic and applies per-process
  rules (`process_name`): selected apps go through the tunnel (SOCKS or WireGuard); everything
  else goes to the **direct** outbound bound to the physical interface (Ethernet/Wi-Fi).
- Per-app DNS: selected apps resolve names through the tunnel DNS; others use the local DNS.
- LAN addresses, loopback, the WSL subnet and the WireGuard server IP are excluded from the TUN.
- **Fail-open**: sing-box is terminated (and the TUN removed by Windows, restoring normal routes)
  when the tunnel stops responding (3 consecutive failures), the sing-box process exits on its own,
  the tool window closes or the watchdog is terminated (the Job Object kills sing-box with it), the
  configured max session time expires, or Windows restarts.
- The Proton VPN app is not modified: WireGuard mode only uses the `.conf` file you provide; WSL2
  mode only talks to the local SOCKS proxy.

### Build from source

Requirements: Windows 11 x64, Python 3.11+ (tested with 3.13), Pillow, PyInstaller 6 and
[Inno Setup 6](https://jrsoftware.org/isinfo.php) (for the installer).

```powershell
python -m pip install --user pillow pyinstaller
python scripts/build.py              # builds dist\Tunelito\ (Tunelito.exe + tunelito-tunnel.exe + docs)
python scripts/build.py --installer  # also builds dist\Tunelito-Setup-1.0.0.exe
```

The build downloads the official **sing-box 1.14.11** release (SHA-256 verified) and **rcedit**,
renames sing-box to `tunelito-tunnel.exe` and applies Tunelito's icon/metadata. `Tunelito.exe` is
built with PyInstaller (`--onedir --windowed`) using `build/version_info.txt` and
`assets/icon.ico`.

### Legal notices

- **Tunelito** is an independent project and is **not affiliated with, sponsored or endorsed by
  Proton AG**. "Proton", "Proton VPN" and Proton logos are trademarks of Proton AG.
- Tunelito **does not provide or share Proton VPN accounts**: it uses the **user's own Proton
  account** (the **Free** plan works in WSL2 mode) and the official Proton VPN Linux CLI, installed
  from Proton's official repository inside WSL2.
- Tunelito does not bypass Proton VPN limits, ads, subscriptions or terms of service; it only
  routes the selected applications through the Proton VPN tunnel the user already has access to.
- The bundled **sing-box** is distributed under **GPL-3.0**; see [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).
- Use of Tunelito is the user's responsibility and must respect Proton VPN's terms of service and
  applicable law.

### License

**GNU General Public License v3.0** — see [`LICENSE`](LICENSE). Third-party notices (sing-box,
Proton VPN CLI, Python/Tk/Pillow/PyInstaller, flags) in
[`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).
