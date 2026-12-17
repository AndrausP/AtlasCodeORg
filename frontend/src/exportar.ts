import { Ligacao, No } from "./api";
import { Visual } from "./visual";

/** Exportação do mapa: tudo local, sem biblioteca externa. */

export type Posicoes = Map<string, { x: number; y: number }>;

const L = 236;
const A = 76;
const FONTE = "JetBrains Mono, Consolas, monospace";

const esc = (t: string) =>
  t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const cortar = (t: string, n: number) => (t.length > n ? `${t.slice(0, n - 1)}…` : t);

export function montarSvg(nos: No[], ligacoes: Ligacao[], pos: Posicoes, v: Pick<Visual, "direcao" | "linha" | "detalhes" | "rotulos">): string {
  const caixas = nos.filter((n) => pos.has(n.id));
  const margem = 30;
  const xs = caixas.map((n) => pos.get(n.id)!.x), ys = caixas.map((n) => pos.get(n.id)!.y);
  const x0 = Math.min(...xs) - margem, y0 = Math.min(...ys) - margem;
  const larg = Math.max(...xs) + L + margem - x0, alt = Math.max(...ys) + A + margem - y0;

  const setas = ligacoes.filter((l) => pos.has(l.de) && pos.has(l.para)).map((l) => {
    const a = pos.get(l.de)!, b = pos.get(l.para)!;
    const vert = v.direcao === "TB";
    const x1 = vert ? a.x + L / 2 : a.x + L, y1 = vert ? a.y + A : a.y + A / 2;
    const x2 = vert ? b.x + L / 2 : b.x, y2 = vert ? b.y : b.y + A / 2;
    const m = Math.max(30, (vert ? Math.abs(y2 - y1) : Math.abs(x2 - x1)) / 2);
    const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    const caminho = v.linha === "reta" ? `M${x1} ${y1} L${x2} ${y2}`
      : v.linha === "degrau"
        ? (vert ? `M${x1} ${y1} L${x1} ${my} L${x2} ${my} L${x2} ${y2}` : `M${x1} ${y1} L${mx} ${y1} L${mx} ${y2} L${x2} ${y2}`)
        : (vert ? `M${x1} ${y1} C${x1} ${y1 + m} ${x2} ${y2 - m} ${x2} ${y2}` : `M${x1} ${y1} C${x1 + m} ${y1} ${x2 - m} ${y2} ${x2} ${y2}`);
    const cor = l.verificada === 0 ? "#8a8a8a" : "#ededed";
    const traco = l.verificada === 0 ? ' stroke-dasharray="5 5"' : "";
    const rotulo = v.rotulos ? l.rotulo || (l.tipo && l.tipo !== "chama" ? l.tipo : "") : "";
    return `<path d="${caminho}" fill="none" stroke="${cor}"${traco} stroke-width="1.3" marker-end="url(#p)"/>`
      + (rotulo ? `<text x="${mx}" y="${my - 5}" text-anchor="middle" font-size="10" fill="#8a8a8a">${esc(cortar(rotulo, 28))}</text>` : "");
  });

  const blocos = caixas.map((n) => {
    const p = pos.get(n.id)!;
    const traco = n.verificado === 0 ? ' stroke-dasharray="4 4"' : "";
    const sub = v.detalhes ? [n.tipo, n.arquivo?.split("/").pop()].filter(Boolean).join(" · ") : "";
    return `<g transform="translate(${p.x} ${p.y})"><rect width="${L}" height="${A}" rx="2" fill="#000" stroke="#4a4a4a"${traco}/>`
      + `<text x="14" y="${v.detalhes ? 32 : 43}" font-size="13" fill="#ededed">${esc(cortar(n.titulo, 27))}</text>`
      + `<text x="14" y="52" font-size="10.5" fill="#8a8a8a">${esc(cortar(sub, 32))}</text></g>`;
  });

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${larg}" height="${alt}" viewBox="${x0} ${y0} ${larg} ${alt}" font-family="${FONTE}">`
    + `<rect x="${x0}" y="${y0}" width="${larg}" height="${alt}" fill="#000"/>`
    + `<defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#ededed"/></marker></defs>`
    + `${setas.join("")}${blocos.join("")}</svg>`;
}

export function montarMermaid(nos: No[], ligacoes: Ligacao[], direcao: "TB" | "LR" = "LR"): string {
  const id = new Map(nos.map((n, i) => [n.id, `n${i}`]));
  const linhas = [`flowchart ${direcao}`];
  nos.forEach((n) => linhas.push(`  ${id.get(n.id)}["${n.titulo.replace(/"/g, "'")}"]`));
  ligacoes.forEach((l) => {
    if (!id.has(l.de) || !id.has(l.para)) return;
    const seta = l.verificada === 0 ? "-.->" : "-->";
    const rotulo = l.rotulo || (l.tipo && l.tipo !== "chama" ? l.tipo : "");
    linhas.push(`  ${id.get(l.de)} ${seta}${rotulo ? `|${rotulo.replace(/[|"]/g, "'")}|` : ""} ${id.get(l.para)}`);
  });
  return "```mermaid\n" + linhas.join("\n") + "\n```\n";
}

export function baixar(nome: string, blob: Blob) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export function svgParaPng(svg: string): Promise<Blob> {
  return new Promise((ok, falha) => {
    const largura = Number(/width="([\d.]+)"/.exec(svg)?.[1] ?? 1200);
    const altura = Number(/height="([\d.]+)"/.exec(svg)?.[1] ?? 800);
    const escala = Math.min(2, 8000 / Math.max(largura, altura));
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas");
      c.width = Math.round(largura * escala);
      c.height = Math.round(altura * escala);
      const ctx = c.getContext("2d")!;
      ctx.drawImage(img, 0, 0, c.width, c.height);
      c.toBlob((b) => (b ? ok(b) : falha(new Error("Não deu para gerar o PNG."))), "image/png");
    };
    img.onerror = () => falha(new Error("Não deu para gerar o PNG."));
    img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  });
}
