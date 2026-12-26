from datetime import date
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database import Base, SessionLocal, engine
from backend.models import Devedor, Despesa, Pagamento

# Garante que as tabelas existam ao iniciar a API
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Controle de Devedores API", version="0.1.0")

# Permite que o front-end (aberto em outra porta/arquivo) converse com a API com segurança
app.add_middleware(
    CORSMiddleware, 
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],

)

# --- Schemas (validação de entrada e formato de saída com Pydantic) ---
class DevedorCreate(BaseModel):
    nome: str = Field(...,min_length=1, max_length=120)
    telefone: Optional[str] = Field(default=None, max_length=30)


class DevedorOut(BaseModel):
    id: int
    nome: str
    telefone: Optional[str]

    class Config:
        from_attributes = True

class DespesaCreate(BaseModel):
    devedor_id: int
    descricao: str = Field(..., min_length=1, max_length=150)
    valor_total: float = Field(..., gt=0)
    cartao_ou_conta: str = Field(..., min_length=1, max_length=80)
    total_parcelas: int = Field(default=1, ge=1)
    data_compra: date = Field(default_factory=date.today)


class DespesaDetalheOut(BaseModel):
    id: int
    descricao: str
    valor_total: float
    cartao_ou_conta: str
    total_parcelas: int
    valor_parcela: float
    data_compra: date
    parcela_mes_vigente: Optional[int]
    valor_mes_vigente: float
    ativa_no_mes_vigente: bool

class PagamentoCreate(BaseModel):
    devedor_id: int
    valor_pago: float = Field(..., gt=0)
    data_pagamento: date = Field(default_factory=date.today)
    observacao: Optional[str] = Field(default=None, max_length=150)

class ResumoMensalDevedor(BaseModel):
    devedor_id: int
    nome: str
    ano: int
    mes: int
    total_parcelas_mes_vigente: float
    total_acumulado_ate_mes: float
    total_pago: float
    saldo_devedor: float
    despesas: List[DespesaDetalheOut]

# --- Dependência de sessão do banco ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Funções auxiliares de regra de negócio ---
def diferenca_meses(inicio: date, fim: date) -> int:
    """Retorna quantos meses existem entre a data inicial e a data final."""
    return (fim.year - inicio.year) *12 + (fim.month - inicio.month)

def calcular_resumo_devedor(db: Session, devedor: Devedor, ano: int, mes: int) -> ResumoMensalDevedor:
    referencia = date(ano, mes, 1)
    total_parcelas_mes = 0.0
    total_acumulado = 0.0
    despesas_formatadas: List[DespesaDetalheOut] = []

    for despesa in devedor.despesas:
        diff = diferenca_meses(despesa.data_compra, referencia)
        valor_parcela = despesa.valor_parcela

        # Parcela ativa no mês consultado (ex.: 0 -> 1ª parcela, 1 -> 2ª parcela)
        ativa_no_mes = 0 <= diff < despesa.total_parcelas
        parcela_atual_num = (diff + 1) if ativa_no_mes else None
        valor_no_mes = round(valor_parcela, 2) if ativa_no_mes else 0.0

        # Quantas parcelas já entraram até o mês de referência
        if diff < 0:
            parcelas_vencidas_ou_atuais = 0
        else:
            parcelas_vencidas_ou_atuais = min(diff + 1, despesa.total_parcelas)

        total_parcelas_mes += valor_no_mes
        total_acumulado += round(parcelas_vencidas_ou_atuais * valor_parcela, 2)

        despesas_formatadas.append(
            DespesaDetalheOut(
                id=despesa.id,
                descricao=despesa.descricao,
                valor_total=despesa.valor_total,
                cartao_ou_conta=despesa.cartao_ou_conta,
                total_parcelas=despesa.total_parcelas,
                valor_parcela=valor_parcela,
                data_compra=despesa.data_compra,
                parcela_mes_vigente=parcela_atual_num,
                valor_mes_vigente=valor_no_mes,
                ativa_no_mes_vigente=ativa_no_mes,
            )
        )
    total_pago = round(sum(p.valor_pago for p in devedor.pagamentos), 2)
    saldo_devedor = round(total_acumulado - total_pago, 2)

    return ResumoMensalDevedor(
        devedor_id=devedor.id,
        nome=devedor.nome,
        ano=ano,
        mes=mes,
        total_parcelas_mes_vigente=round(total_parcelas_mes, 2),
        total_acumulado_ate_mes=round(total_acumulado, 2),
        total_pago=total_pago,
        saldo_devedor=saldo_devedor,
        despesas=despesas_formatadas,
    )

# --- Rotas (Endpoints) ---

@app.post("/devedores", response_model=DevedorOut, status_code=201)
def criar_devedor(dados: DevedorCreate, db: Session = Depends(get_db)):
    novo_devedor = Devedor(nome=dados.nome.strip(), telefone=dados.telefone)
    db.add(novo_devedor)
    db.commit()
    db.refresh(novo_devedor)
    return novo_devedor


@app.get("/devedores", response_model=List[DevedorOut])
def listar_devedores(db: Session = Depends(get_db)):
    return db.query(Devedor).order_by(Devedor.nome.asc()).all()


@app.post("/despesas", response_model=DespesaDetalheOut, status_code=201)
def criar_despesa(dados: DespesaCreate, db: Session = Depends(get_db)):
    devedor = db.query(Devedor).filter(Devedor.id == dados.devedor_id).first()
    if not devedor:
        raise HTTPException(status_code=404, detail="Devedor não encontrado.")

    nova_despesa = Despesa(
        devedor_id=dados.devedor_id,
        descricao=dados.descricao.strip(),
        valor_total=dados.valor_total,
        cartao_ou_conta=dados.cartao_ou_conta.strip(),
        total_parcelas=dados.total_parcelas,
        data_compra=dados.data_compra,
    )
    db.add(nova_despesa)
    db.commit()
    db.refresh(nova_despesa)

    hoje = date.today()
    diff = diferenca_meses(nova_despesa.data_compra, date(hoje.year, hoje.month, 1))
    ativa = 0 <= diff < nova_despesa.total_parcelas

    return DespesaDetalheOut(
        id=nova_despesa.id,
        descricao=nova_despesa.descricao,
        valor_total=nova_despesa.valor_total,
        cartao_ou_conta=nova_despesa.cartao_ou_conta,
        total_parcelas=nova_despesa.total_parcelas,
        valor_parcela=nova_despesa.valor_parcela,
        data_compra=nova_despesa.data_compra,
        parcela_mes_vigente=(diff + 1) if ativa else None,
        valor_mes_vigente=nova_despesa.valor_parcela if ativa else 0.0,
        ativa_no_mes_vigente=ativa,
    )


@app.post("/pagamentos", status_code=201)
def registrar_pagamento(dados: PagamentoCreate, db: Session = Depends(get_db)):
    devedor = db.query(Devedor).filter(Devedor.id == dados.devedor_id).first()
    if not devedor:
        raise HTTPException(status_code=404, detail="Devedor não encontrado.")

    novo_pagamento = Pagamento(
        devedor_id=dados.devedor_id,
        valor_pago=dados.valor_pago,
        data_pagamento=dados.data_pagamento,
        observacao=dados.observacao,
    )
    db.add(novo_pagamento)
    db.commit()
    db.refresh(novo_pagamento)

    hoje = date.today()
    resumo_atualizado = calcular_resumo_devedor(db, devedor, hoje.year, hoje.month)
    return {
        "mensagem": "Pagamento registrado com sucesso.",
        "pagamento_id": novo_pagamento.id,
        "resumo_atualizado": resumo_atualizado,
    }


@app.get("/devedores/{devedor_id}/resumo", response_model=ResumoMensalDevedor)
def obter_resumo_mensal(
    devedor_id: int,
    ano: Optional[int] = None,
    mes: Optional[int] = None,
    db: Session = Depends(get_db),
):
    devedor = db.query(Devedor).filter(Devedor.id == devedor_id).first()
    if not devedor:
        raise HTTPException(status_code=404, detail="Devedor não encontrado.")

    hoje = date.today()
    ano_alvo = ano or hoje.year
    mes_alvo = mes or hoje.month

    if not (1 <= mes_alvo <= 12):
        raise HTTPException(status_code=400, detail="Mês deve estar entre 1 e 12.")

    return calcular_resumo_devedor(db, devedor, ano_alvo, mes_alvo)