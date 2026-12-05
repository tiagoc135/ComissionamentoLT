# Política de privacidade / Privacy policy

**Comissionamento LT Simplificado** — válida a partir da versão 0.6.0.

## Resumo

O programa **não coleta, não envia e não vende** dados pessoais ou dados do seu projeto para o
autor nem para terceiros. Não há telemetria, estatísticas de uso, propaganda nem
"atualização automática".

Os seus dados (torres, pendências, fotos, relatórios) ficam **somente** na pasta que você escolhe
no seu computador ou na sua pasta compartilhada do OneDrive/SharePoint, que é controlada por você
ou pela sua empresa.

## Comunicação com a internet

O programa só se comunica com outros sistemas nestes casos:

| Situação | Para onde | O que é enviado | Quando |
|---|---|---|---|
| Verificação de conexão (necessária para o modo multiusuário) | `www.msftconnecttest.com` (teste de conexão da Microsoft, o mesmo que o Windows usa) e conexões de teste a `1.1.1.1` e `8.8.8.8` | Nenhum dado seu. Apenas uma requisição padrão para saber se há internet e medir o tempo de resposta. O endereço IP do computador fica visível para esses serviços, como em qualquer acesso à internet. | Ao abrir o programa e a cada 10 s enquanto ele está aberto |
| E-mail de notificações | O servidor de e-mail (SMTP) que **você** configurar | As mensagens de prazo de pendências que você configurou, para os destinatários que você informou | Somente se você ativar o envio de e-mail nas configurações |
| Compartilhar no WhatsApp | `wa.me` / `api.whatsapp.com`, abertos no seu navegador | O texto que você revisou na tela | Somente quando você clica em "Abrir no WhatsApp" |
| Links e arquivos | O navegador ou programa padrão do Windows | — | Somente quando você clica |

A sincronização da pasta compartilhada é feita pelo **aplicativo OneDrive da Microsoft**, não
por este programa. O uso do OneDrive segue a política de privacidade da Microsoft:
https://privacy.microsoft.com/. O uso do WhatsApp segue a política da WhatsApp/Meta:
https://www.whatsapp.com/legal/privacy-policy.

## Dados guardados no seu computador

- **Preferências do usuário** (nome de usuário, pasta escolhida, notificações, acessibilidade):
  `%APPDATA%\ComissionamentoLT`. A senha de e-mail (SMTP), se informada, é protegida pela
  criptografia do próprio Windows (DPAPI) e só pode ser lida pela sua conta do Windows.
- **Cópias locais do banco de dados** (trabalho e leitura): `%LOCALAPPDATA%\ComissionamentoLT`.
- **Dados do projeto**: na pasta de dados escolhida por você.
- O **nome de usuário** que você informa aparece para os outros usuários da mesma pasta
  compartilhada (quem está editando, quem está online) e no histórico de alterações do projeto.

## Alterações no sistema

O instalador só altera o computador com o seu consentimento: instala o programa na pasta escolhida,
cria atalhos e, **se você marcar a opção** "Avisar prazos de pendências mesmo com o programa
fechado", registra um pequeno agente de notificações para iniciar com o Windows. Para remover
tudo, use *Configurações → Aplicativos → Comissionamento LT Simplificado → Desinstalar* (a pasta
de dados do projeto não é apagada).

## Contato

Dúvidas ou problemas: abra uma *issue* no repositório do projeto no GitHub.

---

## English summary

Comissionamento LT Simplificado does **not** collect or transmit any personal or project data to
the author or third parties. There is no telemetry, analytics, advertising or auto-update.
Network access is limited to: (1) a connectivity check against `www.msftconnecttest.com`,
`1.1.1.1` and `8.8.8.8` (no user data is sent); (2) e-mail notifications through an SMTP
server **configured by the user**, only if the user enables them; (3) opening WhatsApp links in
the browser, only when the user clicks. Project data stays in the folder chosen by the user
(local or OneDrive/SharePoint, synchronized by Microsoft OneDrive, not by this program). The
installer registers a startup notification agent only if the user selects that option, and the
program can be fully removed with the standard Windows uninstaller.
