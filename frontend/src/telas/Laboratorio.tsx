import { useState } from "react";
import { api, numero, quando, useBusca } from "../api";
import { Aviso, Logo, Titulo } from "../enfeites";

type Resultado = { modelo: string; erro: string; resposta: string; entrada: number; saida: number; segundos: number };
type Painel = {
  modelos: { id: string; nome: string; local: boolean }[];
  historico: { id: number; quando: string; pedido: string; resultados: Resultado[] }[];
};

export function Laboratorio() {
  const painel = useBusca<Painel>("/lab");
  const [pedido, setPedido] = useState("Explique em duas frases o que é injeção de dependência.");
  const [marcados, setMarcados] = useState<string[]>([]);
  const [resultados, setResultados] = useState<Resultado[]>([]);
  const [erro, setErro] = useState("");
  const [rodando, setRodando] = useState(false);
  const usaCota = marcados.some((m) => m.startsWith("claude:"));

  const marcar = (id: string) =>
    setMarcados((m) => (m.includes(id) ? m.filter((x) => x !== id) : [...m, id].slice(-3)));

  async function rodar() {
    setErro("");
    setRodando(true);
    setResultados([]);
    try {
      setResultados((await api<{ resultados: Resultado[] }>("/lab", "POST", { pedido, modelos: marcados })).resultados);
      painel.recarregar();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setRodando(false);
    }
  }

  return (
    <>
      <Titulo titulo="Laboratório"
        explicacao="Faça o mesmo pedido a até três modelos e compare a resposta, o tempo e os tokens." />
      <Aviso erro={erro || painel.erro} />
      <section className="painel">
        <label>Pedido
          <textarea rows={4} value={pedido} onChange={(e) => setPedido(e.target.value)} />
        </label>
        <div className="modelos">
          {painel.dados?.modelos.map((m) => (
            <label key={m.id} className="modelo">
              <input type="checkbox" checked={marcados.includes(m.id)} onChange={() => marcar(m.id)} />
              <span><b>{m.nome}</b><small>{m.local ? "roda neste computador" : "gasta sua cota do Claude"}</small></span>
            </label>
          ))}
        </div>
        {painel.dados && !painel.dados.modelos.some((m) => m.local) && (
          <p className="nota">Para comparar com modelos locais, abra o Ollama e atualize a página.</p>
        )}
        <button className="principal" disabled={rodando || !marcados.length || !pedido.trim()} onClick={rodar}>
          {rodando ? "Comparando…" : usaCota ? "Comparar usando minha cota" : "Comparar respostas"}
        </button>
        {rodando && <Logo tamanho={40} className="girando" />}
      </section>

      {!!resultados.length && <Respostas resultados={resultados} />}

      {!!painel.dados?.historico.length && (
        <section className="painel">
          <h2>Comparações anteriores</h2>
          {painel.dados.historico.map((h) => (
            <details key={h.id} className="explicacao">
              <summary>{quando(h.quando)}: {h.pedido.slice(0, 90)}</summary>
              <Respostas resultados={h.resultados} />
            </details>
          ))}
        </section>
      )}
    </>
  );
}

function Respostas({ resultados }: { resultados: Resultado[] }) {
  return (
    <div className="respostas">
      {resultados.map((r) => (
        <article key={r.modelo} className="ficha moldura">
          <h3>{r.modelo.replace(":", " ")}</h3>
          <p className="suave">{r.segundos} s, {numero(r.entrada)} tokens de entrada, {numero(r.saida)} de saída</p>
          {r.erro ? <p className="aviso">{r.erro}</p> : <p className="texto-resposta">{r.resposta}</p>}
        </article>
      ))}
    </div>
  );
}
