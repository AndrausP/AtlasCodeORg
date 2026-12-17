import { useEffect, useMemo, useState } from "react";
import { api, Mapa, numero, q, quando, useBusca } from "../api";
import { Contexto } from "../App";
import { Aviso, Copiar, Titulo, Vazio } from "../enfeites";
import { Grafo, Marca } from "../Grafo";

type Execucao = {
  id: number; modulo: string; nome: string; status: "ok" | "erro"; quando: string; passos: number;
  duracao_ms: number; tokens_entrada: number; tokens_saida: number;
};
type Passo = {
  ordem: number; chave: string; titulo: string; duracao_ms: number; status: "ok" | "erro"; log: string;
  tokens_entrada: number; tokens_saida: number; arquivo: string; linha: number;
};
type DadosNo = { chamadas: number; execucoes: number; erros: number; media_ms: number; p95_ms: number; max_ms: number };
type Estatisticas = {
  execucoes: number; nos: Record<string, DadosNo>; nunca: string[];
  cobertura: { total: number; executados: number };
};

type Visao = "execucao" | "tempo" | "falhas" | "cobertura";
type Filtro = "todos" | "erros" | "lentos";
const VISOES: [Visao, string][] = [["execucao", "Esta execução"], ["tempo", "Tempo"], ["falhas", "Falhas"], ["cobertura", "Cobertura"]];
const FILTROS: [Filtro, string][] = [["todos", "Todos"], ["erros", "Só erros"], ["lentos", "Mais lentos"]];
const VELOCIDADES = [1, 2, 4];

const onde = (p: Passo) => (p.arquivo ? `${p.arquivo}:${p.linha}` : p.chave);

export function Execucoes({ projeto, branch }: Contexto) {
  const base = `/projetos/${projeto.id}`;
  const lista = useBusca<Execucao[]>(`${base}/execucoes`);
  const conexao = useBusca<{ rastrear: string }>("/conexao");
  const [escolha, setEscolha] = useState(0);
  const atual = lista.dados?.find((e) => e.id === escolha) ?? lista.dados?.[0];
  const detalhe = useBusca<{ passos: Passo[] }>(atual ? `/execucoes/${atual.id}` : "");
  const mapa = useBusca<Mapa>(atual?.modulo ? `${base}/fluxo?${q({ modulo: atual.modulo, branch })}` : "");
  const estat = useBusca<Estatisticas>(atual?.modulo ? `${base}/estatisticas?${q({ modulo: atual.modulo, branch })}` : "");
  const passos = useMemo(() => detalhe.dados?.passos ?? [], [detalhe.dados]);
  const total = Math.max(1, passos.reduce((s, p) => s + p.duracao_ms, 0));

  const [visao, setVisao] = useState<Visao>("execucao");
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [pos, setPos] = useState(0); // quantos passos já aconteceram na reprodução
  const [tocando, setTocando] = useState(false);
  const [vel, setVel] = useState(1);
  const [copiado, setCopiado] = useState(false);
  const [erroLocal, setErroLocal] = useState("");

  useEffect(() => { setPos(passos.length); setTocando(false); setCopiado(false); }, [passos]);
  useEffect(() => {
    if (!tocando) return;
    if (pos >= passos.length) { setTocando(false); return; }
    const espera = Math.min(1200, Math.max(300, passos[pos].duracao_ms)) / vel;
    const t = window.setTimeout(() => setPos(pos + 1), espera);
    return () => window.clearTimeout(t);
  }, [tocando, pos, vel, passos]);

  const reproduzir = () => {
    if (tocando) { setTocando(false); return; }
    if (pos >= passos.length) setPos(Math.min(1, passos.length));
    setTocando(true);
  };
  const irPara = (n: number) => { setTocando(false); setPos(n); };

  const aceso = useMemo(() => {
    const m = new Map<string, "ok" | "erro">();
    passos.slice(0, pos).forEach((p) => { if (p.chave) m.set(p.chave, m.get(p.chave) === "erro" ? "erro" : p.status); });
    return m;
  }, [passos, pos]);
  const emAndamento = pos > 0 && (pos < passos.length || tocando);
  const agora = emAndamento ? passos[pos - 1]?.chave : undefined;

  const marca = useMemo(() => {
    if (visao === "execucao" || !estat.dados || !mapa.dados) return undefined;
    const e = estat.dados;
    const maior = Math.max(1, ...Object.values(e.nos).map((n) => n.media_ms));
    const m = new Map<string, Marca>();
    mapa.dados.nos.filter((n) => n.arquivo && n.estado !== "sumiu").forEach((n) => {
      const d = e.nos[n.id];
      if (!d) { m.set(n.id, { nivel: 0, frio: true, rotulo: visao === "cobertura" ? "nunca executou" : "sem dados" }); return; }
      if (visao === "tempo") m.set(n.id, { nivel: d.media_ms / maior, rotulo: `${numero(d.media_ms)} ms em média` });
      else if (visao === "falhas") m.set(n.id, { nivel: d.erros / d.chamadas, rotulo: d.erros ? `${d.erros} de ${d.chamadas} falharam` : "sem falhas" });
      else m.set(n.id, { nivel: 0.5, rotulo: `${d.execucoes} ${d.execucoes === 1 ? "execução" : "execuções"}` });
    });
    return m;
  }, [visao, estat.dados, mapa.dados]);

  // Ponto de falha: o último passo com erro é onde o problema nasceu (quem chamou só repassou).
  const falha = [...passos].reverse().find((p) => p.status === "erro");
  const ultimoBom = falha ? [...passos].reverse().find((p) => p.ordem < falha.ordem && p.status === "ok") : undefined;

  const lentos = useMemo(
    () => new Set([...passos].sort((a, b) => b.duracao_ms - a.duracao_ms).slice(0, 3).map((p) => p.ordem)), [passos]);
  const inicios = useMemo(() => { let t = 0; return passos.map((p) => { const i = t; t += p.duracao_ms; return i; }); }, [passos]);
  const visiveis = passos.filter((p) => filtro === "todos" || (filtro === "erros" ? p.status === "erro" : lentos.has(p.ordem)));

  async function copiarRelato() {
    if (!atual) return;
    setErroLocal("");
    try {
      const r = await api<{ texto: string }>(`/execucoes/${atual.id}/relato`);
      await navigator.clipboard.writeText(r.texto);
      setCopiado(true);
    } catch (e) { setErroLocal((e as Error).message); }
  }

  const titulos = new Map(mapa.dados?.nos.map((n) => [n.id, n.titulo]));
  const linhasEstat = estat.dados
    ? Object.entries(estat.dados.nos).sort((a, b) => (visao === "falhas" ? b[1].erros - a[1].erros : b[1].media_ms - a[1].media_ms))
    : [];

  const comando = `${conexao.dados?.rastrear ?? "python atlas_rastro.py"} --projeto ${projeto.id} --modulo "nome do modulo" -- app.py`;
  const curl = `curl -X POST ${window.location.origin}/api/rastros -H "Content-Type: application/json" -d "{\\"projeto\\":${projeto.id},\\"modulo\\":\\"meu modulo\\",\\"nome\\":\\"teste\\",\\"passos\\":[{\\"no\\":\\"src/a.py#f\\",\\"titulo\\":\\"Passo 1\\",\\"duracao_ms\\":12,\\"status\\":\\"ok\\",\\"log\\":\\"ola\\"}]}"`;
  const comoEnviar = (
    <>
      <p><b>Python 3.12+:</b> o Atlas captura sozinho as funções do mapa (o módulo precisa estar mapeado):</p>
      <Copiar texto={comando} />
      <p>Outras linguagens: envie os passos por HTTP.</p>
      <Copiar texto={curl} />
    </>
  );

  return (
    <>
      <Titulo titulo="Execuções"
        explicacao="O que aconteceu de verdade quando o programa rodou: a ordem dos passos, o tempo de cada um e onde falhou.">
        <button onClick={() => { lista.recarregar(); mapa.recarregar(); estat.recarregar(); }}>Atualizar</button>
      </Titulo>
      <Aviso erro={lista.erro || detalhe.erro || erroLocal} />
      {lista.dados?.length === 0 && (
        <Vazio titulo="Nenhuma execução recebida">
          <p>Faça seu programa enviar os passos para o Atlas.</p>
          {comoEnviar}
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
            <details><summary>Como enviar do meu programa</summary>{comoEnviar}</details>
          </aside>
          <div className="diario-corpo">
            {falha && (
              <section className="painel falha" aria-label="Ponto de falha">
                <h2>Falhou em: {falha.titulo || falha.chave}</h2>
                <p>Local no código: <code>{onde(falha)}</code></p>
                {falha.log && <p><code>{falha.log}</code></p>}
                {ultimoBom && <p className="suave">Último passo que deu certo: {ultimoBom.titulo || ultimoBom.chave} (<code>{onde(ultimoBom)}</code>)</p>}
                <div className="acoes-falha">
                  <button onClick={() => { setVisao("execucao"); irPara(falha.ordem + 1); }}>Ir até a falha</button>
                  <button onClick={copiarRelato}>{copiado ? "Relato copiado" : "Copiar relato para o Claude"}</button>
                </div>
              </section>
            )}
            <div className="visoes">
              <div className="segmento" role="group" aria-label="O que mostrar no mapa">
                {VISOES.map(([v, nome]) => (
                  <button key={v} aria-pressed={visao === v} onClick={() => setVisao(v)}>{nome}</button>
                ))}
              </div>
              {visao !== "execucao" && estat.dados && (
                <small>Somando as últimas {estat.dados.execucoes} execuções deste módulo.</small>
              )}
            </div>
            {visao === "execucao" && !!passos.length && (
              <div className="reproducao">
                <button onClick={reproduzir}>{tocando ? "Pausar" : "Reproduzir"}</button>
                <input type="range" min={0} max={passos.length} value={pos} aria-label="Passo da reprodução"
                  onChange={(e) => irPara(Number(e.target.value))} />
                <small>{pos} de {passos.length}</small>
                <div className="segmento" role="group" aria-label="Velocidade">
                  {VELOCIDADES.map((v) => (
                    <button key={v} aria-pressed={vel === v} onClick={() => setVel(v)}>{v}x</button>
                  ))}
                </div>
              </div>
            )}
            {mapa.dados
              ? <Grafo key={atual.id} nos={mapa.dados.nos} ligacoes={mapa.dados.ligacoes}
                  aceso={visao === "execucao" ? aceso : undefined} marca={marca} escolhido={visao === "execucao" ? agora : undefined} />
              : <p className="suave">{mapa.erro || "Esta execução não aponta para um módulo mapeado."}</p>}

            {visao === "execucao" && (
              <section className="painel">
                <div className="filtros">
                  <h2>Passo a passo</h2>
                  <div className="segmento" role="group" aria-label="Filtrar passos">
                    {FILTROS.map(([f, nome]) => (
                      <button key={f} aria-pressed={filtro === f} onClick={() => setFiltro(f)}>{nome}</button>
                    ))}
                  </div>
                </div>
                <ol className="trilha">
                  {visiveis.map((p) => {
                    const inicio = (inicios[p.ordem] / total) * 100;
                    return (
                      <li key={p.ordem} className={[p.status, p.ordem === pos - 1 && "agora", p.ordem >= pos && "futuro"].filter(Boolean).join(" ")}
                        tabIndex={0} onClick={() => irPara(p.ordem + 1)}
                        onKeyDown={(e) => { if (e.key === "Enter") irPara(p.ordem + 1); }}>
                        <strong>{p.titulo || p.chave}</strong>
                        <i><b style={{ left: `${inicio}%`, width: `max(4px, ${(p.duracao_ms / total) * 100}%)` }} /></i>
                        <span>{numero(p.duracao_ms)} ms{p.status === "erro" ? ", falhou" : ""}</span>
                        {p.log && <code>{p.log}</code>}
                        {!!p.tokens_saida && <small>{numero(p.tokens_entrada)} tokens de entrada, {numero(p.tokens_saida)} de saída</small>}
                      </li>
                    );
                  })}
                </ol>
                {!visiveis.length && <p className="suave">Nenhum passo neste filtro.</p>}
              </section>
            )}

            {visao !== "execucao" && (
              <section className="painel">
                <Aviso erro={estat.erro} />
                {visao === "cobertura" && estat.dados && (
                  <>
                    <h2>Cobertura: {estat.dados.cobertura.executados} de {estat.dados.cobertura.total} nós já rodaram
                      {estat.dados.cobertura.total ? ` (${Math.round(100 * estat.dados.cobertura.executados / estat.dados.cobertura.total)}%)` : ""}</h2>
                    {estat.dados.nunca.length
                      ? <><p className="suave">Nunca apareceram em nenhuma execução recebida:</p>
                          <ul className="nunca">{estat.dados.nunca.map((id) => <li key={id}>{titulos.get(id) ?? id} <code>{id}</code></li>)}</ul></>
                      : <p className="suave">Todo nó do mapa já rodou pelo menos uma vez.</p>}
                  </>
                )}
                {visao !== "cobertura" && estat.dados && (
                  <>
                    <h2>{visao === "tempo" ? "Onde o tempo vai" : "Onde mais falha"}</h2>
                    <table className="estatisticas">
                      <thead><tr><th>Passo</th><th className="num">Chamadas</th><th className="num">Média</th>
                        <th className="num">p95</th><th className="num">Máx.</th><th className="num">Falhas</th></tr></thead>
                      <tbody>
                        {linhasEstat.map(([id, d]) => (
                          <tr key={id}><td>{titulos.get(id) ?? id}</td><td className="num">{d.chamadas}</td>
                            <td className="num">{numero(d.media_ms)} ms</td><td className="num">{numero(d.p95_ms)} ms</td>
                            <td className="num">{numero(d.max_ms)} ms</td><td className="num">{d.erros}</td></tr>
                        ))}
                      </tbody>
                    </table>
                    {!linhasEstat.length && <p className="suave">Ainda não há passos registrados neste módulo.</p>}
                  </>
                )}
              </section>
            )}
          </div>
        </div>
      )}
    </>
  );
}
