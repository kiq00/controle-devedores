from datetime import date
from sqlalchemy import Column, Integer, String,Float, Date, ForeignKey 
from sqlalchemy.orm import relationship
from backend.database import Base

class Devedor(Base):
    __tablename__ = "devedores"

    id = Column (Integer, primary_key=True, index=True)
    nome = Column(String(120), nullable=False)
    telefone = Column(String(30), nullable=True)

    despesas = relationship("Despesa", back_populates="devedor", cascade="all, delete-orphan")
    pagamentos = relationship ("Pagamento", back_populates="devedor", cascade="all, delete-orphan")

class Despesa(Base):
    __tablename__ = "despesas"

    id = Column (Integer, primary_key=True, index=True)
    devedor_id = Column(Integer, ForeignKey("devedores.id"), nullable=False)

    descricao = Column(String(150), nullable=False)
    valor_total = Column(Float, nullable=False)
    cartao_ou_conta = Column (String(80), nullable=False)
    total_parcelas = Column(Integer, nullable=False, default=1)
    data_compra = Column(Date, nullable=False, default=date.today)
    data_vencimento = Column(Date, nullable=False)
    observacao = Column(String(255), nullable=True)

    devedor = relationship("Devedor", back_populates="despesas")

    @property
    def valor_parcela(self) -> float:
        parcelas = self.total_parcelas if self.total_parcelas and self.total_parcelas > 0 else 1
        return round (self.valor_total/parcelas, 2)

class Pagamento(Base):
    __tablename__ = "pagamentos"

    id = Column(Integer, primary_key=True, index=True)
    devedor_id = Column(Integer, ForeignKey("devedores.id"), nullable=False)

    valor_pago = Column(Float, nullable=False)
    data_pagamento = Column(Date, nullable=False, default=date.today)
    observacao = Column(String(150), nullable=True)

    devedor = relationship("Devedor", back_populates="pagamentos")