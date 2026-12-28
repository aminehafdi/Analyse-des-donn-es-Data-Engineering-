@echo off
cd /d "%~dp0"
if exist venv\Scripts\python.exe goto lancer
python -c "import streamlit, altair, pandas, numpy, sklearn, matplotlib" >nul 2>&1
if not errorlevel 1 goto global
echo Installation de l'environnement du projet...
python -m venv venv
if errorlevel 1 goto erreur
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto erreur
:lancer
venv\Scripts\python.exe -c "import streamlit, altair, pandas, numpy, sklearn, matplotlib" >nul 2>&1
if not errorlevel 1 goto demarrer
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto erreur
:demarrer
venv\Scripts\python.exe -m streamlit run app.py
goto fin
:global
python -m streamlit run app.py
goto fin
:erreur
echo Echec de l'installation. Verifiez Python 3.12 et la connexion Internet.
:fin
pause
