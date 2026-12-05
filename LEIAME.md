# Comissionamento LT Simplificado — v0.7.0

## O que já funciona
- Escolha do **diretório de dados** na primeira execução (e troca depois, em Arquivo ou Configurações)
- Banco SQLite com toda a estrutura (torres, campos, pendências, soluções, anexos, histórico, configurações)
- **Backup automático** a cada abertura (mantém os 10 últimos) + backup manual
- Tela principal com **grade de torres** (rápida com centenas/milhares), busca sem acento, filtro por status
  e por qualquer campo (ex.: Trecho), legenda clicável com contadores
- **Sinalização** por status: impeditiva / não impeditiva / liberada / não inspecionada
- **Cadastro de torre** com os campos padrão (trecho, tipo, fundações dos pés A–D, estais A–D, mastro central)
  + botão **“+ Campo personalizado”** direto no cadastro
- **Cadastro em lote** (ex.: T-001 a T-230)
- **Gerenciar campos**: criar, editar, reordenar, ocultar, reativar e excluir (inclusive os padrão).
  Tipos: texto curto, texto longo, número, data, lista de opções, sim/não
- **Resumo da torre** (dados cadastrais + área de pendências)

> Instalação, avisos do Windows (SmartScreen/antivírus), requisitos e solução de problemas:
> veja **LEIA-ME_INSTALACAO.txt** (também no menu Ajuda e no menu Iniciar).

## Novidades da v0.7.0
- **Modo uso individual**: na primeira execução (ou em Arquivo → Trocar pasta de dados / modo de
  uso) escolha entre *uso individual* (pasta no computador, sem internet, sem OneDrive e sem trava
  de edição) e *trabalho em equipe* (como antes). A escolha fica registrada por pasta; pastas já
  usadas em equipe (com `.sessao`) sempre abrem no modo equipe, para não haver conflito.
- **Projeto de exemplo**: LT fictícia com 120 torres em 3 trechos, pendências de vários tipos
  (com fotos ilustrativas e soluções), programação, agenda e equipamentos — na tela de
  boas-vindas ou em Ajuda → Abrir o projeto de exemplo.
- Na tela de “Sem conexão” do modo equipe, o botão “Outra pasta ou uso individual…” permite
  continuar sozinho.
- Código aberto (licença MIT), README, política de privacidade e de assinatura de código;
  GitHub Actions anexa instalador, .zip portátil e SHA-256 a cada Release publicada.

## Novidades da v0.6.0
- **Tipos de pendência configuráveis** (Cadastros → Tipos de pendência): além de impeditiva e não
  impeditiva, crie até 12 tipos (Segurança, Documentação, Meio ambiente…), cada um com efeito
  (impede ou não o comissionamento), cor, ícone e prioridade de sinalização na tela principal.
- **Solicitar edição**: quem está em leitura pede a edição; quem edita tem 15 s para aceitar
  (sem resposta = recusa automática). Ao aceitar, o programa publica os dados, reserva a edição
  para o solicitante e só a entrega depois que o OneDrive terminou de levar o banco publicado ao
  outro computador (conferência por hash + folga de 5 s) — sem risco de conflito.
- **Importar torres de planilha Excel** (modelo pronto, prévia com erros/avisos, atualização
  opcional das torres existentes; aceita planilhas próprias reconhecendo os cabeçalhos).
- **Sigla da torre**, exibida logo abaixo do nome no botão da tela principal.
- **Tipos de torre**: Autoportante, Estaiada monomastro e Estaiada dois mastros em V vêm
  pré-definidos (ajustáveis, não excluíveis); crie e exclua quantos outros tipos quiser
  (botão “Duplicar como novo tipo”).
- **Filtros por trecho e sigla** nas abas Pendências e Programação.
- **Horário na programação** (cadastro, lote, edição em lote, lista, PDF, Excel e WhatsApp).
- **Ferramentas → Auditoria dos dados**: encontra erros, cadastros incompletos e inconsistências
  e orienta a correção (“Abrir para corrigir”); exporta a lista para Excel.
- **Relatórios → Diário, Semanário e Mês**: pendências que vencem, já vencidas, programação,
  agenda, calibrações e notificações do período, na tela, em PDF ou no WhatsApp.
- Aba “Sobre o criador” removida.
- **LEIA-ME_INSTALACAO.txt**: instalação, avisos de segurança do Windows, requisitos mínimos e
  problemas comuns.

## Novidades da v0.5.0
- **Cadastros → Pré-definições** (listas suspensas): trechos, tipos de fundação, responsáveis,
  quem identifica, locais na torre, categorias, **gravidade da pendência**, equipes, locais de
  guarda e tipos de evento. Os campos continuam aceitando digitação livre.
- **Tipos de torre**: cada tipo define quantos **pés, estais, mastros, fases elétricas e cabos**
  existem. O cadastro da torre monta a grade de fundações/componentes conforme o tipo escolhido
  (as fundações antigas foram migradas automaticamente).
- **Fases do projeto**: até 5 fases criadas pelo usuário (pré-comissionamento, completação
  mecânica, comissionamento, ramp up…) com cor e **ordem de execução**; o programa avisa quando
  uma fase é registrada antes das anteriores.
- **Programação em lote**: editar data programada, data executada, situação e responsável de
  várias linhas de uma vez; excluir em lote; compartilhar no WhatsApp e exportar PDF/Excel de um
  período escolhido.
- **Agenda** de marcos e eventos (calendário + lista, atrasados em destaque).
- **Equipamentos** por fase: código, situação, calibração com alerta de vencimento, responsável,
  local de guarda, previsão de uso, outras informações e fotos.
- **Exportar torres em lote**: escolher várias torres (todas, filtradas, faixa ou marcando na
  lista) e gerar PDF (um por torre ou único) ou Excel.
- **Compartilhar no WhatsApp**: botão no resumo de cada torre (texto organizado, editável).
- **Torres agrupadas por trecho** na tela principal (seções recolhíveis).
- **Dashboard configurável**: 26 indicadores/gráficos no catálogo; “+ Adicionar”, “⋮” em cada
  quadro (tipo de gráfico, ordem, remover) e “Personalizar…” (marcar e arrastar). Fica salvo por
  usuário.
- **Indicador de sinal da internet** (barras) ao lado do sino.
- **Acessibilidade** (menu Exibir): aumentar/diminuir fonte (Ctrl + / Ctrl −, Ctrl 0 volta ao
  padrão), inverter cores e texto em negrito — preferência local de cada computador.
- **Ajuda → Tutorial** e **Tour guiado** (oferecido na primeira execução).

## Novidades da v0.4.0 — todos os requisitos do projeto
- **Configurações → aparência** (quem está editando altera; vale para todos):
  - cores da interface e do relatório PDF: 5 paletas prontas, 22 cores prontas por item,
    código HEX ou seletor completo de cores;
  - até **3 logomarcas**, cada uma marcada para aparecer na interface e/ou no PDF;
  - **sinalização** de cada situação da torre: cor + ícone (24 opções);
  - nome da LT e empresa; título do relatório; **Código, Revisão e Data** do documento,
    cada um com “Mostrar no PDF” (data vazia = data em que o PDF é gerado).
- **Dashboard**: torres inspecionadas, liberadas e com impeditiva; pendências abertas
  (impeditivas / não impeditivas), vencidas e perto do prazo (clique leva à lista); tempo médio
  de resolução (geral, impeditivas, não impeditivas), % resolvidas no prazo, idade média das
  abertas; gráficos de situação das torres, status das pendências, abertas por trecho, por
  categoria, evolução semanal; avanço da completação mecânica e do comissionamento;
  pendências por responsável. Filtro por trecho.
- **Relatório PDF por torre** (botão no resumo da torre, ou *Relatórios → Relatórios PDF*):
  cabeçalho com logomarcas e o bloco Código/Revisão/Data no canto superior direito em todas as
  páginas, dados cadastrais, programação, lista de pendências e detalhamento de cada pendência
  (abertas e sanadas) com fotos, lista de vídeos/documentos (com link) e soluções com suas
  evidências. Também gera de várias torres (um arquivo por torre ou um PDF único).
  Os PDFs ficam em `relatorios/`.
- **Exportar para Excel** (botão na tela de torres ou *Relatórios*): abas Resumo, Torres (com
  todos os campos, inclusive personalizados), Pendências, Soluções, Anexos (com link para o
  arquivo), Programação e Campos. Os arquivos ficam em `exportacoes/`.
- Relatórios, Excel e dashboard funcionam também em modo somente leitura.

## Novidades da v0.3.0 — vários usuários na mesma pasta do OneDrive
- **Identificação obrigatória**: na 1ª vez em cada computador o programa pede o nome do usuário
  (pode ser alterado em *Usuário → Alterar meu nome*).
- **Conexão obrigatória**: só abre com internet e acesso à pasta compartilhada do OneDrive
  (e com o OneDrive em execução). Se a conexão cair durante o uso, a edição é bloqueada na hora e
  só volta depois que a conexão é restabelecida e a trava é revalidada.
- **Trava de edição**: só uma pessoa edita por vez. A trava fica em `.sessao/edicao.json` na
  pasta compartilhada (usuário, computador, início e heartbeat a cada 15 s). Quem abrir enquanto
  alguém edita entra em **modo somente leitura** (consulta, evidências, notificações; botões de
  cadastro/edição/exclusão/anexo bloqueados) e vê no topo quem está editando.
- Ao assumir a edição, o programa grava a trava, **espera 3 s e relê** para confirmar.
- **Liberar edição** (ou fechar o programa) remove a trava na hora. Trava sem heartbeat por
  **mais de 2 minutos** (queda de energia, travamento, sem internet) expira e outro pode assumir.
- **Quem está online**: caixa no topo com os usuários conectados e quem está editando.
- **Atualizar dados**: recarrega o que foi publicado na pasta compartilhada; o programa avisa
  quando outro usuário publicou alterações.
- Evidências salvas por torre/pendência com nome único (data-hora + UUID).
- Preferências de notificação e e-mail agora são **de cada usuário** (ficam no computador).
  Ative o envio de e-mail em apenas um computador da equipe.

### Como funciona por dentro (resumo)
- Ninguém abre o banco diretamente dentro da pasta do OneDrive (isso causa “cópias de conflito”).
  Quem edita trabalha numa cópia local e **publica** o banco na pasta compartilhada após cada
  alteração (arquivo temporário + troca atômica). Quem lê usa uma cópia local atualizada.
- Cópias locais ficam em `%LOCALAPPDATA%\ComissionamentoLT\dados\…` (não sincronizadas).
- Se o OneDrive criar uma cópia de conflito do banco, o programa avisa na barra do topo.

## Novidades da v0.2.0
- **Janelas ajustadas à tela**: nenhuma janela fica maior que a tela; o conteúdo rola e os botões
  Salvar/Cancelar ficam sempre visíveis. Barras de botões quebram linha em telas estreitas.
- **Pendências**: cadastro (impeditiva/não impeditiva, categoria, local, quem identificou,
  responsável, prazo, status) com evidências (fotos, vídeos, documentos, qualquer arquivo —
  também arrastando e soltando). Botão **“Cadastrar solução para essa pendência”** com texto,
  verificação e evidências. Aba **Pendências** com a lista geral e filtros.
- **Central de notificações** (sino no topo + aba Notificações):
  - avisa pendências com prazo **vencido** e **próximo do vencimento** (nº de dias configurável);
  - **notificação do Windows mesmo com o programa fechado** — um agente leve fica na bandeja
    (ao lado do relógio) e inicia junto com o Windows;
  - **e-mail** de resumo (Microsoft 365, Gmail ou servidor da empresa). A senha fica guardada só
    no computador, protegida pelo Windows;
  - configuração de frequência de verificação e de repetição dos avisos.
- **Programação**: completação mecânica e comissionamento por torre — calendário, lista,
  quadro por torre, programação em lote (por faixa de torres) e “marcar como executada”.

## Configurar o e-mail
Aba **Notificações → Configurar avisos**: escolha o modelo (Microsoft 365 ou Gmail), preencha
usuário, senha, remetente e destinatários, clique em **Enviar e-mail de teste** e depois em
**Salvar configurações**. Com verificação em duas etapas, use uma “senha de app”.



## Gerar o .exe no Windows
**Opção A — no seu computador**
1. Instale o Python 3.12 (python.org, marque “Add python.exe to PATH”)
2. (Opcional) Instale o Inno Setup 6 (jrsoftware.org) para gerar o instalador
3. Dê dois cliques em `build_windows.bat`
4. Resultado: `build\instalador\Setup_ComissionamentoLT_0.6.0.exe`
   (sem o Inno Setup: `build\dist\ComissionamentoLT\ComissionamentoLT.exe`)

**Opção B — automático na nuvem (sem instalar nada)**
Suba esta pasta para um repositório no GitHub. O fluxo `.github/workflows/build-windows.yml`
gera o instalador e uma versão portátil a cada envio: aba **Actions → ComissionamentoLT-windows**.

## Rodar direto pelo Python (desenvolvimento)
```
pip install -r requirements.txt
python main.py
```
Testes: `pip install -r requirements-build.txt` e depois `pytest`.

## Estrutura
```
main.py                     ponto de entrada
comissionamento/app         inicialização, configuração local (APPDATA), caminhos
comissionamento/core        regras de negócio puras (status da torre, ordenação…)
comissionamento/data        banco, migrações, valores padrão, repositórios
comissionamento/services    casos de uso (a interface só conversa com esta camada)
comissionamento/ui          janela, abas, diálogos, grade, tema
build/                      PyInstaller (.spec), Inno Setup (.iss), ícone
```
