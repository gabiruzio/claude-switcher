# Claude Switcher

Troca de conta no Claude desktop (Windows) com um clique, levando junto as sessões locais do Code.

*A small Windows app to switch between Claude desktop accounts, keeping your local Code sessions.*

![Janela do Claude Switcher](docs/screenshot.png)

> **Feito com IA.** O código, o ícone e este README foram escritos pelo Claude (Claude Code), a pedido e com testes do autor do repositório.
>
> Projeto não oficial, sem ligação com a Anthropic. Use por sua conta e risco e respeite os termos de uso do Claude.

## O que faz

- Guarda uma pasta de dados separada para cada conta, cada uma com o próprio login.
- Ao trocar, fecha o Claude e abre de novo na outra conta.
- Aceita login pelo Google, com a volta do navegador indo para a conta certa.
- Leva as sessões locais do Code para a conta que vai abrir.
- Avisa quando duas contas da lista entraram com o mesmo login.

## Instalar

Precisa do Windows 11 e do Claude desktop.

1. Baixe o zip na página de [releases](https://github.com/gabiruzio/claude-switcher/releases/latest) e extraia.
2. Dê dois cliques em `install.bat`.

O programa não tem assinatura digital, então o Windows pode mostrar um aviso ao abrir. Ele fica em `%LOCALAPPDATA%\Programs\Claude Switcher`, com atalho no Menu Iniciar. Para atualizar, feche o app e instale a versão nova por cima.

### A partir do código

Precisa também do Python 3.12. Na pasta do projeto, num PowerShell fora do Claude:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-build.txt
.\build.bat
.\install.bat
```

Para só rodar, sem instalar, use `run.bat`; o login pelo Google precisa da versão instalada.

## Usar

1. Clique em **Set up**, se o aviso aparecer, e escolha **Claude Switcher** para os links `CLAUDE`. É só uma vez.
2. Preencha nome e email, clique em **Add** e depois em **Sign in**.
3. No Claude, clique em **Continue with Google** e escolha a conta no navegador. O código por email também funciona.
4. Clique em **Reload** para trazer as sessões. Dali em diante, use **Switch**.

Trocar de conta fecha o Claude e para o que estiver rodando nele.

## Privacidade

- O app não pede nem guarda senha, cookie ou token, e não envia nada para a internet. Quem faz o login é o próprio Claude.
- Para saber qual login está em cada pasta, ele abre o `config.json` do Claude e usa só os identificadores da conta e da organização.
- O link de volta do Google traz um código de uso único. Ele é repassado ao Claude na hora, sem ser gravado.
- Tudo fica em `%USERPROFILE%\.claude-switcher`: a lista com nomes e emails (`accounts.json`), as pastas das contas (`profiles`) e as cópias de segurança (`backup`). **Não compartilhe essa pasta:** os logins feitos pelo Claude ficam dentro dela.
- Remover uma conta da lista não apaga a pasta dela.

## Como funciona

- **Contas:** cada uma abre com `--user-data-dir`. A principal é a instalação normal do Claude. A Anthropic não documenta essa opção, então uma atualização do Claude pode quebrar o app.
- **Google:** a volta do navegador é um link `claude://`, que o Windows entrega ao Switcher e ele repassa para a conta aberta.
- **Sessões:** com o Claude fechado, a conta que vai abrir recebe a versão mais nova de cada sessão, inclusive a principal. O que foi apagado numa conta sai das outras. O que é substituído vai antes para `backup`.
- **O que não é compartilhado:** conectores e configurações do app. A pasta `~/.claude` (memória, skills) já é comum a todas.
- Abrir pelo ícone normal do Claude abre a conta principal sem atualizar as sessões.

## Desinstalar

1. Em Configurações > Aplicativos > Aplicativos padrão, volte os links `CLAUDE` para o Claude.
2. Apague `%LOCALAPPDATA%\Programs\Claude Switcher` e o atalho do Menu Iniciar.
3. Se não quiser mais as contas adicionadas, apague também `%USERPROFILE%\.claude-switcher`. Isso apaga os logins delas.

## Arquivos

| Arquivo | O que é |
| --- | --- |
| `app.py` | janela, em Dear ImGui |
| `core.py` | contas, fechar e abrir o Claude, links |
| `sessions.py` | sessões do Code entre contas |
| `install.bat`, `install.ps1` | instalação e registro do link `claude://` |
| `tools/make_release.py` | monta o zip da release |
| `tools/make_icon.py` | desenha o ícone (precisa de `pillow`) |
