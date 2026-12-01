// Lesson part 03.10 (legalization at scale), generated from research/at-scale/atscale.json, which
// research/at-scale/legalize_at_scale.py writes. Every number on the page comes from that file.
import { readFileSync } from "node:fs";

const NAMES = { greedy_snap: "只取整", overlap_remove: "行内推开（教师版）", tetris: "Tetris", abacus_lite: "Abacus-lite（教师版）", abacus: "Abacus" };
const COLORS = { tetris: "#946a17", abacus_lite: "#a33b3b", abacus: "#0f6b5c" };
const f2 = (v) => (v == null ? "–" : v.toFixed(2));

export function chart(S, utils, key, title, yMax, dark = false) {
  const ink = dark ? "#eeeadd" : "#1b2320", mut = dark ? "#a9bab3" : "#5b665f", grid = dark ? "#1d3640" : "#e8e2d6";
  const W = 460, H = 260, L = 46, R = 16, T = 30, B = 40;
  const x = (u) => L + ((u - utils[0]) / (utils.at(-1) - utils[0])) * (W - L - R);
  const y = (v) => T + (1 - v / yMax) * (H - T - B);
  const ticks = [0, yMax / 2, yMax];
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${title}"><text x="${L}" y="18" font-size="14" fill="${ink}">${title}</text>`;
  for (const t of ticks) s += `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}" stroke="${grid}"/><text x="${L - 6}" y="${y(t) + 4}" font-size="12" text-anchor="end" fill="${mut}">${+t.toFixed(1)}</text>`;
  for (const u of utils) s += `<text x="${x(u)}" y="${H - B + 18}" font-size="12" text-anchor="middle" fill="${mut}">${Math.round(u * 100)}%</text>`;
  s += `<text x="${(L + W - R) / 2}" y="${H - 4}" font-size="12" text-anchor="middle" fill="${mut}">利用率</text>`;
  for (const name of ["tetris", "abacus_lite", "abacus"]) {
    const pts = S[name].filter((r) => r[key] != null).map((r) => [x(r.util), y(Math.min(r[key], yMax))]);
    if (!pts.length) continue;
    s += `<polyline fill="none" stroke="${COLORS[name]}" stroke-width="2.5" points="${pts.map((p) => p.join(",")).join(" ")}"/>`;
    s += pts.map(([px, py]) => `<circle cx="${px}" cy="${py}" r="3.5" fill="${COLORS[name]}"/>`).join("");
  }
  return s + "</svg>";
}

export function atscaleHtml(path = "research/at-scale/atscale.json") {
  const D = JSON.parse(readFileSync(path, "utf8"));
  const S = D.summary, utils = D.utils, n = D.seeds.length;
  const at = (name, u) => S[name].find((r) => r.util === u);
  const cells = D.runs.map((r) => r.cells);
  const rows = utils.map((u) => `<tr><td>${Math.round(u * 100)}%</td>${["greedy_snap", "overlap_remove", "tetris", "abacus_lite", "abacus"].map((k) => `<td>${at(k, u).legalRuns}/${at(k, u).runs}</td>`).join("")}<td>${f2(at("abacus_lite", u).average)} / ${f2(at("abacus_lite", u).max)}</td><td><b>${f2(at("abacus", u).average)} / ${f2(at("abacus", u).max)}</b></td></tr>`).join("");
  const firstFail = (k) => (S[k].find((r) => r.legalRuns < r.runs) || {}).util;
  const allFail = (k) => (S[k].find((r) => r.legalRuns === 0) || {}).util;
  const pct = (u) => `${Math.round(u * 100)}%`;
  const a50 = at("abacus", utils[0]), a95 = at("abacus", utils.at(-1)), l90 = at("abacus_lite", 0.9), b90 = at("abacus", 0.9);
  const yMaxAvg = Math.ceil(Math.max(...["tetris", "abacus_lite", "abacus"].flatMap((k) => S[k].map((r) => r.average ?? 0))) + 0.5);
  const yMaxMax = Math.ceil(Math.max(...["tetris", "abacus_lite", "abacus"].flatMap((k) => S[k].map((r) => r.max ?? 0))) / 10) * 10;
  return `<p>开场只有六个单元。真实设计有成千上万个，全局布局留下的重叠到处都是。这一节用<b>本课同一个检查器和同一套修复代码</b>，在 ${D.rows} 行 × ${D.sites} 个站点的合成全局布局上做实验：利用率（单元总宽 ÷ 全部站点）从 ${pct(utils[0])} 到 ${pct(utils.at(-1))}，每一档 ${n} 个布局，每个布局 ${Math.min(...cells)} 到 ${Math.max(...cells)} 个单元。每个结果都先交给检查器判定，再算位移；位移从全局布局（不变的参考）算起，单位是站点宽度。</p>
<div class="table-wrap" tabindex="0" role="region" aria-label="表格"><table class="contrib">
<thead><tr><th>利用率</th><th>只取整</th><th>行内推开</th><th>Tetris</th><th>Abacus-lite</th><th>Abacus</th><th>Abacus-lite 平均 / 最大位移</th><th>Abacus 平均 / 最大位移</th></tr></thead>
<tbody>${rows}</tbody></table></div>
<p class="small muted">前五列是“检查器判为合法的次数 / 布局数”；位移是合法结果的平均值。</p>
<p class="scale-key">${["tetris", "abacus_lite", "abacus"].map((k) => `<span style="--k:${COLORS[k]}"></span>${NAMES[k]}`).join("")}</p>
<div class="defs">
<article class="def"><div class="fig">${chart(S, utils, "average", "平均位移（站点）", yMaxAvg)}</div><h4>平均位移</h4><p>只画判为合法的结果；Tetris 在 ${pct(allFail("tetris"))} 以上没有一次合法，所以线断了。</p></article>
<article class="def"><div class="fig">${chart(S, utils, "max", "最大位移（站点）", yMaxMax)}</div><h4>最大位移</h4><p>平均值相近，最大值可以差很多。</p></article>
</div>
<ul>
<li><b>只取整永远不合法。</b>每一档每一次都留下几百处重叠，这就是 03.4 的“取整不等于合法”放大以后的样子。</li>
<li><b>教师的“行内推开”不平衡各行。</b>它只把单元放进最近的一行，从不换行；某一行装不下时，只能把单元压在行尾，于是在 ${pct(utils[0])} 的利用率下 ${n} 次里也只有 ${at("overlap_remove", utils[0]).legalRuns} 次合法。</li>
<li><b>Tetris 从不回头。</b>它按 x 从左到右，每个单元只放在各行已放部分的右边，前面留下的空隙不再利用。利用率到 ${pct(firstFail("tetris"))} 开始有布局放不下，${pct(allFail("tetris"))} 以上全部失败。</li>
<li><b>两种 Abacus 每次都合法，但代价分布不同。</b>${pct(0.9)} 时，Abacus-lite 的平均位移 ${f2(l90.average)}、最大 ${f2(l90.max)}；Abacus 平均 ${f2(b90.average)}、最大只有 ${f2(b90.max)}。Abacus-lite 找不到附近空位时会把单元扔到很远的地方；Abacus 以位移的<b>平方</b>为目标，大挪动代价高，所以最大值低得多。这就是 03.8 “总和与最大值”在大规模下的样子。</li>
<li><b>越满越贵。</b>Abacus 的平均位移从 ${pct(utils[0])} 的 ${f2(a50.average)} 增加到 ${pct(utils.at(-1))} 的 ${f2(a95.average)}，半周长线长随之增加 ${a50.hpwlChange.toFixed(0)}% 到 ${a95.hpwlChange.toFixed(0)}%（合成线网很短，所以百分比偏大）。全局布局器会把局部密度压在目标以下，原因就在这里。</li>
</ul>
<p class="callout">布局是合成的，不是真实全局布局器的输出；没有固定宏单元、多行高单元和区域约束；Tetris 是简化实现。所以这些数字说明的是各方法<b>会怎样失败、代价怎样增长</b>，而不是它们在工业设计上的精确表现。复现：<code>python3 research/at-scale/legalize_at_scale.py</code>（约半分钟，结果见 <code>research/at-scale/results.md</code>）。</p>`;
}

export function atscaleData(path = "research/at-scale/atscale.json") {
  return JSON.parse(readFileSync(path, "utf8"));
}
export const LEGEND = { NAMES, COLORS };
