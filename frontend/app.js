const API_URL = "http://127.0.0.1:8000";

const formDevedor = document.getElementById("form-devedor");
const formDespesa = document.getElementById("form-despesa");
const formPagamento = document.getElementById("form-pagamento");

const selectDespesa = document.getElementById("select-devedor-despesa");
const selectPagamento = document.getElementById("select-devedor-pagamento");
const selectResumo = document.getElementById("select-devedor-resumo");

const rotuloCompetencia = document.getElementById("rotulo-competencia");
const kpiMes = document.getElementById("kpi-mes");
const kpiPago = document.getElementById("kpi-pago");
const kpiSaldo = document.getElementById("kpi-saldo");
const corpoTabela = document.getElementById("corpo-tabela-despesas");
const mensagemStatus = document.getElementById("mensagem-status");

function formatarMoeda(valor) {
  return Number(valor || 0).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
}

function mostrarStatus(texto, tipo = "sucesso") {
  mensagemStatus.textContent = texto;
  mensagemStatus.className = `status ${tipo}`;
}

function definirDataHojeNosCampos() {
  const hoje = new Date().toISOString().split("T")[0];
  document.getElementById("data-despesa").value = hoje;
  document.getElementById("data-pagamento").value = hoje;
}

async function carregarDevedores(devedorSelecionadoId = null) {
  const resposta = await fetch(`${API_URL}/devedores`);
  if (!resposta.ok) {
    throw new Error("Não foi possível carregar os devedores.");
  }
  const devedores = await resposta.json();

  const opcoesHtml = devedores.length
    ? devedores.map((d) => `<option value="${d.id}">${d.nome}</option>`).join("")
    : `<option value="">Nenhum devedor cadastrado</option>`;

  selectDespesa.innerHTML = opcoesHtml;
  selectPagamento.innerHTML = opcoesHtml;
  selectResumo.innerHTML = opcoesHtml;

  if (devedores.length > 0) {
    const alvo = devedorSelecionadoId || devedores[0].id;
    selectResumo.value = alvo;
    selectDespesa.value = alvo;
    selectPagamento.value = alvo;
    await carregarResumo(alvo);
  } else {
    limparResumo();
  }
}

function limparResumo() {
  rotuloCompetencia.textContent = "Competência atual";
  kpiMes.textContent = formatarMoeda(0);
  kpiPago.textContent = formatarMoeda(0);
  kpiSaldo.textContent = formatarMoeda(0);
  corpoTabela.innerHTML = `
    <tr>
      <td colspan="6" class="tabela-vazia">Cadastre um devedor para acompanhar as despesas.</td>
    </tr>
  `;
}

function renderizarResumo(resumo) {
  const mesFormatado = String(resumo.mes).padStart(2, "0");
  rotuloCompetencia.textContent = `Competência: ${mesFormatado}/${resumo.ano} — ${resumo.nome}`;

  kpiMes.textContent = formatarMoeda(resumo.total_parcelas_mes_vigente);
  kpiPago.textContent = formatarMoeda(resumo.total_pago);
  kpiSaldo.textContent = formatarMoeda(resumo.saldo_devedor);

  if (!resumo.despesas || resumo.despesas.length === 0) {
    corpoTabela.innerHTML = `
      <tr>
        <td colspan="6" class="tabela-vazia">Nenhuma despesa cadastrada para este devedor.</td>
      </tr>
    `;
    return;
  }

  corpoTabela.innerHTML = resumo.despesas
    .map((item) => {
      const statusParcela = item.ativa_no_mes_vigente
        ? `<span class="badge-ativa">${item.parcela_mes_vigente}ª/${item.total_parcelas} (${formatarMoeda(item.valor_mes_vigente)})</span>`
        : `<span class="badge-inativa">Fora do mês</span>`;

      return `
        <tr>
          <td>${item.descricao}</td>
          <td>${item.cartao_ou_conta}</td>
          <td>${item.data_compra}</td>
          <td>${item.total_parcelas}x de ${formatarMoeda(item.valor_parcela)}</td>
          <td>${statusParcela}</td>
          <td>${formatarMoeda(item.valor_total)}</td>
        </tr>
      `;
    })
    .join("");
}

async function carregarResumo(devedorId) {
  if (!devedorId) {
    limparResumo();
    return;
  }
  const resposta = await fetch(`${API_URL}/devedores/${devedorId}/resumo`);
  if (!resposta.ok) {
    throw new Error("Não foi possível carregar o resumo do devedor.");
  }
  const resumo = await resposta.json();
  renderizarResumo(resumo);
}

formDevedor.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  try {
    const payload = {
      nome: document.getElementById("nome-devedor").value,
      telefone: document.getElementById("telefone-devedor").value || null,
    };
    const resposta = await fetch(`${API_URL}/devedores`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resposta.ok) throw new Error("Erro ao salvar devedor.");
    const criado = await resposta.json();
    formDevedor.reset();
    await carregarDevedores(criado.id);
    mostrarStatus(`Devedor "${criado.nome}" cadastrado com sucesso!`);
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

formDespesa.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  try {
    const devedorId = Number(selectDespesa.value);
    const payload = {
      devedor_id: devedorId,
      descricao: document.getElementById("descricao-despesa").value,
      valor_total: Number(document.getElementById("valor-despesa").value),
      cartao_ou_conta: document.getElementById("meio-despesa").value,
      total_parcelas: Number(document.getElementById("parcelas-despesa").value),
      data_compra: document.getElementById("data-despesa").value,
    };
    const resposta = await fetch(`${API_URL}/despesas`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resposta.ok) throw new Error("Erro ao adicionar despesa.");
    formDespesa.reset();
    definirDataHojeNosCampos();
    selectResumo.value = devedorId;
    await carregarResumo(devedorId);
    mostrarStatus("Despesa adicionada e resumo atualizado!");
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

formPagamento.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  try {
    const devedorId = Number(selectPagamento.value);
    const payload = {
      devedor_id: devedorId,
      valor_pago: Number(document.getElementById("valor-pagamento").value),
      data_pagamento: document.getElementById("data-pagamento").value,
      observacao: document.getElementById("obs-pagamento").value || null,
    };
    const resposta = await fetch(`${API_URL}/pagamentos`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resposta.ok) throw new Error("Erro ao registrar pagamento.");
    const resultado = await resposta.json();
    formPagamento.reset();
    definirDataHojeNosCampos();
    selectResumo.value = devedorId;
    renderizarResumo(resultado.resumo_atualizado);
    mostrarStatus("Pagamento registrado e saldo devedor corrigido!");
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

selectResumo.addEventListener("change", async (evento) => {
  try {
    await carregarResumo(evento.target.value);
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

window.addEventListener("DOMContentLoaded", async () => {
  definirDataHojeNosCampos();
  try {
    await carregarDevedores();
  } catch (erro) {
    mostrarStatus("API offline. Inicie o uvicorn na porta 8000.", "erro");
  }
});