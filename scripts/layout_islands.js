// 섬(연결 요소)마다 노드 좌표를 미리 계산해 js/data.obit.js 에 넣는다.
// 섬 이름도 여기서 붙인다: 섬 안에서 가장 많은 사람이 속한 기관 두 곳, 기관이 없으면 가장 연결이 많은 인물.
// 사용: node scripts/layout_islands.js
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const ROOT = path.resolve(__dirname, "..");
const d3 = require(path.join(ROOT, "js/d3.v7.9.0.min.js"));
const ctx = { window: {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(ROOT, "js/data.js"), "utf8"), ctx);
const obitPath = path.join(ROOT, "js/data.obit.js");
vm.runInContext(fs.readFileSync(obitPath, "utf8"), ctx);
const base = ctx.window.RELATION_DATA, obit = ctx.window.RELATION_DATA_OBIT;

const nodes = base.nodes.concat(obit.nodes).map((n) => ({ id: n.id, name: n.name, kind: n.kind, cluster: n.cluster }));
const links = base.links.concat(obit.links).map((l) => ({ source: l.source, target: l.target, type: l.type }));
const adj = new Map(nodes.map((n) => [n.id, []]));
links.forEach((l) => { adj.get(l.source).push(l.target); adj.get(l.target).push(l.source); });

// 연결 요소
const comp = new Map(), islands = [];
for (const n of nodes) {
  if (comp.has(n.id)) continue;
  const idx = islands.length, members = [], stack = [n.id];
  comp.set(n.id, idx);
  while (stack.length) {
    const c = stack.pop(); members.push(c);
    for (const o of adj.get(c)) if (!comp.has(o)) { comp.set(o, idx); stack.push(o); }
  }
  islands.push(members);
}
const byId = new Map(nodes.map((n) => [n.id, n]));
const order = islands.map((m, i) => i).sort((a, b) => islands[b].length - islands[a].length);

const out = { pos: {}, islands: [] };
const t0 = Date.now();
const usedNames = new Map();
order.forEach((ci, rank) => {
  const ids = islands[ci];
  const sub = ids.map((id) => ({ id }));
  const set = new Set(ids);
  const subLinks = links.filter((l) => set.has(l.source)).map((l) => ({ source: l.source, target: l.target, type: l.type }));
  const big = sub.length > 2000;
  const sim = d3.forceSimulation(sub)
    .force("link", d3.forceLink(subLinks).id((d) => d.id).distance((l) => (l.type === "family" ? 50 : 80)).strength(0.7))
    .force("charge", d3.forceManyBody().strength(big ? -200 : -260).theta(big ? 1.2 : 0.9).distanceMax(big ? 500 : 600))
    .force("collide", d3.forceCollide(big ? 24 : 26))
    .force("x", d3.forceX().strength(big ? 0.02 : 0.05)).force("y", d3.forceY().strength(big ? 0.02 : 0.05))
    .stop();
  sim.tick(big ? 250 : 200);
  sub.forEach((d) => { out.pos[d.id] = [Math.round(d.x), Math.round(d.y)]; });

  // 이름 짓기
  const orgs = ids.map((id) => byId.get(id)).filter((n) => n.kind === "org")
    .sort((a, b) => adj.get(b.id).length - adj.get(a.id).length);
  const ppl = ids.map((id) => byId.get(id)).filter((n) => n.kind === "person" && !n.cluster.startsWith("anon") && n.name !== "비공개")
    .sort((a, b) => adj.get(b.id).length - adj.get(a.id).length);
  let name = orgs.length ? orgs.slice(0, 2).map((o) => o.name).join(", ") : `${ppl[0] ? ppl[0].name : "무명"} 집안`;
  const dup = usedNames.get(name) || 0;
  usedNames.set(name, dup + 1);
  if (dup) name += ` ${dup + 1}`;
  out.islands.push({ id: rank, name: name + " 섬", size: ids.length, ids });
});
obit.layout = out;
// 게시 파일 한도(16MB) 때문에 간선은 data.obit.links.js 로 나눠 쓴다 (build_obit_graph.py 를 다시 돌리면 함께 만들어진다)
const head = "// scripts/build_obit_graph.py 와 scripts/layout_islands.js 가 생성한 파일. 직접 고치지 마세요.\n";
const { links: obitLinks, ...rest } = obit;
fs.writeFileSync(obitPath, head + "window.RELATION_DATA_OBIT = " + JSON.stringify(rest) + ";\n");
// 간선이 많아 두 파일로 나눈다: links.js 가 앞 절반, links2.js 가 뒤 절반을 이어 붙인다
const half = Math.ceil(obitLinks.length / 2);
fs.writeFileSync(obitPath.replace(/\.js$/, ".links.js"), head + "window.RELATION_DATA_OBIT.links = " + JSON.stringify(obitLinks.slice(0, half)) + ";\n");
fs.writeFileSync(obitPath.replace(/\.js$/, ".links2.js"), head + "window.RELATION_DATA_OBIT.links = window.RELATION_DATA_OBIT.links.concat(" + JSON.stringify(obitLinks.slice(half)) + ");\n");
console.log(`섬 ${islands.length}개, 가장 큰 섬 ${out.islands[0].size}명 (${out.islands[0].name}), 배치 ${Date.now() - t0}ms`);
console.log(out.islands.slice(0, 15).map((i) => `${i.name}(${i.size})`).join(" / "));
