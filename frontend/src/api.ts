import { useCallback, useEffect, useState } from "react";

export type Estado = { git: boolean; branch: string; commit: string; sujo: boolean };
export type Projeto = {
  id: number; nome: string; caminho: string; branch_base: string;
  modulos: number; branches_mapeadas: number; existe: boolean; estado: Estado | null;
};
export type Tipo = "tela" | "endpoint" | "logica" | "dados" | "ia" | "externo";
export type Diff = "novo" | "removido" | "mudou" | "igual";
export type No = {
  id: string; tipo: Tipo; titulo: string; arquivo?: string; linha?: number; simbolo?: string;
  verificado?: number; estado?: "atual" | "mudou" | "sumiu" | "externo";
  diff?: Diff; x?: number | null; y?: number | null;
};
export type Ligacao = {
  de: string; para: string; tipo?: string; rotulo?: string; evidencia?: string;
  verificada?: number; diff?: Diff;
};
export type Mapa = {
  modulo: string; branch: string; branch_do_mapa: string; herdado: boolean; commit: string;
  sujo: boolean; criado_em: string; nos: No[]; ligacoes: Ligacao[];
};
export type Modulo = { modulo: string; nos: number; herdado: boolean; mudados: number };
export type Branch = {
  nome: string; remota: boolean; data: string; autor: string; assunto: string; em_uso: boolean;
  a_frente: number; atras: number; incorporada: boolean; mapas: number;
};
export type Card = {
  id: number; modulo: string; alvo: string; pergunta: string; resposta: string; revisar_em: string;
};

export async function api<T>(caminho: string, metodo = "GET", corpo?: unknown): Promise<T> {
  let resposta: Response;
  try {
    resposta = await fetch(`/api${caminho}`, {
      method: metodo,
      headers: corpo === undefined ? undefined : { "Content-Type": "application/json" },
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    });
  } catch {
    throw new Error("O Atlas não respondeu. Confira se o servidor ainda está rodando.");
  }
  const dados = await resposta.json().catch(() => null);
  if (!resposta.ok) throw new Error(dados?.erro ?? `O pedido falhou (${resposta.status}).`);
  return dados as T;
}

/** Busca de novo sempre que o caminho muda. Caminho vazio não busca nada. */
export function useBusca<T>(caminho: string) {
  const [dados, setDados] = useState<{ de: string; valor: T } | null>(null);
  const [erro, setErro] = useState("");
  const [volta, setVolta] = useState(0);
  useEffect(() => {
    if (!caminho) return;
    let vivo = true;
    setErro("");
    api<T>(caminho).then(
      (valor) => vivo && setDados({ de: caminho, valor }),
      (e: Error) => { if (vivo) { setErro(e.message); setDados(null); } },
    );
    return () => { vivo = false; };
  }, [caminho, volta]);
  const recarregar = useCallback(() => setVolta((v) => v + 1), []);
  return { dados: dados && dados.de === caminho ? dados.valor : null, erro, recarregar };
}

export const q = (parametros: Record<string, string | number>) =>
  new URLSearchParams(Object.entries(parametros).map(([k, v]) => [k, String(v)])).toString();

export const numero = (n: number) =>
  new Intl.NumberFormat("pt-BR", { notation: n >= 10000 ? "compact" : "standard", maximumFractionDigits: 1 }).format(n);

export const quando = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
