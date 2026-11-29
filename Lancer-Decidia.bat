@echo off
rem Lance Decidia : double-cliquer sur ce fichier.
rem Au premier lancement, cree l'environnement virtuel et installe les dependances.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Premier lancement : creation de l'environnement...
    python -m venv .venv || goto :erreur
    ".venv\Scripts\python" -m pip install -r requirements.txt || goto :erreur
)

start "" ".venv\Scripts\pythonw.exe" -m decidia.main
exit /b 0

:erreur
echo.
echo Echec de l'installation. Verifiez que Python 3.11+ est installe et dans le PATH.
pause
exit /b 1
