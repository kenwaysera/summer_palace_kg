/* global vis, ForceGraph3D */
(function () {
  "use strict";

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const SAMPLE_QUESTIONS = [
    "介绍一下佛香阁",
    "长廊有什么特点",
    "王国维在哪里投湖",
    "慈禧太后与颐和园有什么关系",
    "颐和园的历史沿革",
    "十七孔桥有什么特点",
    "万寿山有多高",
  ];

  const TYPE_COLORS = {
    Person: "#b58b4f",
    Building: "#2f6b57",
    Area: "#6f9a7f",
    Event: "#9b3d2e",
    Artifact: "#7b5a8f",
    Plant: "#8aa85c",
    Route: "#4b7fa8",
    Couplet: "#c07a3a",
    Organization: "#6b7280",
    Work: "#3f8f8a",
    Concept: "#b5a68d",
    Quantity: "#a9a29a",
    Time: "#8f8f8f",
    Species: "#9cbb7e",
  };

  const PROP_LABELS = {
    built_year: "始建",
    rebuilt_year: "重建",
    function: "功能",
    area: "区域",
    location: "位置",
    category: "类别",
    dynasty: "朝代",
    role: "身份",
    year: "年份",
    description: "简介",
    historical_value: "价值",
    meaning: "寓意",
    content: "内容",
    calligrapher: "题写",
    material: "材质",
    size: "尺寸",
  };

  const appState = {
    graph2d: null,
    graph3d: null,
    graph3dInited: false,
    graph3dLoadedAll: false,
    graph3dCenter: null,
  };

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[ch]));
  }

  function typeColor(type) {
    return TYPE_COLORS[type] || "#a59985";
  }

  async function api(path, options) {
    const response = await fetch(path, options);
    const text = await response.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch (err) {
      data = text;
    }
    if (!response.ok) {
      let message = data && data.detail ? data.detail : data || `HTTP ${response.status}`;
      if (Array.isArray(message)) {
        message = message.map((item) => item.msg || JSON.stringify(item)).join("；");
      }
      throw new Error(typeof message === "string" ? message : JSON.stringify(message));
    }
    return data;
  }

  function setStatus(element, text, kind = "") {
    element.textContent = text;
    element.className = "status-line" + (kind ? ` ${kind}` : "");
  }

  function setEmpty(element, text) {
    element.innerHTML = "";
    element.classList.add("empty");
    element.textContent = text;
  }

  function setAnswer(element, text, emptyText) {
    if (text) {
      element.textContent = text;
      element.classList.remove("empty");
    } else {
      element.textContent = emptyText;
      element.classList.add("empty");
    }
  }

  function renderChips() {
    const container = $("#sample-questions");
    container.innerHTML = "";
    SAMPLE_QUESTIONS.forEach((question) => {
      const button = document.createElement("button");
      button.className = "chip";
      button.type = "button";
      button.textContent = question;
      button.addEventListener("click", () => {
        $("#query-input").value = question;
        runGuide("compare");
      });
      container.appendChild(button);
    });
  }

  function setGuideBusy(busy) {
    ["#btn-compare", "#btn-baseline", "#btn-enhanced", "#btn-send"].forEach((selector) => {
      const button = $(selector);
      if (button) button.disabled = busy;
    });
  }

  function setKnowledgeEmpty(text) {
    setEmpty($("#similar-list"), text);
    setEmpty($("#profile-list"), text);
    setEmpty($("#triple-list"), text);
    $("#guide-graph-card").style.display = "none";
  }

  function renderSimilarList(rows) {
    const container = $("#similar-list");
    if (!rows || !rows.length) {
      setEmpty(container, "没有找到 TransE 相似实体。");
      return;
    }
    container.classList.remove("empty");
    container.innerHTML = rows.map((row) => `
      <div class="entity-item">
        <div class="entity-head">
          <span class="entity-name">${escapeHtml(row.name)}</span>
          <span class="entity-type">${escapeHtml(row.type || "实体")}</span>
          <span class="score-badge">${Number(row.score).toFixed(2)}</span>
        </div>
        <div class="entity-summary">与“${escapeHtml(row.seed || "")}”语义相近</div>
        ${row.summary ? `<div class="entity-summary">${escapeHtml(row.summary)}</div>` : ""}
      </div>
    `).join("");
  }

  function renderProfiles(profiles) {
    const container = $("#profile-list");
    if (!profiles || !profiles.length) {
      setEmpty(container, "暂无实体简介。");
      return;
    }
    container.classList.remove("empty");
    const parts = [];
    profiles.forEach((profile) => {
      const props = profile.properties || {};
      const chips = Object.entries(props)
        .filter(([, value]) => value !== null && value !== undefined && String(value).trim() !== "")
        .slice(0, 8)
        .map(([key, value]) => `<span class="prop-chip">${escapeHtml(PROP_LABELS[key] || key)}：${escapeHtml(value)}</span>`)
        .join("");
      parts.push(`
        <div class="entity-item">
          <div class="entity-head">
            <span class="entity-name">${escapeHtml(profile.name)}</span>
            <span class="entity-type">${escapeHtml(profile.type || "实体")}</span>
          </div>
          ${profile.summary ? `<div class="entity-summary">${escapeHtml(profile.summary)}</div>` : ""}
          ${chips ? `<div class="prop-chips">${chips}</div>` : ""}
        </div>
      `);
    });
    container.innerHTML = parts.join("");
  }

  function renderTriples(container, triples, emptyText = "暂无三元组。") {
    if (!triples || !triples.length) {
      setEmpty(container, emptyText);
      return;
    }
    container.classList.remove("empty");
    container.innerHTML = triples.map((row) => {
      const head = row.head || row.source || "";
      const tail = row.tail || row.target || "";
      const year = row.rel_year ? `<span class="triple-year">${escapeHtml(row.rel_year)}</span>` : "";
      return `
        <div class="triple-row">
          <span class="triple-head">${escapeHtml(head)}</span>
          <span class="triple-relation">${escapeHtml(row.relation || "")}</span>
          <span class="triple-tail">${escapeHtml(tail)}</span>
          ${year}
        </div>
      `;
    }).join("");
  }

  function ensureVisAvailable(container) {
    if (typeof window.vis === "undefined" || !window.vis.Network) {
      setEmpty(container, "图谱库未加载，无法显示交互图。");
      return false;
    }
    return true;
  }

  function renderGraph2D(nodes, edges) {
    const container = $("#graph2d");
    if (appState.graph2d) {
      appState.graph2d.destroy();
      appState.graph2d = null;
    }
    if (!ensureVisAvailable(container)) return;
    if ((!nodes || !nodes.length) && (!edges || !edges.length)) {
      setEmpty(container, "本次没有可绘制的知识子图。");
      return;
    }

    const nodeMap = new Map();
    const addNode = (name, type, summary) => {
      if (!name) return;
      if (!nodeMap.has(name)) {
        nodeMap.set(name, {
          id: name,
          label: name,
          title: `<div style="max-width:320px;white-space:normal;line-height:1.6"><b>${escapeHtml(name)}</b><br/>类型：${escapeHtml(type || "实体")}<br/>${escapeHtml(summary || "")}</div>`,
          color: {
            background: typeColor(type),
            border: "#ffffff",
            highlight: { background: "#d8a84e", border: "#ffffff" },
          },
          font: { size: 12, color: "#203229", face: "Microsoft YaHei" },
          shape: "dot",
          size: 15,
          borderWidth: 1.5,
        });
      }
    };

    (nodes || []).forEach((node) => addNode(node.name, node.type, node.summary));

    const visEdges = [];
    (edges || []).forEach((edge) => {
      const source = edge.head || edge.source;
      const target = edge.tail || edge.target;
      if (!source || !target) return;
      addNode(source, "", "");
      addNode(target, "", "");
      visEdges.push({
        from: source,
        to: target,
        label: edge.relation || "",
        arrows: "to",
        font: { size: 10, color: "#6f7b72", strokeWidth: 3, strokeColor: "#fbf9f4", align: "middle" },
        color: { color: "#b8ad92", highlight: "#2f6b57" },
        width: 1.2,
        smooth: { type: "dynamic" },
      });
    });

    const data = {
      nodes: new window.vis.DataSet(Array.from(nodeMap.values())),
      edges: new window.vis.DataSet(visEdges),
    };
    const options = {
      autoResize: true,
      physics: {
        enabled: true,
        stabilization: { enabled: true, iterations: 140, updateInterval: 25 },
        barnesHut: {
          gravitationalConstant: -4200,
          springLength: 125,
          springConstant: 0.035,
          damping: 0.09,
        },
      },
      interaction: { hover: true, tooltipDelay: 180, navigationButtons: true, keyboard: false },
      nodes: { shape: "dot", borderWidth: 1.5 },
      edges: { smooth: { type: "dynamic" } },
      layout: { improvedLayout: true },
    };
    appState.graph2d = new window.vis.Network(container, data, options);
    appState.graph2d.once("stabilizationIterationsDone", () => {
      if (appState.graph2d) {
        appState.graph2d.setOptions({ physics: { enabled: false } });
        appState.graph2d.fit({ animation: { duration: 400 } });
      }
    });
  }

  function renderKnowledge(knowledge) {
    if (!knowledge) {
      setKnowledgeEmpty("本次没有 TransE 补充知识。");
      return;
    }
    renderSimilarList(knowledge.similar_entities || []);
    renderProfiles(knowledge.profiles || []);
    renderTriples($("#triple-list"), knowledge.triples || [], "本次没有补充三元组。");
    const hasGraph = (knowledge.nodes && knowledge.nodes.length) || (knowledge.edges && knowledge.edges.length);
    const graphCard = $("#guide-graph-card");
    if (hasGraph) {
      graphCard.style.display = "";
      renderGraph2D(knowledge.nodes || [], knowledge.edges || []);
    } else {
      graphCard.style.display = "none";
    }
  }

  async function runGuide(mode) {
    const query = $("#query-input").value.trim();
    const status = $("#guide-status");
    if (!query) {
      setStatus(status, "请输入一个关于颐和园的问题。", "error");
      return;
    }
    setGuideBusy(true);
    setStatus(status, "正在生成：GraphRAG 检索 + 大模型生成，通常需要 20–60 秒，请稍候……", "loading");
    try {
      const result = await api("/api/guide", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, mode }),
      });
      const baseline = result.baseline && result.baseline.answer ? result.baseline.answer : "";
      const enhanced = result.enhanced && result.enhanced.answer ? result.enhanced.answer : "";
      setAnswer($("#baseline-answer"), baseline, "本次没有返回基线讲解。");
      if (mode === "baseline") {
        setAnswer($("#enhanced-answer"), "", "本次只运行了 GraphRAG 基线。切换到“生成对比”可查看增强版。");
        setKnowledgeEmpty("仅 GraphRAG 模式不加载 TransE 补充知识。");
      } else {
        setAnswer($("#enhanced-answer"), enhanced, "本次没有返回增强讲解。");
        renderKnowledge(result.knowledge || null);
      }
      const elapsed = result.elapsed_seconds ? `用时 ${result.elapsed_seconds} 秒` : "生成完成";
      const model = result.model ? ` · 模型 ${result.model}` : "";
      setStatus(status, `生成完成（${elapsed}${model}）。`);
    } catch (err) {
      setStatus(status, `生成失败：${err.message}`, "error");
    } finally {
      setGuideBusy(false);
    }
  }

  async function runSimilar() {
    const name = $("#similar-input").value.trim();
    const topK = Number($("#similar-topk").value || 8);
    const status = $("#similar-status");
    if (!name) {
      setStatus(status, "请输入一个实体名称。", "error");
      return;
    }
    const button = $("#btn-similar");
    button.disabled = true;
    setStatus(status, "正在检索 TransE 向量空间……", "loading");
    try {
      const result = await api("/api/similar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, top_k: Math.max(1, Math.min(20, topK)) }),
      });
      const rows = result.results || [];
      const container = $("#similar-results");
      if (!rows.length) {
        setEmpty(container, "没有找到相似实体。");
      } else {
        container.classList.remove("empty");
        container.innerHTML = rows.map((row) => `
          <div class="similar-card">
            <div class="similar-head">
              <span class="entity-name">${escapeHtml(row.name)}</span>
              <span class="entity-type">${escapeHtml(row.type || "实体")}</span>
              <span class="similar-score">${Number(row.score).toFixed(3)}</span>
            </div>
            <div class="score-bar"><span style="width:${Math.max(0, Math.min(100, Number(row.score) * 100))}%"></span></div>
            ${row.summary ? `<div class="entity-summary">${escapeHtml(row.summary)}</div>` : ""}
          </div>
        `).join("");
      }
      renderTriples($("#similar-triples"), result.triples || [], "该实体暂无三元组。");
      setStatus(status, `已检索实体：${result.query}，返回 ${rows.length} 个相似实体。`);
    } catch (err) {
      setStatus(status, `检索失败：${err.message}`, "error");
    } finally {
      button.disabled = false;
    }
  }

  function initGraph3D() {
    if (appState.graph3dInited) return;
    appState.graph3dInited = true;
    const container = $("#graph3d");
    const status = $("#graph3d-status");
    if (typeof window.ForceGraph3D !== "function") {
      status.textContent = "3D 图谱库加载失败，请检查 /static/vendor/3d-force-graph.min.js";
      return;
    }
    try {
      const graph = window.ForceGraph3D()(container);
      graph
        .backgroundColor("#10201a")
        .width(container.clientWidth || 900)
        .height(container.clientHeight || 620)
        .showNavInfo(false)
        .nodeVal(() => 1)
        .nodeRelSize(4)
        .nodeColor((node) => (node.name === appState.graph3dCenter ? "#efc46c" : typeColor(node.type)))
        .nodeLabel((node) => `<div style="max-width:320px;white-space:normal;line-height:1.6;color:#153128"><b>${escapeHtml(node.name)}</b><br/>${escapeHtml(node.type || "实体")}${node.summary ? `<br/>${escapeHtml(node.summary)}` : ""}</div>`)
        .linkColor(() => "rgba(196, 214, 202, 0.34)")
        .linkWidth(0.6)
        .linkDirectionalArrowLength(3.5)
        .linkDirectionalArrowRelPos(1)
        .linkLabel((link) => `<div style="color:#153128">${escapeHtml(link.relation || "")}</div>`)
        .onNodeClick((node) => {
          if (!graph || node.x === undefined) return;
          const ratio = 1.8;
          graph.cameraPosition(
            { x: node.x * ratio, y: node.y * ratio, z: (node.z || 0) * ratio },
            node,
            800
          );
        });
      appState.graph3d = graph;
      window.addEventListener("resize", () => {
        if (appState.graph3d) {
          const element = $("#graph3d");
          appState.graph3d.width(element.clientWidth).height(element.clientHeight);
        }
      });
    } catch (err) {
      status.textContent = `3D 图谱初始化失败：${err.message}`;
      appState.graph3d = null;
    }
  }

  async function loadGraph3D(all) {
    initGraph3D();
    if (!appState.graph3d) return;
    const status = $("#graph3d-status");
    try {
      let data;
      if (all) {
        setStatus(status, "正在加载全图……", "loading");
        data = await api("/api/graph/all");
      } else {
        const name = $("#graph-input").value.trim();
        if (!name) {
          setStatus(status, "请输入要查看的实体名称。", "error");
          return;
        }
        setStatus(status, `正在加载“${name}”的邻域子图……`, "loading");
        data = await api(`/api/graph?entity=${encodeURIComponent(name)}&limit=90`);
        appState.graph3dCenter = data.center || name;
      }
      if (all) appState.graph3dCenter = null;

      const nodeMap = new Map();
      const addNode = (name, type, summary) => {
        if (!name || nodeMap.has(name)) return;
        nodeMap.set(name, { id: name, name, type: type || "", summary: summary || "" });
      };
      (data.nodes || []).forEach((node) => addNode(node.name, node.type, node.summary));
      const links = [];
      (data.edges || []).forEach((edge) => {
        const source = edge.source || edge.head;
        const target = edge.target || edge.tail;
        if (!source || !target) return;
        addNode(source, "", "");
        addNode(target, "", "");
        links.push({ source, target, relation: edge.relation || "" });
      });
      if (!nodeMap.size) {
        setStatus(status, "没有可显示的图谱节点。", "error");
        return;
      }
      appState.graph3d.graphData({ nodes: Array.from(nodeMap.values()), links });
      appState.graph3dLoadedAll = Boolean(all);
      setTimeout(() => {
        if (appState.graph3d) appState.graph3d.zoomToFit(700, 40);
      }, 700);
      setStatus(status, `已加载 ${nodeMap.size} 个节点、${links.length} 条关系。`);
    } catch (err) {
      setStatus(status, `加载失败：${err.message}`, "error");
    }
  }

  function renderHealth(health) {
    const container = $("#health-list");
    container.innerHTML = "";
    const addItem = (key, value, kind) => {
      const item = document.createElement("div");
      item.className = `health-item ${kind || ""}`.trim();
      const keySpan = document.createElement("span");
      keySpan.className = "health-key";
      keySpan.textContent = key;
      const valueSpan = document.createElement("span");
      valueSpan.className = "health-value";
      valueSpan.textContent = value;
      item.appendChild(keySpan);
      item.appendChild(valueSpan);
      container.appendChild(item);
    };
    addItem("Neo4j", health.neo4j ? `已连接，${health.entity_count || 0} 个实体、${health.relationship_count || 0} 条关系` : `未连接：${health.neo4j_error || "未知错误"}`, health.neo4j ? "ok" : "bad");
    addItem("GraphRAG 基线", health.graphrag ? "已加载，可用" : `不可用：${health.graphrag_error || "索引未就绪"}`, health.graphrag ? "ok" : "bad");
    addItem("讲解模型", health.llm_model || "未配置", health.llm_model ? "ok" : "warn");
    addItem("LLM 接口", health.llm_api_base || "未配置", health.llm_api_base ? "ok" : "warn");
    if (health.llm_ping !== undefined) {
      addItem("大模型连通性", health.llm_ping ? "测试通过" : "测试失败", health.llm_ping ? "ok" : "bad");
    }
  }

  function renderStats(stats) {
    const statsContainer = $("#stats-grid");
    statsContainer.innerHTML = "";
    const addStat = (label, value) => {
      if (value === null || value === undefined) return;
      const card = document.createElement("div");
      card.className = "stat-card";
      const valueDiv = document.createElement("div");
      valueDiv.className = "stat-value";
      valueDiv.textContent = String(value);
      const labelDiv = document.createElement("div");
      labelDiv.className = "stat-label";
      labelDiv.textContent = label;
      card.appendChild(valueDiv);
      card.appendChild(labelDiv);
      statsContainer.appendChild(card);
    };
    if (stats.kg) {
      addStat("知识图谱实体", stats.kg.entity_count);
      addStat("知识三元组", stats.kg.triple_count);
      addStat("关系类型", stats.kg.relation_count);
    }
    if (stats.graphrag) {
      addStat("GraphRAG 实体", stats.graphrag.entities);
      addStat("GraphRAG 关系", stats.graphrag.relationships);
      addStat("社区报告", stats.graphrag.community_reports);
    }
    if (stats.transe) {
      addStat("TransE MRR", Number(stats.transe.mrr).toFixed(3));
      addStat("Hits@10", Number(stats.transe["hits@10"]).toFixed(3));
    }

    const metricsContainer = $("#metrics-table");
    if (!stats.transe) {
      setEmpty(metricsContainer, "暂无 TransE 指标。");
      return;
    }
    metricsContainer.classList.remove("empty");
    const rows = [
      ["MRR", stats.transe.mrr],
      ["Hits@1", stats.transe["hits@1"]],
      ["Hits@3", stats.transe["hits@3"]],
      ["Hits@10", stats.transe["hits@10"]],
      ["Mean Rank", stats.transe.mean_rank],
      ["测试三元组", stats.transe.test_count],
      ["实体数", stats.transe.entity_count],
      ["关系数", stats.transe.relation_count],
      ["向量维度", stats.transe.dim],
      ["训练轮数", stats.transe.epochs],
    ];
    metricsContainer.innerHTML = rows
      .filter(([, value]) => value !== undefined && value !== null)
      .map(([label, value]) => {
        const formatted = typeof value === "number" ? (Number.isInteger(value) ? String(value) : value.toFixed(3)) : String(value);
        return `<div class="metric-row"><span>${escapeHtml(label)}</span><span>${escapeHtml(formatted)}</span></div>`;
      })
      .join("");
  }

  async function loadSystem() {
    try {
      const [health, stats] = await Promise.all([api("/api/health"), api("/api/stats")]);
      renderHealth(health);
      renderStats(stats);
    } catch (err) {
      const container = $("#health-list");
      setEmpty(container, `系统信息加载失败：${err.message}`);
    }
  }

  async function checkLLM() {
    const status = $("#llm-check-status");
    const button = $("#btn-check-llm");
    button.disabled = true;
    status.textContent = "正在测试大模型连接……";
    try {
      const health = await api("/api/health?check_llm=true");
      renderHealth(health);
      status.textContent = health.llm_ping ? "大模型连接正常。" : "大模型连接失败，请检查 one-api 与上游账号。";
    } catch (err) {
      status.textContent = `检测失败：${err.message}`;
    } finally {
      button.disabled = false;
    }
  }

  function switchTab(key) {
    $$(".tab").forEach((button) => button.classList.toggle("active", button.dataset.tab === key));
    $$(".tab-panel").forEach((panel) => panel.classList.toggle("active", panel.id === `tab-${key}`));
    if (key === "system") {
      loadSystem();
    }
    if (key === "graph") {
      initGraph3D();
      if (appState.graph3d && !appState.graph3dLoadedAll) {
        loadGraph3D(true);
      }
    }
  }

  function init() {
    renderChips();
    $$(".tab").forEach((button) => {
      button.addEventListener("click", () => switchTab(button.dataset.tab));
    });

    $("#btn-compare").addEventListener("click", () => runGuide("compare"));
    $("#btn-baseline").addEventListener("click", () => runGuide("baseline"));
    $("#btn-enhanced").addEventListener("click", () => runGuide("enhanced"));
    $("#btn-send").addEventListener("click", () => runGuide("compare"));
    $("#query-input").addEventListener("keydown", (event) => {
      if (event.key === "Enter") runGuide("compare");
    });

    $("#btn-similar").addEventListener("click", runSimilar);
    $("#similar-input").addEventListener("keydown", (event) => {
      if (event.key === "Enter") runSimilar();
    });

    $("#btn-graph-entity").addEventListener("click", () => loadGraph3D(false));
    $("#btn-graph-all").addEventListener("click", () => loadGraph3D(true));
    $("#graph-input").addEventListener("keydown", (event) => {
      if (event.key === "Enter") loadGraph3D(false);
    });

    $("#btn-health").addEventListener("click", loadSystem);
    $("#btn-check-llm").addEventListener("click", checkLLM);

    setKnowledgeEmpty("增强模式下会显示 TransE 检索结果");
  }

  document.addEventListener("DOMContentLoaded", init);
})();
