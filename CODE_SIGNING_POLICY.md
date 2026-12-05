# Code signing policy

*(Política de assinatura de código — versão em português abaixo.)*

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org).

> Status: application to the SignPath Foundation open-source program pending. Until it is
> approved, release files are **not** code-signed; their SHA-256 checksums are published in
> each GitHub Release.

## Scope

Signed artifacts (Windows):

- `ComissionamentoLT.exe` (main program, inside the installer and the portable package)
- `Setup_ComissionamentoLT_<version>.exe` (installer)

Third-party libraries bundled with the program (Python, Qt/PySide6, ReportLab, openpyxl,
Pillow and others listed in [AVISOS_DE_TERCEIROS.md](AVISOS_DE_TERCEIROS.md)) are not
authored by this project and are not signed with the project's certificate.

## Build and release process

- Signed binaries are built **only** by GitHub Actions on GitHub-hosted runners, from the
  public repository, by the workflow [`.github/workflows/build-windows.yml`](.github/workflows/build-windows.yml),
  triggered by publishing a GitHub Release with a version tag (`v*`).
- The workflow runs the automated tests and the program's self-test before anything is
  submitted for signing.
- Every signing request is **manually approved** by an Approver in SignPath.
- The product name ("Comissionamento LT Simplificado") and version in the file metadata
  match the release tag.

## Team roles

| Role | Members |
|---|---|
| Committers and reviewers | [@tiagoc135](https://github.com/tiagoc135) |
| Approvers | [@tiagoc135](https://github.com/tiagoc135) |

Changes from contributors outside the team are accepted only through pull requests reviewed
by a committer. All team members use multi-factor authentication on GitHub and SignPath.

## Privacy policy

This program will not transfer any information to other networked systems unless
specifically requested by the user or the person installing or operating it. The only
exceptions are an internet connectivity check that sends no user data. See the full
[privacy policy](POLITICA_DE_PRIVACIDADE.md).

---

## Política de assinatura de código (português)

Assinatura de código gratuita fornecida por [SignPath.io](https://about.signpath.io), com
certificado da [SignPath Foundation](https://signpath.org). Por isso, o Windows mostra
"SignPath Foundation" como editor do programa.

- São assinados o programa `ComissionamentoLT.exe` e o instalador `Setup_ComissionamentoLT_<versão>.exe`.
- Eles são compilados apenas pelo GitHub Actions, a partir do código público deste repositório,
  e cada assinatura é aprovada manualmente pelo responsável pelo projeto.
- Bibliotecas de terceiros incluídas no programa não são assinadas com este certificado.
- Enquanto o pedido de assinatura não for aprovado, os arquivos são publicados sem assinatura, com
  o código SHA-256 de cada arquivo na página da versão (Release) para conferência.
- Privacidade: veja a [política de privacidade](POLITICA_DE_PRIVACIDADE.md).
