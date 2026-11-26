@echo off
rem Abre o site do Estacionamento Inteligente (clique duas vezes neste arquivo).
rem O navegador abre sozinho em http://localhost:8501. Para fechar, feche esta janela.
cd /d "%~dp0"
python -m streamlit run app.py
if errorlevel 1 (
    echo.
    echo Nao deu certo. Se aparecer "python nao encontrado", tente trocar "python" por "py" neste arquivo.
    echo Se faltar algum pacote, rode:  pip install -r requirements.txt
    pause
)
