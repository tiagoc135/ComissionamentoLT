@echo off
REM ==========================================================================
REM  Gera o ComissionamentoLT.exe e o instalador (rodar no Windows)
REM  Pré-requisitos: Python 3.12 (python.org, marcar "Add to PATH")
REM                  Inno Setup 6 (opcional, para o instalador): jrsoftware.org
REM ==========================================================================
setlocal
cd /d "%~dp0"

if not exist .venv (
    echo [1/4] Criando ambiente virtual...
    python -m venv .venv || goto :erro
)
call .venv\Scripts\activate.bat

echo [2/4] Instalando dependencias...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt -r requirements-build.txt || goto :erro

echo [3/4] Gerando o executavel...
pyinstaller build\comissionamento.spec --noconfirm --clean ^
    --distpath build\dist --workpath build\work || goto :erro
build\dist\ComissionamentoLT\ComissionamentoLT.exe --autoteste

set ISCC="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
    echo [4/4] Gerando o instalador...
    %ISCC% build\installer.iss || goto :erro
    echo.
    echo Pronto! Instalador em: build\instalador\
) else (
    echo [4/4] Inno Setup nao encontrado - instalador nao gerado.
    echo Programa pronto em: build\dist\ComissionamentoLT\ComissionamentoLT.exe
)
goto :fim

:erro
echo.
echo *** Ocorreu um erro no build. Veja as mensagens acima. ***
exit /b 1

:fim
endlocal
