(function () {
  "use strict";

  const META = window.RELATION_META;
  const obit = window.RELATION_DATA_OBIT || { nodes: [], links: [] };
  const rawNodes = window.RELATION_DATA.nodes.concat(obit.nodes);
  const rawLinks = window.RELATION_DATA.links.concat(obit.links);

  const nodes = rawNodes.map((d) => ({ ...d }));
  const links = rawLinks.map((d, i) => ({ ...d, id: i }));
  const byId = new Map(nodes.map((n) => [n.id, n]));

  // 인접 리스트 (경로 찾기, 이웃 강조용)
  const adj = new Map(nodes.map((n) => [n.id, []]));
  links.forEach((l) => {
    adj.get(l.source).push({ id: l.target, link: l });
    adj.get(l.target).push({ id: l.source, link: l });
  });

  const activeTypes = new Set(Object.keys(META.linkTypes));
  let focusId = null;
  let pathLinks = null;

  // ---------- 연결 요소 (어떤 노드끼리 이어져 있는지) ----------
  const sid = (v) => (typeof v === "object" ? v.id : v);
  // 처음 화면: 직접 정리한 관계도만. 부고 인물은 검색하거나 경로를 찾을 때 필요한 만큼 펼친다.
  const isObit = (n) => n.cluster === "obit" || n.cluster === "anon";
  const baseIds = new Set(nodes.filter((n) => !isObit(n)).map((n) => n.id));
  const shownIds = new Set(baseIds);
  let showAll = false;
  const isShown = (id) => showAll || shownIds.has(id);

  // ---------- 그래프 ----------
  const svg = d3.select("#graph");
  const root = svg.append("g");
  const zoom = d3.zoom().scaleExtent([0.05, 4]).on("zoom", (e) => root.attr("transform", e.transform));
  svg.call(zoom).on("dblclick.zoom", null);
  const linkLayer = root.append("g"), labelLayer = root.append("g"), nodeLayer = root.append("g");
  let linkSel = linkLayer.selectAll("line"), labelSel = labelLayer.selectAll("text"), nodeSel = nodeLayer.selectAll("g");
  let visNodes = [];

  const sim = d3.forceSimulation()
    .force("link", d3.forceLink().id((d) => d.id)
      .distance((l) => (l.type === "family" ? 55 : 85))
      .strength((l) => (l.type === "family" ? 0.9 : 0.5)))
    .force("charge", d3.forceManyBody().strength(-260).distanceMax(600))
    .force("collide", d3.forceCollide(26))
    .force("x", d3.forceX().strength(0.04))
    .force("y", d3.forceY().strength(0.06))
    .on("tick", draw)
    .stop();

  function rebuild(anchor) {
    visNodes = nodes.filter((n) => isShown(n.id));
    const visLinks = links.filter((l) => isShown(sid(l.source)) && isShown(sid(l.target)));
    // 새로 나타나는 노드는 기준점 근처에서 출발
    const ax = anchor && anchor.x != null ? anchor.x : 0, ay = anchor && anchor.y != null ? anchor.y : 0;
    visNodes.forEach((n) => { if (n.x == null) { n.x = ax + (Math.random() - 0.5) * 80; n.y = ay + (Math.random() - 0.5) * 80; } });

    linkSel = linkLayer.selectAll("line").data(visLinks, (d) => d.id).join("line")
      .attr("class", "link")
      .attr("stroke", (d) => META.linkTypes[d.type].color)
      .attr("stroke-width", 1.6)
      .attr("stroke-dasharray", (d) => META.linkTypes[d.type].dash);
    labelSel = labelLayer.selectAll("text").data(visLinks, (d) => d.id).join("text")
      .attr("class", "link-label").attr("text-anchor", "middle").text((d) => d.label);
    nodeSel = nodeLayer.selectAll("g.node").data(visNodes, (d) => d.id).join((enter) => {
      const g = enter.append("g")
        .attr("class", (d) => "node " + d.kind + (d.cluster === "obit" ? " obit" : ""))
        .on("click", (e, d) => { e.stopPropagation(); select(d.id, true); })
        .call(d3.drag()
          .on("start", (e, d) => { if (!e.active) sim.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
          .on("drag", (e, d) => { d.fx = e.x; d.fy = e.y; })
          .on("end", (e, d) => { if (!e.active) sim.alphaTarget(0); d.fx = null; d.fy = null; }));
      g.filter((d) => d.kind === "person").append("circle")
        .attr("r", (d) => 6 + Math.min(adj.get(d.id).length, 8))
        .attr("fill", (d) => META.clusters[d.cluster].color)
        .attr("fill-opacity", (d) => (String(d.title).startsWith("고인") ? 0.35 : 1));
      g.filter((d) => d.kind === "org").append("rect")
        .attr("x", -8).attr("y", -8).attr("width", 16).attr("height", 16).attr("rx", 3)
        .attr("fill", (d) => META.clusters[d.cluster].color).attr("fill-opacity", 0.55);
      g.append("text").attr("dy", -14).attr("text-anchor", "middle").text((d) => d.name);
      g.append("title").text((d) => `${d.name}\n${d.title || ""}`);
      return g;
    });

    sim.nodes(visNodes);
    sim.force("link").links(visLinks);
    sim.alpha(1).stop();
    sim.tick(visNodes.length > 800 ? 200 : 300);
    draw();
  }

  function draw() {
    linkSel.attr("x1", (d) => d.source.x).attr("y1", (d) => d.source.y)
      .attr("x2", (d) => d.target.x).attr("y2", (d) => d.target.y);
    labelSel.attr("x", (d) => (d.source.x + d.target.x) / 2)
      .attr("y", (d) => (d.source.y + d.target.y) / 2 - 3);
    nodeSel.attr("transform", (d) => `translate(${d.x},${d.y})`);
  }

  function fitView(duration = 600, subset = visNodes) {
    if (!subset.length) return;
    const el = svg.node();
    const w = el.clientWidth, h = el.clientHeight;
    const pad = subset === visNodes ? 0 : 80;
    const xs = subset.map((n) => n.x), ys = subset.map((n) => n.y);
    const [x0, x1, y0, y1] = [d3.min(xs), d3.max(xs), d3.min(ys), d3.max(ys)];
    const k = Math.min(1.6, 0.9 / Math.max((x1 - x0 + pad) / w, (y1 - y0 + pad) / h, 1e-6));
    const t = d3.zoomIdentity.translate(w / 2, h / 2).scale(k).translate(-(x0 + x1) / 2, -(y0 + y1) / 2);
    svg.transition().duration(duration).call(zoom.transform, t);
  }

  function centerOn(n) {
    const el = svg.node();
    const k = Math.max(d3.zoomTransform(el).k, 1.2);
    const t = d3.zoomIdentity.translate(el.clientWidth / 2, el.clientHeight / 2).scale(k).translate(-n.x, -n.y);
    svg.transition().duration(500).call(zoom.transform, t);
  }

  // 숨겨진 노드를 펼쳐서 다시 그린다. withNeighbors 면 바로 이웃까지.
  function reveal(ids, withNeighbors) {
    const before = shownIds.size;
    ids.forEach((id) => {
      shownIds.add(id);
      if (withNeighbors) adj.get(id).forEach(({ id: o }) => shownIds.add(o));
    });
    if (showAll || shownIds.size === before) return false;
    const anchor = ids.map((id) => byId.get(id)).find((n) => n.x != null);
    rebuild(anchor || (visNodes.length ? { x: d3.max(visNodes, (n) => n.x) + 150, y: 0 } : null));
    return true;
  }
  const neighborhood = (id) => [byId.get(id), ...adj.get(id).map(({ id: o }) => byId.get(o))].filter((n) => isShown(n.id));

  rebuild();
  fitView(0);

  // ---------- 화면 상태 반영 ----------
  function render() {
    const visible = (l) => activeTypes.has(l.type);
    let litNodes = null, litLinks = null;

    if (pathLinks) {
      litLinks = new Set(pathLinks.map((l) => l.id));
      litNodes = new Set(pathLinks.flatMap((l) => [sid(l.source), sid(l.target)]));
    } else if (focusId) {
      litLinks = new Set();
      litNodes = new Set([focusId]);
      adj.get(focusId).forEach(({ id, link }) => {
        if (visible(link)) { litLinks.add(link.id); litNodes.add(id); }
      });
    }

    linkSel
      .style("display", (d) => (visible(d) || (litLinks && litLinks.has(d.id)) ? null : "none"))
      .classed("dim", (d) => litLinks && !litLinks.has(d.id))
      .classed("hl", (d) => litLinks && litLinks.has(d.id));
    labelSel.classed("show", (d) => litLinks && litLinks.has(d.id));
    nodeSel
      .classed("dim", (d) => litNodes && !litNodes.has(d.id))
      .classed("focus", (d) => d.id === focusId);
  }

  // ---------- 상세 패널 ----------
  const detail = document.getElementById("detail");
  function showDetail(n) {
    const rels = adj.get(n.id)
      .map(({ id, link }) => ({ other: byId.get(id), link }))
      .sort((a, b) => Object.keys(META.linkTypes).indexOf(a.link.type) - Object.keys(META.linkTypes).indexOf(b.link.type));

    const q = encodeURIComponent(n.name + (n.kind === "person" && n.title ? " " + n.title.split(" ")[0] : ""));
    detail.innerHTML = `
      <h2>상세 정보</h2>
      <p class="detail-name">${esc(n.name)}</p>
      <p class="detail-sub">${esc(n.title || "")}${n.years ? " (" + esc(n.years) + ")" : ""}</p>
      <ul class="rel-list">
        ${rels.map(({ other, link }) => `
          <li>
            <span class="swatch line" style="background:${META.linkTypes[link.type].color}"></span>
            ${esc(link.label)} :
            <a data-id="${other.id}">${esc(other.name)}</a>
            ${link.note ? `<span class="note">${esc(link.note)}${link.url ? ` <a class="src" href="${esc(link.url)}" target="_blank" rel="noopener">기사</a>` : ""}</span>` : ""}
          </li>`).join("")}
      </ul>
      ${n.anon ? `<p class="hint">두 집안을 잇는 일반인이라 이름과 소속을 표시하지 않습니다.</p>`
        : `<a class="ext" href="https://ko.wikipedia.org/w/index.php?search=${q}" target="_blank" rel="noopener">위키백과에서 찾아보기</a>`}`;
    detail.querySelectorAll("a[data-id]").forEach((a) =>
      a.addEventListener("click", () => select(a.dataset.id, true)));
  }

  function select(id, move) {
    const n = byId.get(id);
    if (!n) return;
    const revealed = reveal([id], true);
    focusId = id;
    pathLinks = null;
    document.getElementById("path-result").innerHTML = "";
    showDetail(n);
    render();
    if (revealed || (move && isObit(n))) fitView(500, neighborhood(id));
    else if (move) centerOn(n);
  }

  function clearFocus() {
    focusId = null;
    pathLinks = null;
    document.getElementById("path-result").innerHTML = "";
    render();
  }
  svg.on("click", clearFocus);

  // ---------- 경로 찾기 (BFS) ----------
  function findPath(fromId, toId) {
    const prev = new Map([[fromId, null]]);
    const queue = [fromId];
    while (queue.length) {
      const cur = queue.shift();
      if (cur === toId) break;
      for (const { id, link } of adj.get(cur)) {
        if (!activeTypes.has(link.type) || prev.has(id)) continue;
        prev.set(id, { from: cur, link });
        queue.push(id);
      }
    }
    if (!prev.has(toId)) return null;
    const steps = [];
    for (let cur = toId; prev.get(cur); cur = prev.get(cur).from) steps.unshift({ ...prev.get(cur), to: cur });
    return steps;
  }

  function runPath() {
    const a = resolve(document.getElementById("path-from").value);
    const b = resolve(document.getElementById("path-to").value);
    const out = document.getElementById("path-result");
    if (!a || !b) { out.innerHTML = "<li>목록에 있는 이름을 입력하세요.</li>"; return; }
    const steps = findPath(a.id, b.id);
    if (!steps) { out.innerHTML = "<li>선택한 관계 종류로 연결되는 경로가 없습니다.</li>"; return; }

    reveal([a.id, b.id, ...steps.map((s) => s.to)], false);
    focusId = null;
    pathLinks = steps.map((s) => s.link);
    out.innerHTML = `<li><strong>${esc(a.name)}</strong></li>` + steps.map((s) =>
      `<li><span class="rel">${esc(s.link.label)}</span> <strong>${esc(byId.get(s.to).name)}</strong></li>`).join("");
    render();
    showDetail(b);
    fitView(500, [...new Set(pathLinks.flatMap((l) => [byId.get(sid(l.source)), byId.get(sid(l.target))]))]);
  }
  document.getElementById("path-go").addEventListener("click", runPath);
  ["path-from", "path-to"].forEach((id) =>
    document.getElementById(id).addEventListener("keydown", (e) => { if (e.key === "Enter") runPath(); }));

  // ---------- 검색 ----------
  // 동명이인은 "이름 (직함)" 으로 구분
  const nameCount = d3.rollup(nodes, (v) => v.length, (n) => n.name);
  const keyOf = (n) => (nameCount.get(n.name) > 1 && n.title ? `${n.name} (${n.title})` : n.name);
  const searchable = nodes.filter((n) => !n.anon);
  const byKey = new Map(searchable.map((n) => [keyOf(n), n]));
  function resolve(text) {
    const t = text.trim();
    if (!t) return null;
    return byKey.get(t) || searchable.find((n) => keyOf(n).includes(t)) || null;
  }
  const datalist = document.getElementById("names");
  searchable.slice().sort((a, b) => keyOf(a).localeCompare(keyOf(b), "ko")).forEach((n) => {
    const o = document.createElement("option");
    o.value = keyOf(n);
    datalist.appendChild(o);
  });
  const search = document.getElementById("search");
  const doSearch = () => { const n = resolve(search.value); if (n) select(n.id, true); };
  search.addEventListener("change", doSearch);
  search.addEventListener("keydown", (e) => { if (e.key === "Enter") doSearch(); });

  // ---------- 필터 / 범례 ----------
  const filters = document.getElementById("type-filters");
  Object.entries(META.linkTypes).forEach(([key, t]) => {
    const label = document.createElement("label");
    label.innerHTML = `<input type="checkbox" checked value="${key}"><span class="swatch line" style="background:${t.color}"></span>${esc(t.label)}`;
    label.querySelector("input").addEventListener("change", (e) => {
      e.target.checked ? activeTypes.add(key) : activeTypes.delete(key);
      render();
    });
    filters.appendChild(label);
  });

  const legend = document.getElementById("legend");
  Object.values(META.clusters).forEach((c) => {
    legend.insertAdjacentHTML("beforeend", `<span><i class="swatch" style="background:${c.color}"></i>${esc(c.label)}</span>`);
  });
  legend.insertAdjacentHTML("beforeend", `<span>원: 인물, 사각형: 기업/기관</span>`);

  // ---------- 부고 수집 범위 ----------
  const cov = document.getElementById("coverage");
  const srcs = obit.meta ? Object.values(obit.meta.sources) : [];
  if (cov && srcs.length) {
    const g = obit.meta.graph || {};
    cov.innerHTML = `<h2>부고 수집 범위</h2>
      <table class="cov"><thead><tr><th>언론사</th><th>기간</th><th>기사</th></tr></thead><tbody>
      ${srcs.map((s) => `<tr><td>${esc(s.press)}</td><td>${esc(s.collected_from || "-")} ~ ${esc(s.collected_to || "-")}</td><td>${s.articles}</td></tr>`).join("")}
      </tbody></table>
      <p class="hint">부고 ${g.entries || 0}건(중복 장례 합치면 ${g.obits || 0}건)에서 공인 ${g.public || 0}명, 관계 ${g.links || 0}건.
      비공개 연결 인물 ${g.bridges || 0}명. 가장 큰 연결망 ${g.largest || 0}명.
      부고 인물은 검색하거나 경로를 찾으면 그래프에 펼쳐집니다.</p>`;
  }

  // ---------- 컨트롤 ----------
  document.getElementById("zoom-in").addEventListener("click", () => svg.transition().call(zoom.scaleBy, 1.3));
  document.getElementById("zoom-out").addEventListener("click", () => svg.transition().call(zoom.scaleBy, 1 / 1.3));
  document.getElementById("reset").addEventListener("click", () => {
    shownIds.clear(); baseIds.forEach((id) => shownIds.add(id));
    showAll = false;
    const box = document.getElementById("show-all");
    if (box) box.checked = false;
    clearFocus(); rebuild(); fitView();
  });
  const allBox = document.getElementById("show-all");
  // 노드가 너무 많으면 한 화면에 그릴 수 없으므로 전체 표시를 숨긴다
  if (allBox && nodes.length > 3000) allBox.parentElement.hidden = true;
  if (allBox) allBox.addEventListener("change", (e) => {
    showAll = e.target.checked; clearFocus(); rebuild(); fitView();
  });

  function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  // URL 해시로 바로 열기: index.html#이재용
  const hash = decodeURIComponent(location.hash.slice(1));
  if (hash) { const n = resolve(hash); if (n) select(n.id, true); }

  render();
})();
