import { ReactNode, useState } from "react";
import { Tipo } from "./api";

const TRACOS: Record<string, string> = {
  projetos: "M3 7h6l2 2h10v11H3z",
  mapa: "M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2zM9 4v14M15 6v14",
  branches: "M6 4v16M6 14c0-5 12-2 12-8M6 4.5a1.5 1.5 0 100 .1M6 20a1.5 1.5 0 100 .1M18 6a1.5 1.5 0 100 .1",
  estudo: "M2 9l10-5 10 5-10 5zM6 11.5V17c4 3 8 3 12 0v-5.5M22 9v6",
  tokens: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  execucoes: "M3 12h4l3-8 4 16 3-8h4",
  lab: "M9 3h6M10 3v6l-5 9a2 2 0 002 3h10a2 2 0 002-3l-5-9V3M8 14h8",
  tela: "M3 5h18v12H3zM8 21h8M12 17v4",
  endpoint: "M4 12h13M13 6l6 6-6 6M4 5v14",
  logica: "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2",
  dados: "M4 6c0-4 16-4 16 0s-16 4-16 0v12c0 4 16 4 16 0V6M4 12c0 4 16 4 16 0",
  ia: "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2zM19 16l1 3 2 1-2 1-1 2",
  externo: "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
};

export const Icone = ({ nome, tamanho = 20 }: { nome: string; tamanho?: number }) => (
  <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={TRACOS[nome]} />
  </svg>
);

export const NOMES_TIPO: Record<Tipo, string> = {
  tela: "Tela", endpoint: "Entrada", logica: "Regra", dados: "Dados", ia: "Modelo de IA", externo: "Serviço externo",
};

/** Rosa dos ventos: a marca do Atlas. */
export function Rosa({ tamanho = 44, className = "" }: { tamanho?: number; className?: string }) {
  const ponta = (angulo: number, raio: number, largura: number) => (
    <g transform={`rotate(${angulo})`} key={`${angulo}-${raio}`}>
      <path d={`M0 ${-raio} L${largura} 0 L0 0 Z`} fill="currentColor" />
      <path d={`M0 ${-raio} L${-largura} 0 L0 0 Z`} fill="currentColor" opacity=".45" />
    </g>
  );
  return (
    <svg width={tamanho} height={tamanho} viewBox="-50 -50 100 100" className={`rosa ${className}`} aria-hidden="true">
      <circle r="44" fill="none" stroke="currentColor" strokeWidth=".8" />
      <circle r="39" fill="none" stroke="currentColor" strokeWidth="3" strokeDasharray="1 5.12" />
      <circle r="24" fill="none" stroke="currentColor" strokeWidth=".8" opacity=".6" />
      {[45, 135, 225, 315].map((a) => ponta(a, 30, 6))}
      {[0, 90, 180, 270].map((a) => ponta(a, 49, 8))}
      <circle r="5" fill="#000000" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

export function Titulo({ titulo, explicacao, children }: { titulo: string; explicacao: string; children?: ReactNode }) {
  return (
    <header className="titulo">
      <div>
        <h1>{titulo}</h1>
        <p>{explicacao}</p>
      </div>
      {children && <div className="acoes">{children}</div>}
    </header>
  );
}

export function Vazio({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <div className="vazio moldura">
      <Rosa tamanho={96} />
      <h2>{titulo}</h2>
      {children}
    </div>
  );
}

export const Aviso = ({ erro }: { erro: string }) => (erro ? <p className="aviso" role="alert">{erro}</p> : null);

export function Copiar({ texto }: { texto: string }) {
  const [copiado, setCopiado] = useState(false);
  return (
    <div className="copiar">
      <code>{texto}</code>
      <button onClick={() => navigator.clipboard.writeText(texto).then(() => setCopiado(true))}>
        {copiado ? "Copiado" : "Copiar"}
      </button>
    </div>
  );
}
