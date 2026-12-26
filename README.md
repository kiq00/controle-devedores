# Controle de Devedores

Aplicação web em Python (FastAPI + SQLAlchemy + SQLite) e HTML/CSS/JS puro para controle de devedores, parcelas no mês vigente e abatimento de pagamentos. Projeto de estudo e portfólio (MVP funcional).

## Stack
- **Back-end:** FastAPI, Pydantic, SQLAlchemy, Uvicorn
- **Banco:** SQLite (`devedores.db` gerado localmente, ignorado no Git)
- **Front-end:** HTML5, CSS3, JavaScript (`fetch`)

## Como executar localmente

1. Clone e entre na pasta:
   ```bash
   git clone [https://github.com/kiq00/controle-devedores.git](https://github.com/kiq00/controle-devedores.git)
   cd controle-devedores

Crie o venv e instale as dependências:

PowerShell
python -m venv venv
.\venv\Scripts\python.exe -m pip install fastapi uvicorn sqlalchemy pydantic
Suba a API:

PowerShell
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload
Abra frontend/index.html no navegador (Swagger em http://127.0.0.1:8000/docs).

Funcionalidades e próximos passos
[x] Cadastro de devedores, despesas parceladas e pagamentos com cálculo de saldo

[ ] Filtro de mês/ano no resumo

[ ] Histórico e edição/exclusão de lançamentos

[ ] requirements.txt e testes automatizados

Autor
Caique Oliveira (@kiq00)