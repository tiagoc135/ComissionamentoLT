# Avisos de terceiros / Third-party notices

O **Comissionamento LT Simplificado** é distribuído sob a licença MIT (arquivo `LICENSE`).
O programa compilado para Windows (instalador e versão portátil) inclui os componentes de
código aberto abaixo, cada um sob a sua própria licença. Os textos completos das licenças estão
nos links indicados e, quando o componente os fornece, dentro da pasta `_internal` do programa
instalado.

*Comissionamento LT Simplificado is MIT-licensed. The Windows build bundles the open-source
components below, each under its own license.*

| Componente | Uso no programa | Licença | Código-fonte / licença |
|---|---|---|---|
| Python 3.12 (CPython) | ambiente de execução | PSF License 2.0 | https://www.python.org/ — https://docs.python.org/3/license.html |
| Qt 6 (via PySide6-Essentials) | interface gráfica | **LGPL v3** | https://www.qt.io/ — https://code.qt.io/ |
| PySide6 / Shiboken6 | ligação Python ↔ Qt | **LGPL v3** | https://wiki.qt.io/Qt_for_Python — https://code.qt.io/cgit/pyside/pyside-setup.git/ |
| ReportLab | relatórios em PDF | BSD 3-Clause | https://www.reportlab.com/opensource/ |
| openpyxl | planilhas Excel | MIT | https://foss.heptapod.net/openpyxl/openpyxl |
| et-xmlfile | dependência do openpyxl | MIT | https://foss.heptapod.net/openpyxl/et_xmlfile |
| Pillow (e bibliotecas de imagem que inclui: libjpeg-turbo, libpng, zlib, FreeType, entre outras) | fotos e logomarcas | MIT-CMU (HPND) + licenças das bibliotecas | https://github.com/python-pillow/Pillow — https://github.com/python-pillow/Pillow/blob/main/LICENSE |
| charset-normalizer | dependência do ReportLab | MIT | https://github.com/jawah/charset_normalizer |
| SQLite | banco de dados | Domínio público | https://www.sqlite.org/copyright.html |
| OpenSSL (libssl/libcrypto) | conexões seguras (e-mail) | Apache 2.0 | https://www.openssl.org/source/license.html |
| libffi | dependência do Python | MIT | https://github.com/libffi/libffi |
| Microsoft Visual C++ Runtime (VCRUNTIME140) | dependência do Python | Licença de redistribuição da Microsoft | https://visualstudio.microsoft.com/license-terms/ |
| PyInstaller (bootloader) | empacotamento do .exe | GPL 2.0 com exceção de bootloader (permite distribuir o programa sob qualquer licença) | https://pyinstaller.org/en/stable/license.html |
| Inno Setup | instalador | Licença do Inno Setup (uso livre) | https://jrsoftware.org/files/is/license.txt |

## Sobre a LGPL (Qt / PySide6)

O Qt e o PySide6 são usados sem modificações, como bibliotecas separadas (arquivos `.dll` e
`.pyd` dentro de `_internal\PySide6` e `_internal\shiboken6`). Conforme a LGPL v3, você pode
substituí-los por outra versão compatível sem precisar recompilar o programa, e o código-fonte
dessas bibliotecas está disponível nos endereços acima. O código-fonte completo deste programa
está no repositório do projeto no GitHub, e as instruções para compilá-lo estão no `README.md`.

*Qt and PySide6 are used unmodified as dynamically linked libraries; under the LGPL v3 you may
replace them with a compatible version. Their source code is available at the links above.*
