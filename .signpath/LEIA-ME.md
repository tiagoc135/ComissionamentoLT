# Configuração do SignPath (usar depois da aprovação da SignPath Foundation)

O roteiro `.github/workflows/build-windows.yml` envia dois pedidos de assinatura em cada Release
publicada (tag `v*`), e cada um usa uma "artifact configuration" cadastrada no site do SignPath:

| Slug no SignPath | Arquivo modelo | O que assina |
|---|---|---|
| `programa` | `artifact-configuration-programa.xml` | `ComissionamentoLT.exe` (dentro da pasta do programa) |
| `instalador` | `artifact-configuration-instalador.xml` | `Setup_ComissionamentoLT_<versão>.exe` |

Passos (no site app.signpath.io, depois de aprovado):
1. Instale o aplicativo do SignPath no GitHub e conecte este repositório.
2. No projeto, crie as duas *artifact configurations* com os slugs acima, colando o conteúdo
   dos arquivos modelo (confira a sintaxe com a documentação atual do SignPath).
3. Anote o *Organization ID*, o *project slug* e o *signing policy slug* (política
   "release-signing", com aprovação manual).
4. Gere um *API token* para um usuário de CI com permissão de enviar pedidos de assinatura.
5. No GitHub: Settings → Secrets and variables → Actions:
   - Secret `SIGNPATH_API_TOKEN` = o token;
   - Variables `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT_SLUG`, `SIGNPATH_SIGNING_POLICY_SLUG`.
6. Publique uma Release nova (ex.: tag `v0.6.1`). O GitHub Actions compila, pede a assinatura e
   espera a sua aprovação no SignPath; depois monta o instalador, pede a segunda assinatura e
   anexa os arquivos assinados à Release.
7. Atualize o README e o CODE_SIGNING_POLICY.md, retirando "(pedido em análise)".
