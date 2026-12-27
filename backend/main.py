import calendar
from datetime import date
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, Query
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
    data_vencimento: date
    observacao: Optional[str] = Field(default=None, max_length=255)

class DespesaDetalheOut(BaseModel):
    id: int
    descricao: str
    valor_total: float
    cartao_ou_conta: str
    total_parcelas: int
    valor_parcela: float
    data_compra: date
    data_vencimento: date
    data_vencimento_mes: Optional[date] = None
    observacao: Optional[str] = None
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

class DespesaUpdate(BaseModel):
    descricao: Optional[str] = Field(default=None, min_length=1, max_length=150)
    valor_total: Optional[float] = Field(default=None, gt=0)
    cartao_ou_conta: Optional[str] = Field(default=None, min_length=1, max_length=80)
    total_parcelas: Optional[int] = Field(default=None, ge=1)
    data_compra: Optional[date] = None
    data_vencimento: Optional[date] = None
    observacao: Optional[str] = Field(default=None, max_length=255)

class PagamentoOut(BaseModel):
    id: int
    devedor_id: int
    valor_pago: float
    data_pagamento: date
    observacao: Optional[str]

    class Config:
        from_attributes = True

class PagamentoUpdate(BaseModel):
    valor_pago: Optional[float] = Field(default=None, gt=0)
    data_pagamento: Optional[date] = None
    observacao: Optional[str] = Field(default=None, max_length=150)
# --- Dependência de sessão do banco ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Funções auxiliares de regra de negócio ---
def adicionar_meses_mantendo_dia(data_base: date, meses: int) -> date:
    ano_alvo = data_base.year + (data_base.month - 1 + meses) // 12
    mes_alvo = (data_base.month - 1 + meses) % 12 + 1
    ultimo_dia = calendar.monthrange(ano_alvo, mes_alvo)[1]
    return date(ano_alvo, mes_alvo, min(data_base.day, ultimo_dia))

def fim_do_mes(ano: int, mes: int) -> date:
    return date(ano, mes, calendar.monthrange(ano, mes)[1])

def diferenca_meses(inicio: date, fim: date) -> int:
    """Retorna quantos meses existem entre a data inicial e a data final."""
    return (fim.year - inicio.year) *12 + (fim.month - inicio.month)

def calcular_resumo_devedor(db: Session, devedor: Devedor, ano: int, mes: int) -> ResumoMensalDevedor:
    referencia = date(ano, mes, 1)
    total_parcelas_mes = 0.0
    total_acumulado = 0.0
    despesas_formatadas: List[DespesaDetalheOut] = []

    limite_mes = fim_do_mes(ano, mes)

    for despesa in devedor.despesas:
        valor_parcela = float(despesa.valor_total) / despesa.total_parcelas
        venc_no_mes: Optional[date] = None
        parcela_atual_num: Optional[int] = None
        ativa_no_mes = False
        parcelas_vencidas_ou_atuais = 0

        for k in range(despesa.total_parcelas):
            venc_k = adicionar_meses_mantendo_dia(despesa.data_vencimento, k)
            if venc_k <= limite_mes:
                parcelas_vencidas_ou_atuais += 1
            if venc_k.year == ano and venc_k.month == mes:
                ativa_no_mes = True
                parcela_atual_num = k + 1
                venc_no_mes = venc_k

        valor_no_mes = round(valor_parcela, 2) if ativa_no_mes else 0.0
        total_parcelas_mes += valor_no_mes
        total_acumulado += round(parcelas_vencidas_ou_atuais * valor_parcela, 2)

        despesas_formatadas.append(
            DespesaDetalheOut(
                id=despesa.id,
                descricao=despesa.descricao,
                valor_total=despesa.valor_total,
                cartao_ou_conta=despesa.cartao_ou_conta,
                total_parcelas=despesa.total_parcelas,
                valor_parcela=round(valor_parcela, 2),
                data_compra=despesa.data_compra,
                data_vencimento=despesa.data_vencimento,
                data_vencimento_mes=venc_no_mes,
                observacao=despesa.observacao,
                parcela_mes_vigente=parcela_atual_num,
                valor_mes_vigente=valor_no_mes,
                ativa_no_mes_vigente=ativa_no_mes,
            )
        )
    total_pago = round(
      sum(p.valor_pago for p in devedor.pagamentos if p.data_pagamento <= limite_mes),
      2,
    )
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
        data_vencimento=dados.data_vencimento,
        observacao=dados.observacao,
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
        data_vencimento=nova_despesa.data_vencimento,
        data_vencimento_mes=nova_despesa.data_vencimento if ativa else None,
        observacao=nova_despesa.observacao,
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

@app.get("/devedores/{devedor_id}/lancamentos")
def listar_lancamentos(
    devedor_id: int,
    ano: Optional[int] = Query(default=None, ge=2000, le=2100),
    mes: Optional[int] = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
):
    devedor = db.query(Devedor).filter(Devedor.id == devedor_id).first()
    if not devedor:
        raise HTTPException(status_code=404, detail="Devedor não encontrado.")

    despesas_filtradas = []
    for d in devedor.despesas:
        valor_parcela = round(float(d.valor_total) / d.total_parcelas, 2)
        parcelas_lista = [
            {
                "parcela": k + 1,
                "total_parcelas": d.total_parcelas,
                "vencimento": adicionar_meses_mantendo_dia(d.data_vencimento, k).isoformat(),
                "valor_parcela": valor_parcela,
            }
            for k in range(d.total_parcelas)
        ]
        if ano and mes:
            parcelas_lista = [
                p for p in parcelas_lista
                if p["vencimento"].startswith(f"{ano:04d}-{mes:02d}-")
            ]
            if not parcelas_lista:
                continue

        despesas_filtradas.append({
            "id": d.id,
            "descricao": d.descricao,
            "valor_total": d.valor_total,
            "cartao_ou_conta": d.cartao_ou_conta,
            "total_parcelas": d.total_parcelas,
            "data_compra": d.data_compra.isoformat(),
            "data_vencimento": d.data_vencimento.isoformat(),
            "observacao": d.observacao,
            "parcelas_no_filtro": parcelas_lista,
        })

    pagamentos_filtrados = [
        PagamentoOut.model_validate(p)
        for p in devedor.pagamentos
        if not (ano and mes) or (p.data_pagamento.year == ano and p.data_pagamento.month == mes)
    ]

    return {"despesas": despesas_filtradas, "pagamentos": pagamentos_filtrados}

@app.put("/despesas/{despesa_id}", response_model=DespesaDetalheOut)
def atualizar_despesa(despesa_id: int, dados: DespesaUpdate, db: Session = Depends(get_db)):
    despesa = db.query(Despesa).filter(Despesa.id == despesa_id).first()
    if not despesa:
        raise HTTPException(status_code=404, detail="Despesa não encontrada.")

    for campo, valor in dados.model_dump(exclude_unset=True).items():
        setattr(despesa, campo, valor.strip() if isinstance(valor, str) else valor)

    db.commit()
    db.refresh(despesa)

    hoje = date.today()
    resumo = calcular_resumo_devedor(db, despesa.devedor, hoje.year, hoje.month)
    return next(item for item in resumo.despesas if item.id == despesa.id)

@app.delete("/despesas/{despesa_id}", status_code=204)
def excluir_despesa(despesa_id: int, db: Session = Depends(get_db)):
    despesa = db.query(Despesa).filter(Despesa.id == despesa_id).first()
    if not despesa:
        raise HTTPException(status_code=404, detail="Despesa não encontrada.")
    db.delete(despesa)
    db.commit()

@app.put("/pagamentos/{pagamento_id}", response_model=PagamentoOut)
def atualizar_pagamento(pagamento_id: int, dados: PagamentoUpdate, db: Session = Depends(get_db)):
    pagamento = db.query(Pagamento).filter(Pagamento.id == pagamento_id).first()
    if not pagamento:
        raise HTTPException(status_code=404, detail="Pagamento não encontrado.")

    for campo, valor in dados.model_dump(exclude_unset=True).items():
        setattr(pagamento, campo, valor)

    db.commit()
    db.refresh(pagamento)
    return pagamento

@app.delete("/pagamentos/{pagamento_id}", status_code=204)
def excluir_pagamento(pagamento_id: int, db: Session = Depends(get_db)):
    pagamento = db.query(Pagamento).filter(Pagamento.id == pagamento_id).first()
    if not pagamento:
        raise HTTPException(status_code=404, detail="Pagamento não encontrado.")
    db.delete(pagamento)
    db.commit()