const API_URL = "http://127.0.0.1:8000";

const formDevedor = document.getElementById("form-devedor");
const formDespesa = document.getElementById("form-despesa");
const formPagamento = document.getElementById("form-pagamento");

const selectDespesa = document.getElementById("select-devedor-despesa");
const selectPagamento = document.getElementById("select-devedor-pagamento");
const selectResumo = document.getElementById("select-devedor-resumo");

const filtroMes = document.getElementById("filtro-mes");
const filtroAno = document.getElementById("filtro-ano");

const rotuloCompetencia = document.getElementById("rotulo-competencia");
const kpiMes = document.getElementById("kpi-mes");
const kpiPago = document.getElementById("kpi-pago");
const kpiSaldo = document.getElementById("kpi-saldo");
const corpoTabela = document.getElementById("corpo-tabela-despesas");
const historicoCorpo = document.getElementById("historico-corpo");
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
  document.getElementById("data-vencimento").value = hoje;
  document.getElementById("data-pagamento").value = hoje;
}

function inicializarFiltrosCompetencia() {
  const hoje = new Date();
  if (filtroMes) filtroMes.value = String(hoje.getMonth() + 1);
  if (filtroAno) filtroAno.value = String(hoje.getFullYear());
}

function obterFiltrosCompetencia() {
  const hoje = new Date();
  const mes = Number(filtroMes?.value || hoje.getMonth() + 1);
  const ano = Number(filtroAno?.value || hoje.getFullYear());
  return { ano, mes };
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
    await carregarResumoEHistorico(alvo);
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
  if (historicoCorpo) {
    historicoCorpo.innerHTML = `
      <tr class="tabela-vazia"><td colspan="5">Nenhum lançamento no período.</td></tr>
    `;
  }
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
        <td colspan="6" class="vazio">Nenhuma despesa cadastrada para este devedor.</td>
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

function renderizarHistorico(dados) {
  if (!historicoCorpo) return;

  const despesas = (dados?.despesas || []).map((d) => ({
    tipo: "despesa",
    rotuloTipo: "Despesa",
    id: d.id,
    descricao: d.observacao ? `${d.descricao} — ${d.observacao}` : d.descricao,
    dataRef: d.data_vencimento || d.data_compra,
    valor: d.valor_total,
    raw: d,
  }));

  const pagamentos = (dados?.pagamentos || []).map((p) => ({
    tipo: "pagamento",
    rotuloTipo: "Pagamento",
    id: p.id,
    descricao: p.observacao ? `Pagamento — ${p.observacao}` : "Pagamento",
    dataRef: p.data_pagamento,
    valor: p.valor_pago,
    raw: p,
  }));

  const linhas = [...despesas, ...pagamentos];

  if (linhas.length === 0) {
    historicoCorpo.innerHTML = `
      <tr class="tabela-vazia"><td colspan="5">Nenhum lançamento no período.</td></tr>
    `;
    return;
  }

  historicoCorpo.innerHTML = linhas
    .map(
      (l) => `
        <tr>
          <td>${l.rotuloTipo}</td>
          <td>${l.descricao}</td>
          <td>${l.dataRef}</td>
          <td>${formatarMoeda(l.valor)}</td>
          <td>
            <button type="button" class="btn-editar" data-tipo="${l.tipo}" data-id="${l.id}">Editar</button>
            <button type="button" class="btn-excluir" data-tipo="${l.tipo}" data-id="${l.id}">Excluir</button>
          </td>
        </tr>
      `
    )
    .join("");
}

async function carregarResumoEHistorico(devedorId) {
  if (!devedorId) {
    limparResumo();
    return;
  }

  const { ano, mes } = obterFiltrosCompetencia();
  const params = `?ano=${ano}&mes=${mes}`;

  const [resResumo, resLanc] = await Promise.all([
    fetch(`${API_URL}/devedores/${devedorId}/resumo${params}`),
    fetch(`${API_URL}/devedores/${devedorId}/lancamentos${params}`),
  ]);

  if (!resResumo.ok) {
    throw new Error("Não foi possível carregar o resumo do devedor.");
  }
  if (!resLanc.ok) {
    throw new Error("Não foi possível carregar o histórico de lançamentos.");
  }

  const resumo = await resResumo.json();
  const lancamentos = await resLanc.json();

  renderizarResumo(resumo);
  renderizarHistorico(lancamentos);
}

async function editarLancamento(tipo, id) {
  if (tipo === "despesa") {
    const novaDescricao = prompt("Nova descrição da despesa:");
    if (novaDescricao === null) return;
    const novoValor = prompt("Novo valor total (ex.: 300.00):");
    if (novoValor === null) return;

    const payload = {};
    if (novaDescricao.trim()) payload.descricao = novaDescricao.trim();
    if (novoValor.trim()) payload.valor_total = Number(novoValor);

    const resposta = await fetch(`${API_URL}/despesas/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resposta.ok) throw new Error("Erro ao editar despesa.");
    mostrarStatus("Despesa atualizada!");
  } else {
    const novoValor = prompt("Novo valor pago (ex.: 100.00):");
    if (novoValor === null) return;
    const novaObs = prompt("Nova observação (opcional):");
    if (novaObs === null) return;

    const payload = {};
    if (novoValor.trim()) payload.valor_pago = Number(novoValor);
    payload.observacao = novaObs.trim() || null;

    const resposta = await fetch(`${API_URL}/pagamentos/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resposta.ok) throw new Error("Erro ao editar pagamento.");
    mostrarStatus("Pagamento atualizado!");
  }

  await carregarResumoEHistorico(selectResumo.value);
}

async function excluirLancamento(tipo, id) {
  if (!confirm(`Confirmar exclusão deste ${tipo}?`)) return;

  const rota = tipo === "despesa" ? "despesas" : "pagamentos";
  const resposta = await fetch(`${API_URL}/${rota}/${id}`, {
    method: "DELETE",
  });
  if (!resposta.ok) {
    throw new Error(`Erro ao excluir ${tipo}.`);
  }

  mostrarStatus(`${tipo === "despesa" ? "Despesa" : "Pagamento"} excluído.`);
  await carregarResumoEHistorico(selectResumo.value);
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
      data_vencimento: document.getElementById("data-vencimento").value,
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
    await carregarResumoEHistorico(devedorId);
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
    await resposta.json();
    formPagamento.reset();
    definirDataHojeNosCampos();
    selectResumo.value = devedorId;
    await carregarResumoEHistorico(devedorId);
    mostrarStatus("Pagamento registrado e saldo devedor corrigido!");
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

historicoCorpo?.addEventListener("click", async (evento) => {
  const botao = evento.target.closest("button[data-tipo][data-id]");
  if (!botao) return;

  const tipo = botao.dataset.tipo;
  const id = Number(botao.dataset.id);

  try {
    if (botao.classList.contains("btn-editar")) {
      await editarLancamento(tipo, id);
    } else if (botao.classList.contains("btn-excluir")) {
      await excluirLancamento(tipo, id);
    }
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

selectResumo.addEventListener("change", async (evento) => {
  try {
    await carregarResumoEHistorico(evento.target.value);
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

filtroMes?.addEventListener("change", async () => {
  try {
    await carregarResumoEHistorico(selectResumo.value);
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

filtroAno?.addEventListener("change", async () => {
  try {
    await carregarResumoEHistorico(selectResumo.value);
  } catch (erro) {
    mostrarStatus(erro.message, "erro");
  }
});

window.addEventListener("DOMContentLoaded", async () => {
  definirDataHojeNosCampos();
  inicializarFiltrosCompetencia();
  try {
    await carregarDevedores();
  } catch (erro) {
    mostrarStatus("API offline. Inicie o uvicorn na porta 8000.", "erro");
  }
});