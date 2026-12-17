import dagre from "@dagrejs/dagre";
import {
  Background, BackgroundVariant, Controls, Edge, Handle, MarkerType, Node, NodeProps, Position,
  ReactFlow, ReactFlowInstance, useNodesState,
} from "@xyflow/react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Ligacao, No } from "./api";
import { Icone, NOMES_TIPO } from "./enfeites";
import { baixar, montarMermaid, montarSvg, Posicoes, svgParaPng } from "./exportar";

const LARGURA = 236;
const ALTURA = 92;
// Nunca reduz além de 0.7: o texto precisa continuar legível. Mapa grande se arrasta.
const AJUSTE = { padding: "36px" as const, maxZoom: 1.15, minZoom: 0.7 };
const SELOS: Record<string, string> = {
  novo: "+ novo", removido: "✕ removido", mudou: "≈ mudou", sumiu: "✕ sumiu do código",
};

type Dados = { no: No; aceso?: "ok" | "erro"; simples?: boolean };

function Lugar({ data, selected }: NodeProps<Node<Dados>>) {
  const { no, aceso, simples } = data;
  const situacao = no.diff && no.diff !== "igual" ? no.diff
    : no.estado === "mudou" || no.estado === "sumiu" ? no.estado : "";
  const semProva = !simples && no.verificado === 0;
  return (
    <div className={["lugar", `tipo-${no.tipo}`, situacao && `s-${situacao}`, semProva && "sem-prova",
      aceso && `aceso-${aceso}`, selected && "escolhido"].filter(Boolean).join(" ")}>
      <Handle type="target" position={Position.Left} />
      <span className="medalha"><Icone nome={no.tipo} tamanho={22} /></span>
      <div className="lugar-texto">
        <strong>{no.titulo}</strong>
        <small>{NOMES_TIPO[no.tipo]}{!simples && no.arquivo ? ` em ${no.arquivo.split("/").pop()}` : ""}</small>
        {situacao && <em>{SELOS[situacao]}</em>}
      </div>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}

const TIPOS = { lugar: Lugar };

function corDaSeta(classe: string) {
  if (classe.includes("d-removido") || classe.includes("sem-prova")) return "#8a8a8a";
  return "#ededed";
}

function organizar(nos: No[], ligacoes: Ligacao[]) {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: "LR", nodesep: 34, ranksep: 70, marginx: 20, marginy: 20 });
  g.setDefaultEdgeLabel(() => ({}));
  nos.forEach((n) => g.setNode(n.id, { width: LARGURA, height: ALTURA }));
  ligacoes.forEach((l) => g.setEdge(l.de, l.para));
  dagre.layout(g);
  return new Map(nos.map((n) => {
    const p = g.node(n.id);
    return [n.id, { x: p.x! - LARGURA / 2, y: p.y! - ALTURA / 2 }];
  }));
}

export type ArestaExtra = { de: string; para: string; classe: string };

type Props = {
  nos: No[];
  ligacoes: Ligacao[];
  escolhido?: string;
  aceso?: Map<string, "ok" | "erro">;
  /** Modo de estudo: sem pistas e com ligações feitas pela pessoa. */
  desenho?: boolean;
  arestas?: ArestaExtra[];
  onEscolher?: (id: string) => void;
  onMover?: (id: string, x: number, y: number) => void;
  onLigar?: (de: string, para: string) => void;
  onDesligar?: (de: string, para: string) => void;
  /** Nome base dos arquivos exportados. */
  nome?: string;
};

export function Grafo(p: Props) {
  // No exercício o layout não pode revelar as ligações: os nós ficam em grade.
  const posicoes = useMemo(() => p.desenho
    ? new Map(p.nos.map((n, i) => [n.id, { x: (i % 3) * 320, y: Math.floor(i / 3) * 140 + (i % 3) * 28 }]))
    : organizar(p.nos, p.ligacoes), [p.nos, p.ligacoes, p.desenho]);

  const [nodes, setNodes, onNodesChange] = useNodesState<Node<Dados>>([]);
  useEffect(() => {
    setNodes(p.nos.map((no) => ({
      id: no.id, type: "lugar",
      position: !p.desenho && no.x != null && no.y != null ? { x: no.x, y: no.y } : posicoes.get(no.id)!,
      data: { no, aceso: p.aceso?.get(no.id), simples: p.desenho },
      selected: no.id === p.escolhido,
    })));
  }, [p.nos, p.aceso, p.escolhido, p.desenho, posicoes, setNodes]);

  // Refaz o enquadramento quando a área muda de tamanho (ex.: ao abrir a ficha).
  const quadro = useRef<HTMLDivElement>(null);
  const fluxo = useRef<ReactFlowInstance<Node<Dados>, Edge> | null>(null);
  useEffect(() => {
    let espera = 0;
    const observador = new ResizeObserver(() => {
      window.clearTimeout(espera);
      espera = window.setTimeout(() => fluxo.current?.fitView(AJUSTE), 120);
    });
    observador.observe(quadro.current!);
    return () => { observador.disconnect(); window.clearTimeout(espera); };
  }, []);

  const [cheia, setCheia] = useState(false);
  const [menu, setMenu] = useState(false);
  const [erroExport, setErroExport] = useState("");

  // Tela cheia: cobre a janela inteira (e pede à janela o modo de tela cheia, quando o sistema deixa).
  const alternarCheia = () => {
    const ligar = !cheia;
    setCheia(ligar);
    if (ligar) quadro.current?.requestFullscreen?.().catch(() => undefined);
    else if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
  };
  useEffect(() => {
    if (!cheia) return;
    const tecla = (e: KeyboardEvent) => { if (e.key === "Escape") setCheia(false); };
    const saiu = () => { if (!document.fullscreenElement) setCheia(false); };
    window.addEventListener("keydown", tecla);
    document.addEventListener("fullscreenchange", saiu);
    return () => { window.removeEventListener("keydown", tecla); document.removeEventListener("fullscreenchange", saiu); };
  }, [cheia]);
  useEffect(() => { window.setTimeout(() => fluxo.current?.fitView(AJUSTE), 150); }, [cheia]);

  const exportar = async (formato: "svg" | "png" | "json" | "mmd") => {
    setMenu(false);
    setErroExport("");
    try {
      const pos: Posicoes = new Map((fluxo.current?.getNodes() ?? []).map((n) => [n.id, n.position]));
      const base = (p.nome || "atlas").replace(/[^\w.-]+/g, "_");
      const ligs = p.ligacoes;
      if (formato === "json") {
        baixar(`${base}.json`, new Blob([JSON.stringify({ nos: p.nos, ligacoes: ligs }, null, 2)], { type: "application/json" }));
      } else if (formato === "mmd") {
        baixar(`${base}.md`, new Blob([montarMermaid(p.nos, ligs)], { type: "text/markdown" }));
      } else {
        const svg = montarSvg(p.nos, ligs, pos);
        if (formato === "svg") baixar(`${base}.svg`, new Blob([svg], { type: "image/svg+xml" }));
        else baixar(`${base}.png`, await svgParaPng(svg));
      }
    } catch (e) { setErroExport((e as Error).message); }
  };

  const medido = useRef(false);
  const aoMudar: typeof onNodesChange = (mudancas) => {
    onNodesChange(mudancas);
    if (!medido.current) { // o primeiro aviso é o da medição
      medido.current = true;
      window.setTimeout(() => fluxo.current?.fitView(AJUSTE), 60);
    }
  };

  const edges: Edge[] = (p.arestas
    ? p.arestas.map((a) => ({ ...a, rotulo: "" }))
    : p.ligacoes.map((l) => {
      const perto = p.escolhido === l.de || p.escolhido === l.para;
      const percorrida = p.aceso?.has(l.de) && p.aceso?.has(l.para);
      return {
        de: l.de, para: l.para,
        rotulo: l.rotulo || (l.tipo && l.tipo !== "chama" ? l.tipo : ""),
        classe: [l.verificada === 0 && "sem-prova", l.diff && `d-${l.diff}`,
          perto && "perto", percorrida && "percorrida"].filter(Boolean).join(" "),
      };
    })
  ).map((a, i) => ({
    id: `${a.de}>${a.para}>${i}`, source: a.de, target: a.para, label: a.rotulo || undefined,
    className: a.classe, markerEnd: { type: MarkerType.ArrowClosed, width: 18, height: 18, color: corDaSeta(a.classe) },
    labelBgPadding: [8, 4] as [number, number], labelBgBorderRadius: 6,
  }));

  return (
    <div className={cheia ? "carta moldura cheia" : "carta moldura"} ref={quadro}>
      <ReactFlow
        nodes={nodes} edges={edges} nodeTypes={TIPOS} onNodesChange={aoMudar}
        onNodeClick={(_, n) => p.onEscolher?.(n.id)}
        onNodeDragStop={(_, n) => p.onMover?.(n.id, n.position.x, n.position.y)}
        onConnect={(c) => c.source !== c.target && p.onLigar?.(c.source, c.target)}
        onEdgeClick={(_, e) => p.onDesligar?.(e.source, e.target)}
        nodesConnectable={!!p.onLigar} deleteKeyCode={null}
        fitView fitViewOptions={AJUSTE} minZoom={0.25} onInit={(i) => { fluxo.current = i; }}
        className="dark" proOptions={{ hideAttribution: false }}
      >
        <Background variant={BackgroundVariant.Lines} gap={48} lineWidth={1} />
        <Controls showInteractive={false} />
      </ReactFlow>
      {!p.desenho && (
        <div className="ferramentas">
          {erroExport && <span className="suave" role="alert">{erroExport}</span>}
          <div className="menu-export">
            <button onClick={() => setMenu(!menu)} aria-expanded={menu}>Exportar</button>
            {menu && (
              <div>
                <button onClick={() => exportar("svg")}>Imagem SVG</button>
                <button onClick={() => exportar("png")}>Imagem PNG</button>
                <button onClick={() => exportar("json")}>Dados JSON</button>
                <button onClick={() => exportar("mmd")}>Mermaid (.md)</button>
              </div>
            )}
          </div>
          <button onClick={alternarCheia}>{cheia ? "Sair (Esc)" : "Tela cheia"}</button>
        </div>
      )}
    </div>
  );
}
