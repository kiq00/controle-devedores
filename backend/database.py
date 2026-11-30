from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

#define o caminho e o tipo de banco de dados (arquivo local SQLite)
URL_BANCO = "sqlite:///./devedores.db"

# cria o motor de conexao. check_same_thread=false exigido pelo SQLite no FastAPI
engine = create_engine(URL_BANCO, connect_args={"check_same_thread": False})

#Fabrica de sessoes: cada requisicao usara uma sessao isolada para ler/gravar dados
SessionLocal = sessionmaker (autocommit=False, autoflush=False, bind=engine)

# Classe base da qual todas as nossas tabelas (modelos) vão herdar
Base = declarative_base()