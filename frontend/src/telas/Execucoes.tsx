import { useMemo, useState } from "react";
import { Mapa, numero, q, quando, useBusca } from "../api";
import { Contexto } from "../App";
import { Aviso, Copiar, Titulo, Vazio } from "../enfeites";
import { Grafo } from "../Grafo";

type Execucao = {
  id: number; modulo: string; nome: string; status: "ok" | "erro"; quando: string; passos: number;
  duracao_ms: number; tokens_entrada: number; tokens_saida: number;
};
type Passo = {
  ordem: number; chave: string; titulo: string; duracao_ms: number; status: "ok" | "erro"; log: string;
  tokens_entrada: number; tokens_saida: number;
};

export function Execucoes({ projeto, branch }: Contexto) {
  const base = `/projetos/${projeto.id}`;
  const lista = useBusca<Execucao[]>(`${base}/execucoes`);
  const [escolha, setEscolha] = useState(0);
  const atual = lista.dados?.find((e) => e.id === escolha) ?? lista.dados?.[0];
  const detalhe = useBusca<{ passos: Passo[] }>(atual ? `/execucoes/${atual.id}` : "");
  const mapa = useBusca<Mapa>(atual?.modulo ? `${base}/fluxo?${q({ modulo: atual.modulo, branch })}` : "");
  const passos = detalhe.dados?.passos ?? [];
  const total = Math.max(1, passos.reduce((s, p) => s + p.duracao_ms, 0));
  const aceso = useMemo(
    () => new Map(detalhe.dados?.passos.filter((p) => p.chave).map((p) => [p.chave, p.status])),
    [detalhe.dados]);
  let decorrido = 0;

  const exemplo = `curl -X POST ${window.location.origin}/api/rastros -H "Content-Type: application/json" -d "{\\"projeto\\":${projeto.id},\\"modulo\\":\\"meu modulo\\",\\"nome\\":\\"teste\\",\\"passos\\":[{\\"no\\":\\"src/a.py#f\\",\\"titulo\\":\\"Passo 1\\",\\"duracao_ms\\":12,\\"status\\":\\"ok\\",\\"log\\":\\"ola\\"}]}"`;

  return (
    <>
      <Titulo titulo="Execuções"
        explicacao="O que aconteceu de verdade quando o programa rodou: a ordem dos passos, o tempo de cada um e onde falhou.">
        <button onClick={() => { lista.recarregar(); mapa.recarregar(); }}>Atualizar</button>
      </Titulo>
      <Aviso erro={lista.erro || detalhe.erro} />
      {lista.dados?.length === 0 && (
        <Vazio titulo="Nenhuma execução recebida">
          <p>Faça seu programa enviar os passos para o Atlas. Teste com este comando no terminal (cmd):</p>
          <Copiar texto={exemplo} />
        </Vazio>
      )}
      {atual && (
        <div className="diario">
          <aside className="painel indice">
            <h2>Registros</h2>
            {lista.dados!.map((e) => (
              <button key={e.id} className="item" aria-pressed={e.id === atual.id} onClick={() => setEscolha(e.id)}>
                <strong>{e.status === "erro" ? "✕ " : "✓ "}{e.nome}</strong>
                <small>{quando(e.quando)}, {numero(e.duracao_ms)} ms
                  {e.tokens_saida ? `, ${numero(e.tokens_entrada + e.tokens_saida)} tokens` : ""}</small>
              </button>
            ))}
            <details><summary>Como enviar do meu programa</summary><Copiar texto={exemplo} /></details>
          </aside>
          <div className="diario-corpo">
            {mapa.dados
              ? <Grafo key={atual.id} nos={mapa.dados.nos} ligacoes={mapa.dados.ligacoes} aceso={aceso} />
              : <p className="suave">{mapa.erro || "Esta execução não aponta para um módulo mapeado."}</p>}
            <section className="painel">
              <h2>Passo a passo</h2>
              <ol className="trilha">
                {passos.map((p) => {
                  const inicio = (decorrido / total) * 100;
                  decorrido += p.duracao_ms;
                  return (
                    <li key={p.ordem} className={p.status}>
                      <strong>{p.titulo || p.chave}</strong>
                      <i><b style={{ left: `${inicio}%`, width: `max(4px, ${(p.duracao_ms / total) * 100}%)` }} /></i>
                      <span>{numero(p.duracao_ms)} ms{p.status === "erro" ? ", falhou" : ""}</span>
                      {p.log && <code>{p.log}</code>}
                      {!!p.tokens_saida && <small>{numero(p.tokens_entrada)} tokens de entrada, {numero(p.tokens_saida)} de saída</small>}
                    </li>
                  );
                })}
              </ol>
            </section>
          </div>
        </div>
      )}
    </>
  );
}
