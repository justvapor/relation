(function () {
  "use strict";

  const META = window.RELATION_META;
  const obit = window.RELATION_DATA_OBIT || { nodes: [], links: [] };
  const layout = obit.layout || null;

  const nodes = window.RELATION_DATA.nodes.concat(obit.nodes).map((d) => ({ ...d }));
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const links = window.RELATION_DATA.links.concat(obit.links).map((d, i) => ({
    ...d, id: i, source: byId.get(d.source), target: byId.get(d.target),
  }));

  const adj = new Map(nodes.map((n) => [n.id, []]));
  links.forEach((l) => {
    adj.get(l.source.id).push({ id: l.target.id, link: l });
    adj.get(l.target.id).push({ id: l.source.id, link: l });
  });

  // ---------- 섬 (연결 요소) ----------
  // 미리 계산된 배치가 있으면 그것을 쓰고, 없으면 여기서 연결 요소를 구한다.
  let islands;
  const islandOf = new Map();
  if (layout) {
    islands = layout.islands;
  } else {
    islands = [];
    nodes.forEach((n) => {
      if (islandOf.has(n.id)) return;
      const ids = [], stack = [n.id];
      islandOf.set(n.id, islands.length);
      while (stack.length) {
        const c = stack.pop(); ids.push(c);
        adj.get(c).forEach(({ id }) => { if (!islandOf.has(id)) { islandOf.set(id, islands.length); stack.push(id); } });
      }
      islands.push({ id: islands.length, name: `${n.name} 섬`, size: ids.length, ids });
    });
    islands.sort((a, b) => b.size - a.size).forEach((isl, i) => { isl.id = i; });
  }
  islands.forEach((isl) => isl.ids.forEach((id) => islandOf.set(id, isl.id)));

  const selected = new Set([0]);     // 처음 화면: 가장 큰 섬
  const activeTypes = new Set(Object.keys(META.linkTypes));
  let focusId = null;
  let pathLinks = null;
  let visNodes = [], visLinks = [];

  // ---------- 그래프 ----------
  const svg = d3.select("#graph");
  const root = svg.append("g");
  const zoom = d3.zoom().scaleExtent([0.01, 16]).on("zoom", (e) => {
    root.attr("transform", e.transform);
    // 강조된 이름표는 축소해도 화면에서 같은 크기로 보이도록 역배율을 준다
    root.style("--inv", e.transform.k < 1 ? 1 / e.transform.k : 1);
    root.style("--tk", 1 / e.transform.k);   // 이름표는 항상 화면 기준 크기
    scheduleLabels();
  });
  svg.call(zoom).on("dblclick.zoom", null);
  const linkLayer = root.append("g"), labelLayer = root.append("g"), nodeLayer = root.append("g");
  let linkSel = linkLayer.selectAll("line"), labelSel = labelLayer.selectAll("text"), nodeSel = nodeLayer.selectAll("g");

  // 섬마다 미리 계산한 좌표를 쓰고, 여러 섬은 가로로 나란히 놓는다.
  function placeIslands() {
    let offset = 0;
    [...selected].sort((a, b) => a - b).forEach((iid) => {
      const isl = islands[iid];
      const pts = isl.ids.map((id) => (layout ? layout.pos[id] : null) || [Math.random() * 200, Math.random() * 200]);
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      pts.forEach(([x, y]) => { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); });
      const yc = (y0 + y1) / 2;
      isl.ids.forEach((id, i) => {
        const n = byId.get(id);
        n.x = pts[i][0] - x0 + offset;
        n.y = pts[i][1] - yc;
      });
      offset += (x1 - x0) + 260;
    });
  }

  // 중요도: 정리된 관계도 인물 > 공인 > 생존 인물 > 연결 많은 순. 비공개 연결 인물은 맨 뒤.
  const degree = (n) => adj.get(n.id).length;
  const basePri = (n) => (n.cluster !== "obit" && !n.anon ? 1e6 : 0) + (n.anon ? 0 : 1e5)
    + (String(n.title).startsWith("고인") ? 0 : 1e4) + Math.min(degree(n), 9999);
  let visSet = new Set();

  function rebuild() {
    placeIslands();
    visSet = new Set();
    selected.forEach((iid) => islands[iid].ids.forEach((id) => visSet.add(id)));
    visNodes = nodes.filter((n) => visSet.has(n.id)).sort((a, b) => basePri(b) - basePri(a));
    visLinks = links.filter((l) => visSet.has(l.source.id) && visSet.has(l.target.id));
    draw();
    renderIslandList();
  }

  // ---------- 확대 단계별 표시 ----------
  // 화면을 칸으로 나눠 칸마다 가장 중요한 인물 하나만 그린다.
  // 멀리서는 굵직한 인물만 보이고, 확대할수록 칸 안의 인물이 하나씩 드러난다.
  let shownNodes = [], shownLinks = [];
  function pickShown() {
    const el = svg.node();
    const W = el.clientWidth, H = el.clientHeight;
    const t = d3.zoomTransform(el);
    const cell = t.k >= 2 ? 30 : 44;
    const used = new Set(), out = [], inSet = new Set();
    const add = (n) => { out.push(n); inSet.add(n.id); };
    if (litNodes) litNodes.forEach((id) => { const n = byId.get(id); if (n && visSet.has(id)) add(n); });
    for (const n of visNodes) {
      if (inSet.has(n.id)) continue;
      const sx = t.applyX(n.x), sy = t.applyY(n.y);
      if (sx < -60 || sx > W + 60 || sy < -60 || sy > H + 60) continue;
      const key = Math.floor(sx / cell) + "," + Math.floor(sy / cell);
      if (used.has(key)) continue;
      used.add(key); add(n);
      if (out.length > 2500) break;
    }
    const ls = new Map();
    out.forEach((n) => adj.get(n.id).forEach(({ id, link }) => {
      if (inSet.has(id) || (litLinks && litLinks.has(link.id))) ls.set(link.id, link);
    }));
    shownNodes = out;
    shownLinks = [...ls.values()].filter((l) => inSet.has(l.source.id) && inSet.has(l.target.id));
  }

  function joinShown() {
    const small = shownNodes.length < 1500;
    linkSel = linkLayer.selectAll("line").data(shownLinks, (d) => d.id).join("line")
      .attr("class", "link")
      .attr("stroke", (d) => META.linkTypes[d.type].color)
      .attr("stroke-width", 1.6)
      .attr("stroke-dasharray", (d) => d.src === "dart" && d.type === "family" ? "5 3" : META.linkTypes[d.type].dash);
    labelSel = labelLayer.selectAll("text").data(shownLinks, (d) => d.id).join("text")
      .attr("class", "link-label").attr("text-anchor", "middle").text((d) => d.label);
    nodeSel = nodeLayer.selectAll("g.node").data(shownNodes, (d) => d.id).join((enter) => {
      const g = enter.append("g")
        .attr("class", (d) => "node " + d.kind + (d.cluster === "obit" || d.anon ? " obit" : " core"))
        .on("click", (e, d) => { e.stopPropagation(); select(d.id, true); });
      g.filter((d) => d.kind === "person").append("circle")
        .attr("r", (d) => radius(d))
        .attr("fill", (d) => META.clusters[d.cluster].color)
        .attr("fill-opacity", (d) => (String(d.title).startsWith("고인") ? 0.35 : 1));
      g.filter((d) => d.kind === "org").append("rect")
        .attr("x", -8).attr("y", -8).attr("width", 16).attr("height", 16).attr("rx", 3)
        .attr("fill", (d) => META.clusters[d.cluster].color).attr("fill-opacity", 0.6);
      g.append("text").attr("y", -14).attr("text-anchor", "middle").text((d) => d.name);
      return g;
    });
    // 노드가 적을 때만 끌어서 옮기기 허용
    nodeSel.on(".drag", null);
    if (small) {
      nodeSel.call(d3.drag()
        .on("drag", function (e, d) {
          d.x = e.x; d.y = e.y;
          d3.select(this).attr("transform", `translate(${d.x},${d.y})`);
          linkSel.filter((l) => l.source === d || l.target === d).call(drawLinks);
          labelSel.filter((l) => l.source === d || l.target === d).call(drawLabels);
        }));
    }
    linkSel.call(drawLinks);
    labelSel.call(drawLabels);
    nodeSel.attr("transform", (d) => `translate(${d.x},${d.y})`);
  }

  // ---------- 이름표 겹침 정리 ----------
  // 화면 안에 있는 이름표를 우선순위대로 놓고, 이미 놓인 것과 겹치면 숨긴다.
  const radius = (n) => (n.kind === "org" ? 8 : 6 + Math.min(degree(n), 8));
  let labelTimer = null;
  function scheduleLabels() {
    clearTimeout(labelTimer);
    labelTimer = setTimeout(updateLabels, 60);
  }
  function updateLabels() {
    pickShown();
    joinShown();
    applyClasses();
    const cnt = document.getElementById("island-count");
    if (cnt) cnt.textContent = `${selected.size}개 섬 선택, ${visNodes.length.toLocaleString()}명 중 ${shownNodes.length.toLocaleString()}명 표시${shownNodes.length < visNodes.length ? " (확대하면 더 보입니다)" : ""}`;
    const el = svg.node();
    const W = el.clientWidth, H = el.clientHeight;
    const t = d3.zoomTransform(el);
    const k = t.k, inv = k < 1 ? 1 / k : 1;
    const cell = 60, grid = new Map(), shown = new Set();
    const lit = new Set(nodeSel.filter(".lit, .focus").data().map((d) => d.id));
    const cands = [];
    shownNodes.forEach((n) => {
      const sx = t.applyX(n.x), sy = t.applyY(n.y);
      if (sx < -80 || sx > W + 80 || sy < -40 || sy > H + 40) return;
      const isLit = lit.has(n.id);
      if (n.anon && !isLit) return;              // 비공개 노드 이름표는 강조될 때만
      const fs = isLit ? 13 : 12;                 // 이름표는 화면에서 항상 같은 크기
      const pri = isLit ? 1e9 : (n.cluster !== "obit" && !n.anon ? 1e6 : 0) + degree(n);
      cands.push({ n, sx, sy, fs, pri, dy: radius(n) * k + 5 });
    });
    cands.sort((a, b) => b.pri - a.pri);
    if (k >= 1) {
      cands.forEach((c) => {
        const r = radius(c.n) * k;
        const box = [c.sx - r, c.sy - r, c.sx + r, c.sy + r];
        for (let gx = Math.floor(box[0] / cell); gx <= Math.floor(box[2] / cell); gx++)
          for (let gy = Math.floor(box[1] / cell); gy <= Math.floor(box[3] / cell); gy++) {
            const key = gx + "," + gy;
            if (!grid.has(key)) grid.set(key, []);
            grid.get(key).push(box);
          }
      });
    }
    for (const c of cands) {
      const gap = k < 0.5 ? 28 : 6;               // 멀리서 볼 때는 이름표 사이를 더 띄운다
      const w = c.n.name.length * c.fs + gap, h = c.fs * 1.4 + (k < 0.5 ? 10 : 0);
      const x0 = c.sx - w / 2, x1 = c.sx + w / 2, y1 = c.sy - c.dy + h * 0.25, y0 = y1 - h;
      // 다른 노드의 원도 장애물로 본다 (확대했을 때 이름이 원을 덮지 않도록)
      const cx0 = Math.floor(x0 / cell), cx1 = Math.floor(x1 / cell), cy0 = Math.floor(y0 / cell), cy1 = Math.floor(y1 / cell);
      let hit = false;
      for (let gx = cx0; gx <= cx1 && !hit; gx++) for (let gy = cy0; gy <= cy1 && !hit; gy++) {
        const list = grid.get(gx + "," + gy);
        if (list) hit = list.some((b) => !(x1 < b[0] || x0 > b[2] || y1 < b[1] || y0 > b[3]));
      }
      if (hit && c.pri < 1e9) continue;
      const box = [x0, y0, x1, y1];
      for (let gx = cx0; gx <= cx1; gx++) for (let gy = cy0; gy <= cy1; gy++) {
        const key = gx + "," + gy;
        if (!grid.has(key)) grid.set(key, []);
        grid.get(key).push(box);
      }
      shown.add(c.n.id);
    }
    nodeSel.select("text")
      .style("display", (d) => (shown.has(d.id) ? null : "none"))
      .attr("y", (d) => (shown.has(d.id) ? -(radius(d) * k + 5) : -14));
  }

  const drawLinks = (sel) => sel.attr("x1", (d) => d.source.x).attr("y1", (d) => d.source.y)
    .attr("x2", (d) => d.target.x).attr("y2", (d) => d.target.y);
  const drawLabels = (sel) => sel.attr("x", (d) => (d.source.x + d.target.x) / 2)
    .attr("y", (d) => (d.source.y + d.target.y) / 2 - 3);
  function draw() { scheduleLabels(); }

  function fitView(duration = 600, subset = visNodes) {
    if (!subset.length) return;
    const el = svg.node();
    const w = el.clientWidth, h = el.clientHeight;
    const pad = subset === visNodes ? 0 : 120;
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    subset.forEach((n) => { x0 = Math.min(x0, n.x); x1 = Math.max(x1, n.x); y0 = Math.min(y0, n.y); y1 = Math.max(y1, n.y); });
    const k = Math.min(1.6, 0.9 / Math.max((x1 - x0 + pad) / w, (y1 - y0 + pad) / h, 1e-6));
    const t = d3.zoomIdentity.translate(w / 2, h / 2).scale(k).translate(-(x0 + x1) / 2, -(y0 + y1) / 2);
    svg.transition().duration(duration).call(zoom.transform, t);
  }

  // 다른 섬에 있는 노드가 필요하면 그 섬을 켠다
  function ensureShown(ids) {
    let changed = false;
    ids.forEach((id) => {
      const iid = islandOf.get(id);
      if (iid != null && !selected.has(iid)) { selected.add(iid); changed = true; }
    });
    if (changed) rebuild();
    return changed;
  }
  const neighborhood = (id) => [byId.get(id), ...adj.get(id).map(({ id: o }) => byId.get(o))];

  // ---------- 화면 상태 반영 ----------
  let litNodes = null, litLinks = null;
  const visible = (l) => activeTypes.has(l.type);
  function render() {
    litNodes = null; litLinks = null;
    if (pathLinks) {
      litLinks = new Set(pathLinks.map((l) => l.id));
      litNodes = new Set(pathLinks.flatMap((l) => [l.source.id, l.target.id]));
    } else if (focusId) {
      litLinks = new Set();
      litNodes = new Set([focusId]);
      adj.get(focusId).forEach(({ id, link }) => {
        if (visible(link)) { litLinks.add(link.id); litNodes.add(id); }
      });
    }
    scheduleLabels();
  }
  function applyClasses() {
    linkSel
      .style("display", (d) => (visible(d) || (litLinks && litLinks.has(d.id)) ? null : "none"))
      .classed("dim", (d) => litLinks && !litLinks.has(d.id))
      .classed("hl", (d) => litLinks && litLinks.has(d.id));
    labelSel.classed("show", (d) => litLinks && litLinks.has(d.id));
    nodeSel
      .classed("dim", (d) => litNodes && !litNodes.has(d.id))
      .classed("lit", (d) => litNodes && litNodes.has(d.id))
      .classed("focus", (d) => d.id === focusId);
  }

  // ---------- 관계 호칭 ----------
  // 부고, 결혼 간선: label 은 source 가 target 에게 누구인지, kin 은 target 이 source 에게 누구인지(원문 관계어).
  // 정리된 관계도(data.js)의 "부자, 모녀" 같은 짝 이름은 앞 글자가 source, 뒤 글자가 target 이다.
  const PAIR = {
    "부자": ["아버지", "아들"], "부녀": ["아버지", "딸"], "모자": ["어머니", "아들"], "모녀": ["어머니", "딸"],
    "양부자": ["양부", "양자"], "친부자": ["생부", "친아들"],
  };
  const CHILD = new Set(["자녀", "아들", "딸", "장남", "차남", "삼남", "장녀", "차녀", "삼녀", "맏딸", "맏아들", "외아들", "외동딸"]);
  const KIN_NAME = { "선친": "부친", "아버지": "부친", "어머니": "모친", "빙부": "장인", "빙모": "장모",
    "시부": "시아버지", "시모": "시어머니", "부군": "남편", "처": "아내", "자부": "며느리", "형님": "형", "누님": "누나" };
  const INVERSE = {
    "사위": "장인/장모", "며느리": "시부모", "손주": "조부모", "손녀": "조부모", "외손주": "외조부모",
    "부모": "자녀", "장인장모": "사위", "시부모": "며느리", "조카": "삼촌/고모/이모",
  };
  // other 가 지금 보는 인물에게 누구인지
  function kinOf(link, otherIsSource) {
    const lab = link.label;
    if (PAIR[lab]) return PAIR[lab][otherIsSource ? 0 : 1];
    if (otherIsSource) return lab === "장인장모" ? "장인/장모" : lab;
    if (link.kin) return KIN_NAME[link.kin] || link.kin;
    if (CHILD.has(lab)) return "부모";
    return INVERSE[lab] || lab;
  }

  // ---------- 상세 패널 ----------
  const detail = document.getElementById("detail");
  function showDetail(n) {
    const order = Object.keys(META.linkTypes);
    const rels = adj.get(n.id)
      .map(({ id, link }) => ({ other: byId.get(id), link,
        role: link.type === "family" ? kinOf(link, link.source.id === id) : link.label }))
      .sort((a, b) => order.indexOf(a.link.type) - order.indexOf(b.link.type));
    const q = encodeURIComponent(n.name + (n.kind === "person" && n.title ? " " + n.title.split(" ")[0] : ""));
    const isl = islands[islandOf.get(n.id)];
    detail.innerHTML = `
      <h2>상세 정보</h2>
      <p class="detail-name">${esc(n.name)}</p>
      <p class="detail-sub">${esc(n.title || "")}${n.years ? " (" + esc(n.years) + ")" : ""}</p>
      ${isl ? `<p class="hint">${esc(isl.name)} (${isl.size.toLocaleString()}명)</p>` : ""}
      ${rels.length ? `<p class="hint">굵은 글씨는 각 사람이 ${esc(n.name)}에게 누구인지입니다.</p>` : ""}
      <ul class="rel-list">
        ${rels.slice(0, 80).map(({ other, link, role }) => `
          <li>
            <span class="swatch line" style="background:${META.linkTypes[link.type].color}"></span>
            <b class="rel-role">${esc(role)}</b>
            <a data-id="${esc(other.id)}">${esc(other.name)}</a>${other.kind === "person" && other.title && !other.anon ? ` <span class="rel-title">${esc(other.title)}</span>` : ""}
            ${link.note ? `<span class="note">${esc(link.note)}${link.url ? ` <a class="src" href="${esc(link.url)}" target="_blank" rel="noopener">기사</a>` : ""}</span>` : ""}
          </li>`).join("")}
        ${rels.length > 80 ? `<li class="note">외 ${rels.length - 80}건</li>` : ""}
      </ul>
      ${n.anon ? `<p class="hint">두 집안을 잇는 일반인이라 이름과 소속을 표시하지 않습니다.</p>`
        : `<a class="ext" href="https://ko.wikipedia.org/w/index.php?search=${q}" target="_blank" rel="noopener">위키백과에서 찾아보기</a>`}`;
    detail.querySelectorAll("a[data-id]").forEach((a) =>
      a.addEventListener("click", () => select(a.dataset.id, true)));
  }

  function select(id, move) {
    const n = byId.get(id);
    if (!n) return;
    const changed = ensureShown([id]);
    focusId = id;
    pathLinks = null;
    document.getElementById("path-result").innerHTML = "";
    showDetail(n);
    render();
    if (move || changed) fitView(500, neighborhood(id));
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
    for (let qi = 0; qi < queue.length; qi++) {
      const cur = queue[qi];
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
    if (!steps) {
      const ia = islands[islandOf.get(a.id)], ib = islands[islandOf.get(b.id)];
      out.innerHTML = ia !== ib
        ? `<li>서로 다른 섬에 있어 연결되지 않습니다. (${esc(ia.name)}, ${esc(ib.name)})</li>`
        : "<li>선택한 관계 종류로 연결되는 경로가 없습니다.</li>";
      return;
    }
    ensureShown([a.id, b.id]);
    focusId = null;
    pathLinks = steps.map((s) => s.link);
    out.innerHTML = `<li><strong>${esc(a.name)}</strong></li>` + steps.map((s) =>
      `<li><span class="rel">${esc(s.link.label)}</span> <strong>${esc(byId.get(s.to).name)}</strong></li>`).join("");
    render();
    showDetail(b);
    fitView(500, [...new Set(pathLinks.flatMap((l) => [l.source, l.target]))]);
  }
  document.getElementById("path-go").addEventListener("click", runPath);
  ["path-from", "path-to"].forEach((id) =>
    document.getElementById(id).addEventListener("keydown", (e) => { if (e.key === "Enter") runPath(); }));

  // ---------- 검색 (동명이인은 "이름 (직함)") ----------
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
  datalist.innerHTML = searchable.map(keyOf).sort((a, b) => a.localeCompare(b, "ko"))
    .map((k) => `<option value="${esc(k)}">`).join("");
  const search = document.getElementById("search");
  const doSearch = () => { const n = resolve(search.value); if (n) select(n.id, true); };
  search.addEventListener("change", doSearch);
  search.addEventListener("keydown", (e) => { if (e.key === "Enter") doSearch(); });

  // ---------- 랜덤 인물 (위키의 '임의 문서'처럼) ----------
  // 이름이 공개된 인물 중 가족 관계가 있고 연결이 3개 이상인 사람만 뽑는다.
  const randomPool = searchable.filter((n) => n.kind === "person" && /^[가-힣]{2,4}$/.test(n.name) && !["고인", "비공개", "미상"].includes(n.name) &&
    adj.get(n.id).length >= 3 && adj.get(n.id).some(({ link }) => link.type === "family"));
  document.getElementById("random").addEventListener("click", () => {
    if (!randomPool.length) return;
    const n = randomPool[Math.floor(Math.random() * randomPool.length)];
    selected.clear();
    selected.add(islandOf.get(n.id));
    rebuild();
    search.value = keyOf(n);
    select(n.id, true);
  });

  // ---------- 섬 선택 ----------
  const islandList = document.getElementById("island-list");
  const islandFilter = document.getElementById("island-filter");
  function renderIslandList() {
    if (!islandList) return;
    const q = (islandFilter.value || "").trim();
    const pick = islands.filter((isl) => selected.has(isl.id) ||
      (q ? isl.name.includes(q) || isl.ids.some((id) => { const n = byId.get(id); return !n.anon && n.name === q; }) : isl.size >= 5));
    islandList.innerHTML = pick.slice(0, 150).map((isl) => `
      <label class="island"><input type="checkbox" value="${isl.id}" ${selected.has(isl.id) ? "checked" : ""}>
        <span class="iname">${esc(isl.name)}</span><span class="isize">${isl.size.toLocaleString()}명</span></label>`).join("")
      + (pick.length > 150 ? `<p class="hint">외 ${pick.length - 150}개. 이름으로 찾아 보세요.</p>` : "");
    document.getElementById("island-count").textContent =
      `${selected.size}개 선택, 노드 ${visNodes.length.toLocaleString()}개 표시 중`;
  }
  if (islandList) {
    islandList.addEventListener("change", (e) => {
      const id = +e.target.value;
      e.target.checked ? selected.add(id) : selected.delete(id);
      if (!selected.size) selected.add(0);
      clearFocus(); rebuild(); render(); fitView();
    });
    islandFilter.addEventListener("input", renderIslandList);
  }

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
  legend.insertAdjacentHTML("beforeend", `<span>원: 인물, 사각형: 기업/기관, 흐린 원: 고인</span>`);

  // ---------- 부고 수집 범위 ----------
  const cov = document.getElementById("coverage");
  const srcs = obit.meta ? Object.values(obit.meta.sources) : [];
  if (cov && srcs.length) {
    const g = obit.meta.graph || {};
    const f = (v) => (v || 0).toLocaleString();
    const row = (s) => `<tr><td>${esc(s.press)}</td><td>${esc(s.collected_from || "-")} ~ ${esc(s.collected_to || "-")}${s.post_ids ? `<br><small>${esc(s.post_ids)}</small>` : ""}</td><td>${f(s.articles)}</td></tr>`;
    const table = (title, rows) => rows.length ? `<h3>${title}</h3>
      <table class="cov"><thead><tr><th>매체</th><th>기간</th><th>기사</th></tr></thead><tbody>${rows.map(row).join("")}</tbody></table>` : "";
    const nl = obit.meta.newslibrary || {};
    const nlRows = (kind) => Object.entries(nl[kind] || {}).map(([press, v]) => ({ press, ...v }));
    cov.innerHTML = `<h2>수집 범위</h2>
      ${table("부고", srcs)}
      ${table("부고 (중앙일보 사이트맵, 1995~2013)", Object.entries((obit.meta.archive || {}).obituaries || {}).map(([press, v]) => ({ press, ...v })))}
      ${table("부고 (네이버 뉴스 검색)", Object.entries((obit.meta.naver || {}).obituaries || {}).map(([press, v]) => ({ press, ...v })))}
      ${table("부음 (네이버 뉴스 라이브러리, 옛 지면)", nlRows("obituaries"))}
      ${table("결혼란", Object.values(obit.meta.weddings || {}))}
      ${table("결혼 기사 (중앙일보 사이트맵, 1995~2013)", Object.entries((obit.meta.archive || {}).weddings || {}).map(([press, v]) => ({ press, ...v })))}
      ${table("결혼 기사 (네이버 뉴스 검색)", Object.entries((obit.meta.naver || {}).weddings || {}).map(([press, v]) => ({ press, ...v })))}
      ${table("결혼 기사 (네이버 뉴스 라이브러리, 옛 지면)", nlRows("weddings"))}
      <p class="hint">부고 ${f(g.entries)}건(중복 장례 합치면 ${f(g.obits)}건), 결혼 ${f(g.weddings)}건에서 공인 ${f(g.public)}명, 관계 ${f(g.links)}건.
      비공개 연결 인물 ${f(g.bridges)}명. 섬 ${f(islands.length)}개.</p>`;
  }

  // ---------- 컨트롤 ----------
  document.getElementById("zoom-in").addEventListener("click", () => svg.transition().call(zoom.scaleBy, 1.4));
  document.getElementById("zoom-out").addEventListener("click", () => svg.transition().call(zoom.scaleBy, 1 / 1.4));
  document.getElementById("reset").addEventListener("click", () => {
    selected.clear(); selected.add(0);
    clearFocus(); rebuild(); render(); fitView();
  });

  function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  rebuild();
  render();
  fitView(0);

  // URL 해시로 바로 열기: index.html#이재용
  const hash = decodeURIComponent(location.hash.slice(1));
  if (hash) { const n = resolve(hash); if (n) select(n.id, true); }
})();
