# Comissionamento LT Simplificado

Programa gratuito e de código aberto para Windows que organiza o **comissionamento de linhas de
transmissão torre a torre**: cadastro das torres, pendências com fotos e documentos, soluções,
programação das fases, agenda, equipamentos, dashboard e relatórios em PDF e Excel. Feito para
linhas com centenas de torres. Pode ser usado **sozinho, numa pasta do seu computador**, ou **em
equipe**, numa pasta compartilhada do OneDrive/SharePoint.

![Tela principal](docs/capturas/01_tela_principal.png)

[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green.svg)](LICENSE)
![Windows 10/11 64 bits](https://img.shields.io/badge/Windows-10%20%7C%2011%20(64%20bits)-0078D6)

## ⬇️ Download

Baixe a versão mais recente na página de **[Releases](../../releases/latest)**:

- **`Setup_ComissionamentoLT_<versão>.exe`** — instalador (recomendado);
- **`ComissionamentoLT_<versão>_portatil.zip`** — versão portátil, sem instalar.

Antes de instalar, leia o **[LEIA-ME de instalação](LEIA-ME_INSTALACAO.txt)**: requisitos, passo a
passo e o que fazer se o Windows mostrar *"O Windows protegeu o computador"* (o programa ainda não
tem assinatura digital — veja a [política de assinatura](CODE_SIGNING_POLICY.md)). Cada versão
publica o código SHA-256 dos arquivos para você conferir o download.

## Começando

Na primeira vez que abrir, escolha:

- **Uso individual** — os dados ficam numa pasta do seu computador; não precisa de internet nem de OneDrive;
- **Trabalho em equipe** — todos usam a mesma pasta do OneDrive/SharePoint;
- **Projeto de exemplo** — uma LT fictícia com 120 torres para explorar o programa sem cadastrar nada.

![Tela de boas-vindas](docs/capturas/00_boas_vindas.png)

## O que o programa faz

- **Torres** como botões coloridos (pensado para 200+ torres), com busca, filtros, agrupamento por
  trecho e **sigla** abaixo do nome. Cadastro manual, em lote ou **importado de planilha Excel**.
- **Tipos de torre** (autoportante, estaiada monomastro, estaiada dois mastros em V e os que você
  criar) definem pés, estais, mastros, fases e cabos, com a fundação de cada um.
- **Pendências** impeditivas, não impeditivas e **tipos próprios** (segurança, documentação…),
  cada um com cor e ícone; gravidade, responsável, prazos e evidências (fotos, vídeos, qualquer
  arquivo). **Solução** de cada pendência com evidências de que foi sanada.
- **Programação** das fases (até 5, ex.: completação mecânica, comissionamento, ramp up) com data e
  horário, edição em lote e compartilhamento no WhatsApp.
- **Dashboard** configurável com mais de 25 indicadores e gráficos.
- **Agenda** de marcos e **equipamentos** com controle de calibração.
- **Relatórios**: PDF por torre (ou de várias), Excel completo, **Diário, Semanário e Mês**.
- **Auditoria dos dados**: encontra cadastros incompletos e inconsistências e orienta a correção.
- **Vários usuários** numa pasta do OneDrive/SharePoint: um edita, os outros acompanham em modo
  leitura; quem está lendo pode **solicitar a edição** e a passagem é feita sem conflitos.
- **Notificações** do Windows (mesmo com o programa fechado) e por e-mail para prazos vencendo.
- Cores, logomarcas e cabeçalho do PDF personalizáveis; acessibilidade (fonte maior, cores
  invertidas, negrito); tutorial e tour guiado.

| | |
|---|---|
| ![Resumo da torre](docs/capturas/02_resumo_torre.png) | ![Cadastro de pendência](docs/capturas/03_cadastro_pendencia.png) |
| ![Dashboard](docs/capturas/04_dashboard.png) | ![Programação](docs/capturas/05_programacao.png) |
| ![Auditoria](docs/capturas/06_auditoria.png) | ![Semanário](docs/capturas/07_diario.png) |

## Requisitos

- Windows 10 (1809+) ou Windows 11, **64 bits**; 4 GB de RAM (8 GB recomendado); tela 1366×768
  ou maior.
- **Uso individual:** nada além do Windows.
- **Modo equipe:** internet e o aplicativo **OneDrive** sincronizando a pasta compartilhada.
- Detalhes e solução de problemas: [LEIA-ME_INSTALACAO.txt](LEIA-ME_INSTALACAO.txt).

## ⚠️ Aviso

Este programa é fornecido **"como está", sem garantia de qualquer tipo** (veja a [licença](LICENSE)).
Ele é uma ferramenta de apoio à organização do comissionamento e **não substitui** os
procedimentos, normas, registros oficiais e responsabilidades técnicas exigidos pelo
empreendimento, pela concessionária ou pelos órgãos reguladores. Faça cópias de segurança dos
seus dados.

## Privacidade

O programa não coleta nem envia seus dados para o autor ou para terceiros; não há telemetria.
Veja a [política de privacidade](POLITICA_DE_PRIVACIDADE.md).

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org) *(pedido em análise)*. Detalhes, papéis da equipe e
processo de assinatura: [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md).

## Compilar a partir do código-fonte

Pré-requisitos: Windows, [Python 3.12](https://www.python.org/) e, para o instalador,
[Inno Setup 6](https://jrsoftware.org/isinfo.php).

```bat
git clone https://github.com/tiagoc135/ComissionamentoLT.git
cd ComissionamentoLT
build_windows.bat
```

O script cria um ambiente virtual, instala as dependências, roda o PyInstaller, executa o
autoteste e gera o instalador em `build\instalador\`. Para rodar direto pelo Python:

```bat
pip install -r requirements.txt
python main.py
```

Testes: `pip install -r requirements-build.txt` e `pytest`. A cada envio para o ramo `main`, o
GitHub Actions compila e testa tudo automaticamente (aba **Actions**).

Histórico de versões e detalhes técnicos: [LEIAME.md](LEIAME.md).

## Contribuir

Encontrou um erro ou tem uma sugestão? Abra uma **[issue](../../issues)**. Pull requests são bem-vindos.

## Licença

[MIT](LICENSE) © 2026 Tiago Carvalho Gomes. Componentes de terceiros incluídos no programa compilado
têm suas próprias licenças: veja [AVISOS_DE_TERCEIROS.md](AVISOS_DE_TERCEIROS.md).
