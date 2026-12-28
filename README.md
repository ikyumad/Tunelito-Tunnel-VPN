# Tunelito — Proton VPN só nos aplicativos que você escolher

[![Licença: GPL-3.0](https://img.shields.io/badge/licen%C3%A7a-GPL--3.0-blue.svg)](LICENSE)
[![Windows 11](https://img.shields.io/badge/Windows-11%20x64-0078D6?logo=windows&logoColor=white)](#o-que-voc%C3%AA-precisa)
![Idiomas](https://img.shields.io/badge/idiomas-20-orange)
[![Versão](https://img.shields.io/badge/vers%C3%A3o-1.0.10-green)](https://github.com/ikyumad/Tunelito-Tunnel-VPN/releases/latest)

**Português (Brasil)** · [English](#english)

---

## O que é o Tunelito?

O **Tunelito** é um programa para Windows 11 que usa o **Proton VPN somente nos aplicativos que você marcar**.

Pense assim: você quer que o **Microsoft Edge** use o Proton VPN, mas o resto do computador (jogos, Spotify, atualizações, o outro navegador...) continue na sua internet normal. O Tunelito faz exatamente isso: você marca os aplicativos na lista, clica em **Ligar VPN** e só o tráfego deles passa pelo túnel do Proton VPN. O resto do PC continua direto na sua conexão — mais rápido e sem interferir em nada.

## Para que serve?

- Usar um serviço ou site que só funciona em outro país **só em um aplicativo** (por exemplo, um navegador ou um app específico), sem mudar a internet do computador inteiro.
- Testar como um site ou serviço se comporta visto de outro país.
- Separar o tráfego: trabalho ou estudo em um navegador pelo túnel, o resto direto.
- Usar o **plano grátis** do Proton VPN de um jeito que o app oficial não oferece: escolhendo quais programas passam pelo túnel.

O Tunelito **não** é uma VPN própria nem uma forma de burlar o Proton: ele usa a **sua conta** do Proton VPN e o **aplicativo oficial do Proton VPN para Linux**, instalado dentro do WSL2 (o "Linux dentro do Windows"). O plano **Free** funciona.

## Como funciona (em palavras simples)

1. O Tunelito instala o **Ubuntu** dentro do Windows (WSL2) e, nele, o **aplicativo oficial do Proton VPN para Linux** — o mesmo que a Proton distribui, com a sua conta.
2. O Proton VPN conecta dentro desse Ubuntu e cria um túnel.
3. O Tunelito abre um **proxy local** (um "porteiro" no seu próprio computador) que só deixa passar o que entra pelo túnel do Proton.
4. No Windows, o Tunelito cria uma placa de rede virtual que captura o tráfego e manda **somente os aplicativos marcados** para esse proxy. Todo o resto vai direto pela sua internet normal.
5. Um **vigia** (watchdog) confere o túnel a cada 5 segundos. Se o túnel cair, o aplicativo fechar ou o Windows reiniciar, os aplicativos marcados **voltam automaticamente para a internet normal** em vez de ficarem sem conexão.

```mermaid
flowchart LR
    A["Aplicativos marcados<br/>(Edge, Capy...)"] --> T["Tunelito<br/>placa virtual + proxy local"]
    T --> P["Proton VPN oficial<br/>dentro do WSL2 (Ubuntu)"]
    P --> I["Internet"]
    B["Outros aplicativos<br/>(jogos, Spotify...)"] --> I
```

> O app **Proton VPN do Windows** precisa ficar **desconectado** enquanto o Tunelito estiver em uso — os dois não podem usar o mesmo túnel ao mesmo tempo. O Tunelito desconecta o app do Windows sozinho ao abrir.

## O que você precisa

- **Windows 11** (64 bits).
- Uma **conta do Proton VPN** — o **plano Free** funciona. Crie a sua em [protonvpn.com](https://protonvpn.com).
- **Internet** para baixar o Ubuntu, o CLI do Proton e o próprio Tunelito.
- **Permissão de administrador** no PC (para instalar o WSL2/Ubuntu e o Tunelito).
- Cerca de **2 GB de espaço livre** em disco (para o Ubuntu).
- Se o WSL2 ainda não estiver instalado no seu PC, o assistente instala e pode pedir para **reiniciar o Windows** uma vez.

## Como instalar (passo a passo)

### 1. Baixe o instalador

Vá em **[Releases](https://github.com/ikyumad/Tunelito-Tunnel-VPN/releases/latest)** e baixe o arquivo **`Tunelito-Setup-1.0.10.exe`**.

### 2. Execute o instalador

Dê dois cliques em `Tunelito-Setup-1.0.10.exe`. O Windows vai pedir permissão de administrador — clique em **Sim**. Siga as telas (Avançar → Instalar → Concluir).

O instalador cria:
- o atalho **Tunelito** na Área de Trabalho e no Menu Iniciar;
- a tarefa agendada **Tunelito** (para o programa abrir com os privilégios necessários sem pedir senha toda vez);
- o programa em `C:\Program Files\Tunelito\`.

### 3. Abra o Tunelito

Clique no atalho **Tunelito**. Na primeira vez, abre o **assistente de configuração** — é ele que faz o trabalho pesado, sem terminal:

1. Clique em **Começar**.
2. O assistente verifica o que já existe no PC e instala o que falta: **WSL2**, **Ubuntu**, o **CLI oficial do Proton VPN** e o proxy. Isso pode levar alguns minutos (e pode pedir permissão de administrador ou reiniciar o Windows uma vez).
3. Quando o assistente pedir, digite o **e-mail e a senha da sua conta Proton VPN**. A senha é usada só para entrar no CLI oficial dentro do Ubuntu e **não é guardada** pelo Tunelito. Se a sua conta tiver verificação em duas etapas, digite o código do aplicativo autenticador. Se o Proton pedir para confirmar no navegador, abra o link e clique em **Já verifiquei**.
4. O assistente conecta o Proton VPN e testa o proxy. Quando aparecer **"Tudo pronto!"**, clique em **Concluir**.

### 4. Use

Na janela principal, quando o status estiver **"Pronto — Proton conectado (servidor, IP)"**:

1. Marque os aplicativos que devem usar o Proton VPN (ex.: **Microsoft Edge**, **Capy**).
2. Clique em **Ligar VPN**.
3. Pronto: só os aplicativos marcados estão no túnel. Para desligar, clique em **Desligar VPN**.

## Como usar no dia a dia

- **X** fecha a janela e deixa o Tunelito na **bandeja do sistema** (perto do relógio). Clique no ícone para abrir de novo; clique com o botão direito → **Sair** para encerrar de vez.
- **Ligar VPN / Desligar VPN**: liga e desliga o túnel para os aplicativos marcados.
- **Aplicativos**: use a busca para achar um programa, ou **Adicionar app** para escolher um `.exe` que não apareceu na lista. O interruptor ao lado de cada app diz se ele entra no túnel.
- **Tema claro/escuro**: botão da lua/sol no canto superior direito.
- **Idioma**: botão do globo (20 idiomas, com bandeira).
- **Registro**: mostra o que está acontecendo, com horário.
- **Avançado**: modo de conexão, endereço do proxy, tempo para desligar sozinho e o botão para desconectar o app Proton VPN do Windows.

## Perguntas frequentes

**Preciso do plano pago do Proton VPN?**
Não. O modo padrão (WSL2) funciona com o plano **Free**. Existe também um modo alternativo para planos pagos (arquivo WireGuard `.conf`), explicado mais abaixo.

**O app Proton VPN do Windows pode ficar aberto?**
Ele pode estar aberto, mas precisa estar **desconectado**. O Tunelito desconecta o app do Windows automaticamente ao abrir; se não conseguir, ele avisa e você pode usar o botão **Desconectar Proton VPN** em **Avançado**.

**O Tunelito deixa o computador inteiro mais lento?**
Não. Só o tráfego dos aplicativos marcados passa pelo túnel. O resto continua na sua conexão normal.

**Posso usar o Tunelito com outra VPN full-tunnel ligada no Windows?**
Sim. Se outra VPN (por exemplo, uma VPN corporativa em WireGuard) estiver ligada e for a rota padrão do Windows, o Tunelito desvia **somente os aplicativos marcados** para o túnel dele (Proton VPN); **todo o resto do PC (e o tráfego do próprio WSL) continua saindo pela outra VPN** — o Tunelito nunca manda o resto do PC para o link direto da operadora (ISP) enquanto essa VPN for a rota padrão. Só os pacotes do próprio endpoint da outra VPN saem pela placa de rede física, para ela não entrar em loop nem cair. Se a outra VPN estiver em modo split, o resto segue o roteamento normal do Windows. O MTU do TUN do Tunelito acompanha o MTU da interface dessa outra VPN (ex.: 1360), para os pacotes dos outros aplicativos caberem no caminho dela e continuarem funcionando.

**E se o túnel cair?**
O Tunelito tem *fail-open*: se o túnel parar de responder, o aplicativo do túnel fechar, a janela fechar ou o Windows reiniciar, os aplicativos marcados voltam sozinhos para a internet normal. Você não fica sem conexão.

**O Tunelito guarda minha senha do Proton?**
Não. A senha é digitada no assistente e usada apenas para fazer login no CLI oficial do Proton VPN dentro do Ubuntu. O que fica salvo é a sessão que o próprio CLI do Proton cria (em `~/.config/Proton/` dentro do WSL), como acontece com o app oficial.

**Onde ficam os arquivos?**

| O quê | Onde |
|---|---|
| Programa | `C:\Program Files\Tunelito\` |
| Configuração, logs e dados | `%LOCALAPPDATA%\Tunelito\` |
| Logs | `%LOCALAPPDATA%\Tunelito\logs\` (`app.log`, `watchdog.log`, `sing-box.log`) |
| Atalhos | Área de Trabalho e Menu Iniciar → **Tunelito** |
| Tarefa agendada | **Tunelito** (executa `Tunelito.exe` com privilégios elevados) |

**Como desinstalar?**
**Configurações → Aplicativos → Aplicativos instalados → Tunelito → Desinstalar** (ou o atalho **Desinstalar Tunelito** no Menu Iniciar). A desinstalação remove o programa, a tarefa agendada, os atalhos e os dados em `%LOCALAPPDATA%\Tunelito`. O Ubuntu/WSL não é removido.

## Solução de problemas

- **O assistente pediu para reiniciar o Windows**: reinicie e abra o Tunelito de novo; o assistente continua de onde parou.
- **O login do Proton falhou**: confira o e-mail e a senha. Se a conta tiver verificação em duas etapas, digite o código do aplicativo autenticador (ou um código de recuperação) quando o assistente pedir. Se o Proton pedir verificação no navegador, abra o link e clique em **Já verifiquei**.
- **"O app Proton VPN do Windows está conectado"**: desconecte o app do Windows (ou use o botão **Desconectar Proton VPN** em **Avançado**). O modo WSL2 exige o app do Windows desconectado.
- **"O proxy SOCKS não respondeu"**: clique em **Reconectar**. Se continuar, abra o assistente e rode **Configurar tudo automaticamente** de novo.
- **Um aplicativo marcado não aparece na lista**: use **Adicionar app** e escolha o `.exe` dele.
- **Nada funciona e eu quero ver o que houve**: abra o log detalhado em `C:\Program Files\Tunelito\logs\tunelito.log` (ou use **Avançado → Abrir pasta do log**). O log simples da interface fica em `%LOCALAPPDATA%\Tunelito\logs\app.log`.

### Enviar o log ao abrir uma issue

Se algo der errado, o Tunelito grava um **log detalhado** na pasta do programa:

`C:\Program Files\Tunelito\logs\tunelito.log`

Ele registra cada comando executado no WSL com a saída e, quando ocorre um erro, junta um retrato completo do estado (interfaces, conexões do NetworkManager, status do CLI do Proton, últimas linhas do log do Proton, adaptadores do Windows). Em **Avançado → Atualizações** há o botão **Abrir pasta do log**.

Ao abrir uma [issue](https://github.com/ikyumad/Tunelito-Tunnel-VPN/issues) no GitHub, **anexe esse arquivo** (`tunelito.log`) junto com a descrição do problema — é só arrastar o arquivo para a caixa de texto da issue. Com ele fica muito mais fácil descobrir a causa e corrigir.

## Como funciona por dentro (para curiosos e desenvolvedores)

- **Modo WSL2 Proton (grátis, padrão)**: o CLI oficial do Proton VPN roda no WSL2 (Ubuntu) e conecta com a sua conta. O `sing-box` (embutido no Tunelito como `tunelito-tunnel.exe`) cria um proxy SOCKS5 local preso à interface do túnel do Proton (`proton0`). No Windows, outro `sing-box` cria um adaptador TUN (`CapySplitTun`) com regras por **nome do processo** (`process_name`): os apps marcados vão para o proxy SOCKS; os demais saem pela interface da rota padrão do Windows — a interface física (Ethernet/Wi-Fi) quando não há outra VPN, ou o adaptador da outra VPN full-tunnel quando ela é a rota padrão (o Tunelito nunca manda o resto do PC para o ISP nesse caso). Só os pacotes do endpoint WireGuard da outra VPN saem pela interface física, para não entrar nela mesma. O DNS também é separado por aplicativo.
- **Modo WireGuard .conf (Plus)**: usa um arquivo `.conf` WireGuard baixado da sua conta Proton VPN (plano pago) diretamente no `sing-box` do Windows, sem WSL.
- **Watchdog fail-open**: roda no mesmo executável (`Tunelito.exe --watchdog`), inicia o `sing-box` dentro de um *Job Object* do Windows (`KILL_ON_JOB_CLOSE`) e testa a saúde do túnel a cada 5 segundos. Se o túnel falhar 3 vezes seguidas, o processo do sing-box fechar, a janela fechar ou o Windows reiniciar, o TUN é removido e as rotas normais voltam.
- **MTU do túnel**: o `eth0` do WSL pode herdar um MTU menor do Windows (1420 com o app Proton VPN do Windows conectado, 1280 com Tailscale/VPN no Windows). O Tunelito ajusta o `proton0` para `eth0 - 80` (no máximo 1340, no mínimo 1000) para os pacotes do WireGuard caberem no caminho; um script do NetworkManager, o `run_proxy.sh` e o `ajustar_mtu.py` fazem o mesmo.
- **Login sem diálogos do keyring**: o CLI do Proton é chamado com `PROTON_LOADER_OVERRIDES=keyring=json` e `PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring`, então a sessão fica em arquivos JSON e o gnome-keyring não abre janelas de senha.
- **Interface**: Tk + Pillow (cantos arredondados com supersampling 4×, animações suaves), bandeja via `Shell_NotifyIcon`, instância única, tema claro/escuro, 20 idiomas em `locales/*.json`.
- **Gerenciador de Tarefas**: tudo aparece como **Tunelito** (`Tunelito.exe` da janela, `Tunelito.exe --watchdog` e `tunelito-tunnel.exe`, que é o sing-box renomeado com os metadados e o ícone do Tunelito).

### Modo WireGuard .conf (Plus)

1. Entre em <https://account.protonvpn.com> com a conta do Proton VPN (plano pago).
2. Vá em **Downloads → WireGuard configuration**, escolha um servidor e clique em **Create**.
3. Baixe o arquivo `.conf`.
4. No Tunelito, abra **Avançado**, escolha o modo **WireGuard .conf (Plus)**, clique em **Escolher arquivo .conf...** e selecione o arquivo (ele é copiado para `%LOCALAPPDATA%\Tunelito\config\proton.conf`).

> O arquivo `.conf` contém a chave privada da sua conexão WireGuard. Não compartilhe nem envie esse arquivo para ninguém.

## Compilar a partir do código

Requisitos: Windows 11 x64, Python 3.11+ (testado com 3.13), Pillow, PyInstaller 6 e [Inno Setup 6](https://jrsoftware.org/isinfo.php) (para o instalador).

```powershell
python -m pip install --user pillow pyinstaller
python scripts/build.py              # gera dist\Tunelito\ (Tunelito.exe + tunelito-tunnel.exe + docs)
python scripts/build.py --installer  # gera também dist\Tunelito-Setup-1.0.10.exe
```

O build baixa o release oficial do **sing-box 1.14.11** (com verificação de SHA-256) e o **rcedit**, renomeia o sing-box para `tunelito-tunnel.exe` e aplica o ícone/metadados do Tunelito. O `Tunelito.exe` é gerado com PyInstaller (`--onedir --windowed`), com o arquivo de versão `build/version_info.txt` e o ícone `assets/icon.ico`.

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

## Limitações conhecidas

- Windows 11 x64 apenas (o TUN usa o driver wintun embutido no sing-box).
- O modo WSL2 depende do WSL2 + Ubuntu e do CLI oficial do Proton VPN (instalados pelo assistente); o plano Free funciona, mas a velocidade depende dos servidores Free.
- O app Proton VPN do Windows precisa ficar desconectado durante o uso.
- O layout não é invertido para idiomas RTL (árabe, persa, urdu).

## Avisos legais

- O **Tunelito** é um projeto independente e **não é afiliado, patrocinado ou endossado pela Proton AG**. "Proton", "Proton VPN" e os logotipos da Proton são marcas registradas da Proton AG.
- O Tunelito **não fornece nem compartilha contas do Proton VPN**: ele usa a **conta do próprio usuário** (o plano **Free** funciona no modo WSL2) e o CLI oficial do Proton VPN para Linux, instalado a partir do repositório oficial da Proton dentro do WSL2.
- O Tunelito não burla limites, anúncios, assinaturas nem termos de uso do Proton VPN; ele apenas encaminha o tráfego dos aplicativos escolhidos pelo túnel do Proton VPN ao qual o usuário já tem acesso.
- O **sing-box** empacotado é distribuído sob **GPL-3.0**; veja [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).
- O uso do Tunelito é de responsabilidade do usuário e deve respeitar os termos de serviço do Proton VPN e a legislação aplicável.

## Licença

**GNU General Public License v3.0** — veja [`LICENSE`](LICENSE). Avisos de terceiros (sing-box, Proton VPN CLI, Python/Tk/Pillow/PyInstaller, bandeiras) em [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).

---

## English

### What is Tunelito?

**Tunelito** is a Windows 11 program that uses **Proton VPN only in the applications you select**.

Think of it this way: you want **Microsoft Edge** to use Proton VPN, while the rest of the computer (games, Spotify, updates, the other browser...) stays on your normal internet connection. Tunelito does exactly that: you tick the apps in the list, click **Connect VPN**, and only their traffic goes through the Proton VPN tunnel. Everything else stays direct — faster and without interfering with anything.

### What is it for?

- Using a service or website that only works in another country **in just one application** (for example, a browser or a specific app), without changing the whole computer's connection.
- Testing how a site or service behaves when seen from another country.
- Splitting traffic: work or study in one browser through the tunnel, everything else direct.
- Using the **Proton VPN Free plan** in a way the official app doesn't offer: choosing which programs go through the tunnel.

Tunelito is **not** a VPN of its own and does not circumvent Proton: it uses **your own Proton VPN account** and the **official Proton VPN Linux CLI**, installed inside WSL2 ("Linux inside Windows"). The **Free** plan works.

### How it works (in plain words)

1. Tunelito installs **Ubuntu** inside Windows (WSL2) and, inside it, the **official Proton VPN Linux app** — the same one Proton distributes, signed in with your account.
2. Proton VPN connects inside that Ubuntu and creates a tunnel.
3. Tunelito opens a **local proxy** (a "gatekeeper" on your own computer) that only lets through traffic that comes from the Proton tunnel.
4. On Windows, Tunelito creates a virtual network adapter that captures traffic and sends **only the selected applications** to that proxy. Everything else goes directly through your normal internet connection.
5. A **watchdog** checks the tunnel every 5 seconds. If the tunnel drops, the tunnel process exits or Windows restarts, the selected apps **automatically fall back to the normal connection** instead of losing internet.

```mermaid
flowchart LR
    A["Selected apps<br/>(Edge, Capy...)"] --> T["Tunelito<br/>virtual adapter + local proxy"]
    T --> P["Official Proton VPN<br/>inside WSL2 (Ubuntu)"]
    P --> I["Internet"]
    B["Other apps<br/>(games, Spotify...)"] --> I
```

> The **Windows Proton VPN app** must stay **disconnected** while Tunelito is in use — both cannot use the same tunnel at the same time. Tunelito disconnects the Windows app automatically on startup.

### What you need

- **Windows 11** (64-bit).
- A **Proton VPN account** — the **Free** plan works. Create one at [protonvpn.com](https://protonvpn.com).
- **Internet** to download Ubuntu, the Proton CLI and Tunelito itself.
- **Administrator permission** on the PC (to install WSL2/Ubuntu and Tunelito).
- About **2 GB of free disk space** (for Ubuntu).
- If WSL2 is not installed yet, the wizard installs it and may ask you to **restart Windows** once.

### How to install (step by step)

**1. Download the installer.** Go to **[Releases](https://github.com/ikyumad/Tunelito-Tunnel-VPN/releases/latest)** and download **`Tunelito-Setup-1.0.10.exe`**.

**2. Run the installer.** Double-click `Tunelito-Setup-1.0.10.exe`. Windows will ask for administrator permission — click **Yes**. Follow the screens (Next → Install → Finish). The installer creates the **Tunelito** shortcut on the Desktop and in the Start Menu, the elevated **Tunelito** scheduled task (so the app opens with the privileges it needs without asking for a password every time) and installs the program to `C:\Program Files\Tunelito\`.

**3. Open Tunelito.** Click the **Tunelito** shortcut. On first run the **setup wizard** opens and does the heavy lifting, with no terminal:

1. Click **Start**.
2. The wizard checks what already exists and installs what is missing: **WSL2**, **Ubuntu**, the **official Proton VPN CLI** and the proxy. This can take a few minutes (and may ask for administrator permission or restart Windows once).
3. When asked, type your **Proton VPN email and password**. The password is used only to sign in to the official CLI inside Ubuntu and is **not stored** by Tunelito. If your account uses two-factor authentication, type the authenticator code. If Proton asks you to verify in the browser, open the link and click **I've verified**.
4. The wizard connects Proton VPN and tests the proxy. When **"All set!"** appears, click **Finish**.

**4. Use it.** In the main window, when the status shows **"Ready — Proton connected (server, IP)"**:

1. Tick the applications that should use Proton VPN (e.g. **Microsoft Edge**, **Capy**).
2. Click **Connect VPN**.
3. Done: only the selected apps are in the tunnel. To turn it off, click **Disconnect VPN**.

### Everyday use

- **X** closes the window and keeps Tunelito in the **system tray** (near the clock). Click the icon to reopen; right-click → **Exit** to quit for good.
- **Connect VPN / Disconnect VPN**: turns the tunnel on and off for the selected apps.
- **Applications**: use the search box to find a program, or **Add app** to pick an `.exe` that is not in the list. The switch next to each app tells whether it goes through the tunnel.
- **Light/dark theme**: moon/sun button in the top-right corner.
- **Language**: globe button (20 languages, with flags).
- **Log**: shows what is happening, with timestamps.
- **Advanced**: connection mode, proxy address, auto-off timer and the button to disconnect the Windows Proton VPN app.

### FAQ

**Do I need the paid Proton VPN plan?** No. The default mode (WSL2) works with the **Free** plan. There is also an alternative mode for paid plans (a WireGuard `.conf` file), explained below.

**Can the Windows Proton VPN app stay open?** It can be open, but it must be **disconnected**. Tunelito disconnects the Windows app automatically on startup; if it cannot, it warns you and you can use the **Disconnect Proton VPN** button in **Advanced**.

**Does Tunelito slow down the whole computer?** No. Only the traffic of the selected applications goes through the tunnel. Everything else stays on your normal connection.

**Can I use Tunelito with another full-tunnel VPN active on Windows?** Yes. If another VPN (for example, a corporate WireGuard VPN) is active and is the Windows default route, Tunelito diverts **only the selected apps** through its own tunnel (Proton VPN); **everything else on the PC (and the WSL traffic) keeps going through the other VPN** — Tunelito never sends the rest of the PC to the raw ISP link while that VPN is the default route. Only the other VPN's own endpoint packets leave via the physical NIC, so it doesn't loop or die. If the other VPN is in split mode, the rest follows Windows' normal routing. Tunelito's TUN MTU follows that other VPN interface's MTU (e.g. 1360), so other apps' packets fit its path and keep working.

**What if the tunnel drops?** Tunelito is *fail-open*: if the tunnel stops responding, the tunnel process exits, the window closes or Windows restarts, the selected apps fall back to the normal connection on their own. You never lose internet.

**Does Tunelito store my Proton password?** No. The password is typed in the wizard and used only to sign in to the official Proton VPN CLI inside Ubuntu. What is kept is the session the Proton CLI itself creates (in `~/.config/Proton/` inside WSL), just like the official app does.

**Where are the files?**

| What | Where |
|---|---|
| Program | `C:\Program Files\Tunelito\` |
| Configuration, logs and data | `%LOCALAPPDATA%\Tunelito\` |
| Logs | `%LOCALAPPDATA%\Tunelito\logs\` (`app.log`, `watchdog.log`, `sing-box.log`) |
| Shortcuts | Desktop and Start Menu → **Tunelito** |
| Scheduled task | **Tunelito** (runs `Tunelito.exe` elevated) |

**How to uninstall?** **Settings → Apps → Installed apps → Tunelito → Uninstall** (or the **Uninstall Tunelito** Start Menu shortcut). Uninstall removes the program, the scheduled task, the shortcuts and the data in `%LOCALAPPDATA%\Tunelito`. Ubuntu/WSL is not removed.

### Troubleshooting

- **The wizard asked to restart Windows**: restart and open Tunelito again; the wizard continues where it stopped.
- **Proton sign-in failed**: check the email and password. If the account uses two-factor authentication, type the authenticator code (or a recovery code) when the wizard asks. If Proton asks to verify in the browser, open the link and click **I've verified**.
- **"The Windows Proton VPN app is connected"**: disconnect the Windows app (or use the **Disconnect Proton VPN** button in **Advanced**). WSL2 mode requires the Windows app to be disconnected.
- **"The SOCKS proxy did not respond"**: click **Reconnect**. If it persists, open the wizard and run **Set everything up automatically** again.
- **A selected app is not in the list**: use **Add app** and pick its `.exe`.
- **Nothing works and I want to see what happened**: open the detailed log at `C:\Program Files\Tunelito\logs\tunelito.log` (or use **Advanced → Open log folder**). The simple UI log is in `%LOCALAPPDATA%\Tunelito\logs\app.log`.

### Sending the log when opening an issue

If something goes wrong, Tunelito writes a **detailed log** in the program folder:

`C:\Program Files\Tunelito\logs\tunelito.log`

It records every command run in WSL with its output and, when an error happens, attaches a full snapshot of the state (interfaces, NetworkManager connections, Proton CLI status, last lines of the Proton log, Windows adapters). In **Advanced → Updates** there is the **Open log folder** button.

When you open an [issue](https://github.com/ikyumad/Tunelito-Tunnel-VPN/issues) on GitHub, **attach that file** (`tunelito.log`) along with the problem description — just drag the file into the issue text box. It makes finding and fixing the cause much easier.

### How it works inside (for the curious and developers)

- **WSL2 Proton mode (free, default)**: the official Proton VPN CLI runs in WSL2 (Ubuntu) and connects with your account. `sing-box` (bundled as `tunelito-tunnel.exe`) creates a local SOCKS5 proxy bound to the Proton tunnel interface (`proton0`). On Windows, another `sing-box` creates a TUN adapter (`CapySplitTun`) with **process-name** rules (`process_name`): selected apps go to the SOCKS proxy; everything else leaves through the Windows default-route interface — the physical interface (Ethernet/Wi-Fi) when there is no other VPN, or the other full-tunnel VPN's adapter when it is the default route (Tunelito never sends the rest of the PC to the ISP in that case). Only the other VPN's WireGuard endpoint packets leave via the physical interface, so they don't loop into it. DNS is also split per application.
- **WireGuard .conf mode (Plus)**: uses a WireGuard `.conf` file downloaded from your Proton VPN account (paid plan) directly in the Windows `sing-box`, without WSL.
- **Fail-open watchdog**: runs in the same executable (`Tunelito.exe --watchdog`), starts `sing-box` inside a Windows *Job Object* (`KILL_ON_JOB_CLOSE`) and health-checks the tunnel every 5 seconds. If the tunnel fails 3 times in a row, the sing-box process exits, the window closes or Windows restarts, the TUN is removed and the normal routes come back.
- **Tunnel MTU**: WSL's `eth0` can inherit a lower MTU from Windows (1420 with the Windows Proton VPN app connected, 1280 with Tailscale/VPN on Windows). Tunelito sets `proton0` to `eth0 - 80` (at most 1340, at least 1000) so the WireGuard packets fit the path; a NetworkManager dispatcher script, `run_proxy.sh` and `ajustar_mtu.py` do the same.
- **Sign-in without keyring dialogs**: the Proton CLI is called with `PROTON_LOADER_OVERRIDES=keyring=json` and `PYTHON_KEYRING_BACKEND=keyring.backends.null.Keyring`, so the session is stored in JSON files and gnome-keyring never pops up password dialogs.
- **Interface**: Tk + Pillow (rounded corners with 4× supersampling, smooth animations), tray via `Shell_NotifyIcon`, single instance, light/dark theme, 20 languages in `locales/*.json`.
- **Task Manager**: everything shows up as **Tunelito** (`Tunelito.exe` for the window, `Tunelito.exe --watchdog` and `tunelito-tunnel.exe`, which is sing-box renamed with Tunelito's metadata and icon).

#### WireGuard .conf mode (Plus)

1. Sign in at <https://account.protonvpn.com> with your Proton VPN account (paid plan).
2. Go to **Downloads → WireGuard configuration**, pick a server and click **Create**.
3. Download the `.conf` file.
4. In Tunelito, open **Advanced**, choose the **WireGuard .conf (Plus)** mode, click **Choose .conf file...** and select the file (it is copied to `%LOCALAPPDATA%\Tunelito\config\proton.conf`).

> The `.conf` file contains the private key of your WireGuard connection. Do not share it with anyone.

### Build from source

Requirements: Windows 11 x64, Python 3.11+ (tested with 3.13), Pillow, PyInstaller 6 and [Inno Setup 6](https://jrsoftware.org/isinfo.php) (for the installer).

```powershell
python -m pip install --user pillow pyinstaller
python scripts/build.py              # builds dist\Tunelito\ (Tunelito.exe + tunelito-tunnel.exe + docs)
python scripts/build.py --installer  # also builds dist\Tunelito-Setup-1.0.10.exe
```

The build downloads the official **sing-box 1.14.11** release (with SHA-256 verification) and **rcedit**, renames sing-box to `tunelito-tunnel.exe` and applies Tunelito's icon/metadata. `Tunelito.exe` is built with PyInstaller (`--onedir --windowed`), with the version file `build/version_info.txt` and the icon `assets/icon.ico`.

To run straight from the source (development mode, needs Python + Pillow):

```powershell
python vpn_por_app.py
```

Project layout:

```
vpn_por_app.py        GUI (Tk + Pillow), tray, watchdog, wizard
wizard.py             first-run wizard (WSL2/Ubuntu/Proton CLI/sign-in)
motor.py              network, WireGuard/sing-box config, apps, paths (dev vs exe)
preparo.py            automatic WSL2/Proton setup, pty sign-in, proxy
watchdog.py           fail-open watchdog (runs as Tunelito.exe --watchdog)
i18n.py               translations (20 languages)
proton_ctl.ps1        disconnects the Windows Proton VPN app via UI Automation
abrir_vpn.vbs         shortcut → Tunelito scheduled task (no UAC per launch)
instalar_atalhos.ps1  registers the Tunelito scheduled task
assets/               icon (18 frames), logotype, flags, icon generator
locales/              translations (pt_BR, en, ... 20 languages)
wsl/                  Ubuntu setup (systemd, Proton CLI, SOCKS proxy), pty sign-in
installer/            Inno Setup script
scripts/build.py      builds the exe, tunelito-tunnel.exe and the installer
build/version_info.txt  Tunelito.exe version metadata
```

### Known limitations

- Windows 11 x64 only (the TUN uses the wintun driver bundled in sing-box).
- WSL2 mode depends on WSL2 + Ubuntu and the official Proton VPN CLI (installed by the wizard); the Free plan works, but speed depends on the Free servers.
- The Windows Proton VPN app must stay disconnected while Tunelito is in use.
- The layout is not mirrored for RTL languages (Arabic, Persian, Urdu).

### Legal notices

- **Tunelito** is an independent project and is **not affiliated with, sponsored or endorsed by Proton AG**. "Proton", "Proton VPN" and the Proton logos are trademarks of Proton AG.
- Tunelito **does not provide or share Proton VPN accounts**: it uses the **user's own account** (the **Free** plan works in WSL2 mode) and the official Proton VPN Linux CLI, installed from Proton's official repository inside WSL2.
- Tunelito does not bypass Proton VPN limits, ads, subscriptions or terms of service; it only routes the traffic of the chosen applications through the Proton VPN tunnel the user already has access to.
- The bundled **sing-box** is distributed under **GPL-3.0**; see [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).
- Using Tunelito is the user's responsibility and must respect Proton VPN's terms of service and applicable law.

### License

**GNU General Public License v3.0** — see [`LICENSE`](LICENSE). Third-party notices (sing-box, Proton VPN CLI, Python/Tk/Pillow/PyInstaller, flags) in [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).
