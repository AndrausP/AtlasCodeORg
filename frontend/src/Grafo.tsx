import dagre from "@dagrejs/dagre";
import {
  Background, BackgroundVariant, Controls, Edge, Handle, MarkerType, MiniMap, Node, NodeProps, Position,
  ReactFlow, ReactFlowInstance, useNodesState,
} from "@xyflow/react";
import { CSSProperties, useEffect, useMemo, useRef, useState } from "react";
import { Ligacao, No } from "./api";
import { Icone, NOMES_TIPO } from "./enfeites";
import { baixar, montarMermaid, montarSvg, Posicoes, svgParaPng } from "./exportar";
import { PainelVisual, useVisual, Visual } from "./visual";

const LARGURA = 236;
const ALTURA = 92;
// Nunca reduz além de 0.7: o texto precisa continuar legível. Mapa grande se arrasta.
const AJUSTE = { padding: "36px" as const, maxZoom: 1.15, minZoom: 0.7 };
const SELOS: Record<string, string> = {
  novo: "+ novo", removido: "✕ removido", mudou: "≈ mudou", sumiu: "✕ sumiu do código",
};
const ESPACOS = { compacto: [18, 36], normal: [34, 70], amplo: [64, 130] } as const;
const TIPO_LINHA = { curva: "default", degrau: "smoothstep", reta: "straight" } as const;

/** Camada de análise sobre o mapa: intensidade de 0 a 1 e um texto curto; `frio` marca o que nunca rodou. */
export type Marca = { nivel: number; rotulo: string; frio?: boolean };

type Dados = { no: No; aceso?: "ok" | "erro"; marca?: Marca; visual: Visual };

function Lugar({ data, selected }: NodeProps<Node<Dados>>) {
  const { no, aceso, marca, visual } = data;
  const vertical = visual.direcao === "TB";
  const situacao = no.diff && no.diff !== "igual" ? no.diff
    : no.estado === "mudou" || no.estado === "sumiu" ? no.estado : "";
  const semProva = no.verificado === 0;
  return (
    <div className={["lugar", `tipo-${no.tipo}`, situacao && `s-${situacao}`, semProva && "sem-prova",
      aceso && `aceso-${aceso}`, marca && !marca.frio && "calor", marca?.frio && "frio",
      selected && "escolhido"].filter(Boolean).join(" ")}
      style={marca && !marca.frio ? { "--calor": marca.nivel } as CSSProperties : undefined}>
      <Handle type="target" position={vertical ? Position.Top : Position.Left} />
      <span className="medalha"><Icone nome={no.tipo} tamanho={22} /></span>
      <div className="lugar-texto">
        <strong>{no.titulo}</strong>
        {visual.detalhes && (
          <small>{NOMES_TIPO[no.tipo]}{no.arquivo ? ` em ${no.arquivo.split("/").pop()}` : ""}</small>
        )}
        {situacao && <em>{SELOS[situacao]}</em>}
        {marca && <em>{marca.rotulo}</em>}
      </div>
      <Handle type="source" position={vertical ? Position.Bottom : Position.Right} />
    </div>
  );
}

const TIPOS = { lugar: Lugar };

function corDaSeta(classe: string) {
  return classe.includes("d-removido") || classe.includes("sem-prova") ? "#8a8a8a" : "#ededed";
}

function organizar(nos: No[], ligacoes: Ligacao[], v: Visual) {
  const [lado, fila] = ESPACOS[v.espaco];
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: v.direcao, nodesep: lado, ranksep: fila, marginx: 20, marginy: 20 });
  g.setDefaultEdgeLabel(() => ({}));
  nos.forEach((n) => g.setNode(n.id, { width: LARGURA, height: ALTURA }));
  ligacoes.forEach((l) => g.setEdge(l.de, l.para));
  dagre.layout(g);
  return new Map(nos.map((n) => {
    const p = g.node(n.id);
    return [n.id, { x: p.x! - LARGURA / 2, y: p.y! - ALTURA / 2 }];
  }));
}

type Props = {
  nos: No[];
  ligacoes: Ligacao[];
  escolhido?: string;
  aceso?: Map<string, "ok" | "erro">;
  marca?: Map<string, Marca>;
  onEscolher?: (id: string) => void;
  onMover?: (id: string, x: number, y: number) => void;
  /** Esquece as posições arrastadas (ao trocar direção ou espaçamento, ou ao pedir). */
  onReorganizar?: () => void;
  /** Nome base dos arquivos exportados. */
  nome?: string;
};

export function Grafo(p: Props) {
  const [visual, mudarVisual] = useVisual();
  const [painel, setPainel] = useState(false);

  const posicoes = useMemo(() => organizar(p.nos, p.ligacoes, visual),
    [p.nos, p.ligacoes, visual.direcao, visual.espaco]); // eslint-disable-line react-hooks/exhaustive-deps

  const [nodes, setNodes, onNodesChange] = useNodesState<Node<Dados>>([]);
  useEffect(() => {
    setNodes(p.nos.map((no) => ({
      id: no.id, type: "lugar",
      position: no.x != null && no.y != null ? { x: no.x, y: no.y } : posicoes.get(no.id)!,
      data: { no, aceso: p.aceso?.get(no.id), marca: p.marca?.get(no.id), visual },
      selected: no.id === p.escolhido,
    })));
  }, [p.nos, p.aceso, p.marca, p.escolhido, posicoes, visual, setNodes]);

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
  useEffect(() => { window.setTimeout(() => fluxo.current?.fitView(AJUSTE), 150); }, [cheia, posicoes]);

  const exportar = async (formato: "svg" | "png" | "json" | "mmd") => {
    setMenu(false);
    setErroExport("");
    try {
      const pos: Posicoes = new Map((fluxo.current?.getNodes() ?? []).map((n) => [n.id, n.position]));
      const base = (p.nome || "atlas").replace(/[^\w.-]+/g, "_");
      if (formato === "json") {
        baixar(`${base}.json`, new Blob([JSON.stringify({ nos: p.nos, ligacoes: p.ligacoes }, null, 2)], { type: "application/json" }));
      } else if (formato === "mmd") {
        baixar(`${base}.md`, new Blob([montarMermaid(p.nos, p.ligacoes, visual.direcao)], { type: "text/markdown" }));
      } else {
        const svg = montarSvg(p.nos, p.ligacoes, pos, visual);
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

  const edges: Edge[] = p.ligacoes.map((l, i) => {
    const perto = p.escolhido === l.de || p.escolhido === l.para;
    const percorrida = p.aceso?.has(l.de) && p.aceso?.has(l.para);
    const classe = [l.verificada === 0 && "sem-prova", l.diff && `d-${l.diff}`,
      perto && "perto", percorrida && "percorrida"].filter(Boolean).join(" ");
    const rotulo = l.rotulo || (l.tipo && l.tipo !== "chama" ? l.tipo : "");
    return {
      id: `${l.de}>${l.para}>${i}`, source: l.de, target: l.para, type: TIPO_LINHA[visual.linha],
      label: visual.rotulos && rotulo ? rotulo : undefined, className: classe,
      markerEnd: { type: MarkerType.ArrowClosed, width: 18, height: 18, color: corDaSeta(classe) },
      labelBgPadding: [8, 4] as [number, number], labelBgBorderRadius: 2,
    };
  });

  const mudar = (novo: Partial<Visual>) => {
    mudarVisual(novo);
    // Direção e espaçamento invalidam as posições arrastadas antes.
    if (("direcao" in novo || "espaco" in novo)) p.onReorganizar?.();
  };

  return (
    <div className={cheia ? "carta moldura cheia" : "carta moldura"} ref={quadro}>
      <ReactFlow
        nodes={nodes} edges={edges} nodeTypes={TIPOS} onNodesChange={aoMudar}
        onNodeClick={(_, n) => p.onEscolher?.(n.id)}
        onNodeDragStop={(_, n) => p.onMover?.(n.id, n.position.x, n.position.y)}
        nodesConnectable={false} deleteKeyCode={null}
        fitView fitViewOptions={AJUSTE} minZoom={0.25} onInit={(i) => { fluxo.current = i; }}
        className="dark" proOptions={{ hideAttribution: false }}
      >
        {visual.grade && <Background variant={BackgroundVariant.Lines} gap={48} lineWidth={1} />}
        <Controls showInteractive={false} />
        {visual.minimapa && <MiniMap pannable zoomable nodeColor="#4a4a4a" maskColor="rgb(0 0 0 / .7)" />}
      </ReactFlow>
      <div className="ferramentas">
        {erroExport && <span className="suave" role="alert">{erroExport}</span>}
        <button onClick={() => setPainel(!painel)} aria-expanded={painel}>Personalizar</button>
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
      {painel && (
        <PainelVisual visual={visual} mudar={mudar} reorganizar={p.onReorganizar}
          fechar={() => setPainel(false)} />
      )}
    </div>
  );
}
