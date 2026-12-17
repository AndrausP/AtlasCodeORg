import { useState } from "react";
import { numero, Projeto, q, quando, useBusca } from "../api";
import { Aviso, Titulo, Vazio } from "../enfeites";

type Soma = { entrada: number; saida: number; cache_lido: number; cache_gravado: number; respostas: number };
type Dia = Soma & { dia: string };
type Resumo = {
  total: Soma; dias: Dia[]; modelos: (Soma & { modelo: string })[];
  sessoes: (Soma & { sessao: string; fim: string; pasta: string; desenhou_mapa: boolean })[];
};
type Serie = { campo: "entrada" | "saida" | "cache_lido" | "cache_gravado"; nome: string; cor: string };

export function Tokens({ projeto }: { projeto?: Projeto }) {
  const [dias, setDias] = useState(14);
  const [soEste, setSoEste] = useState(false);
  const resumo = useBusca<Resumo>(`/tokens?${q({ dias, projeto: soEste && projeto ? projeto.id : 0 })}`);
  const d = resumo.dados;

  return (
    <>
      <Titulo titulo="Tokens"
        explicacao="O que o Claude Code consumiu neste computador. O Atlas lê só os números, nunca o texto das conversas.">
        <button onClick={resumo.recarregar}>Atualizar</button>
      </Titulo>
      <div className="filtros">
        <label>Período
          <select value={dias} onChange={(e) => setDias(Number(e.target.value))}>
            <option value={7}>Últimos 7 dias</option>
            <option value={14}>Últimos 14 dias</option>
            <option value={30}>Últimos 30 dias</option>
          </select>
        </label>
        <label>Origem
          <select value={soEste ? "este" : "todos"} onChange={(e) => setSoEste(e.target.value === "este")}>
            <option value="todos">Todos os projetos</option>
            {projeto && <option value="este">Só {projeto.nome}</option>}
          </select>
        </label>
      </div>
      <Aviso erro={resumo.erro} />
      {!d && !resumo.erro && <p className="suave">Lendo os registros do Claude Code…</p>}
      {d && !d.total.respostas && (
        <Vazio titulo="Nenhum consumo neste recorte"><p>Use o Claude Code na pasta do projeto ou amplie o período.</p></Vazio>
      )}
      {d && !!d.total.respostas && (
        <>
          <div className="marcos">
            {([["entrada", "Entrada nova", "o que você e as ferramentas enviaram"],
              ["saida", "Saída", "o que o modelo escreveu"],
              ["cache_lido", "Lido do cache", "contexto reaproveitado, mais barato"],
              ["cache_gravado", "Gravado no cache", "contexto guardado para reusar"]] as const).map(([k, nome, ajuda]) => (
              <div key={k} className="marco moldura">
                <span>{nome}</span><strong>{numero(d.total[k])}</strong><small>{ajuda}</small>
              </div>
            ))}
          </div>

          <Colunas titulo="Entrada e saída por dia" dias={d.dias}
            nota="A entrada nova costuma ser bem menor que a saída: é a faixa fina na base de cada coluna."
            series={[{ campo: "entrada", nome: "Entrada", cor: "#ededed" }, { campo: "saida", nome: "Saída", cor: "#8a8a8a" }]} />
          <Colunas titulo="Lido do cache por dia" dias={d.dias}
            series={[{ campo: "cache_lido", nome: "Lido do cache", cor: "#bdbdbd" }]} />

          <div className="duas">
            <section className="painel rolavel">
              <h2>Por modelo</h2>
              <table>
                <thead><tr><th>Modelo</th><th>Entrada</th><th>Saída</th><th>Cache lido</th></tr></thead>
                <tbody>{d.modelos.map((m) => (
                  <tr key={m.modelo}><td>{m.modelo}</td><td>{numero(m.entrada)}</td><td>{numero(m.saida)}</td><td>{numero(m.cache_lido)}</td></tr>
                ))}</tbody>
              </table>
            </section>
            <section className="painel rolavel">
              <h2>Sessões recentes</h2>
              <table>
                <thead><tr><th>Pasta</th><th>Última atividade</th><th>Entrada</th><th>Saída</th></tr></thead>
                <tbody>{d.sessoes.map((s) => (
                  <tr key={s.sessao}>
                    <td>{s.pasta}{s.desenhou_mapa && <span className="etiqueta latao">usou o Atlas</span>}</td>
                    <td>{quando(s.fim)}</td><td>{numero(s.entrada)}</td><td>{numero(s.saida)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </section>
          </div>
        </>
      )}
    </>
  );
}

const L = 900, A = 220, ESQ = 56, BASE = 190, TOPO = 12;

function teto(maximo: number) {
  const passo = 10 ** Math.floor(Math.log10(Math.max(1, maximo)));
  return Math.ceil(maximo / passo) * passo || 1;
}

function Colunas({ titulo, dias, series, nota }: { titulo: string; dias: Dia[]; series: Serie[]; nota?: string }) {
  const [sobre, setSobre] = useState<number | null>(null);
  const [tabela, setTabela] = useState(false);
  const maximo = teto(Math.max(...dias.map((d) => series.reduce((s, x) => s + d[x.campo], 0))));
  const vao = (L - ESQ) / dias.length;
  const largura = Math.min(30, vao * 0.66);
  const altura = (v: number) => (v / maximo) * (BASE - TOPO);
  const data = (iso: string) => `${iso.slice(8)}/${iso.slice(5, 7)}`;
  const d = sobre === null ? null : dias[sobre];

  return (
    <section className="painel grafico">
      <div className="grafico-topo">
        <h2>{titulo}</h2>
        {series.length > 1 && (
          <ul className="chaves">{series.map((s) => <li key={s.campo}><i style={{ background: s.cor }} />{s.nome}</li>)}</ul>
        )}
        <button onClick={() => setTabela(!tabela)}>{tabela ? "Ver gráfico" : "Ver tabela"}</button>
      </div>
      {nota && <p className="suave">{nota}</p>}
      {tabela ? (
        <table>
          <thead><tr><th>Dia</th>{series.map((s) => <th key={s.campo}>{s.nome}</th>)}</tr></thead>
          <tbody>{dias.map((x) => (
            <tr key={x.dia}><td>{data(x.dia)}</td>{series.map((s) => <td key={s.campo}>{x[s.campo].toLocaleString("pt-BR")}</td>)}</tr>
          ))}</tbody>
        </table>
      ) : (
        <div className="grafico-area">
          <svg viewBox={`0 0 ${L} ${A}`} role="img" aria-label={titulo}>
            {[0, 0.5, 1].map((f) => (
              <g key={f}>
                <line x1={ESQ} x2={L} y1={BASE - altura(maximo * f)} y2={BASE - altura(maximo * f)} className="grade" />
                <text x={ESQ - 8} y={BASE - altura(maximo * f) + 4} textAnchor="end">{numero(maximo * f)}</text>
              </g>
            ))}
            {dias.map((x, i) => {
              const cx = ESQ + vao * i + (vao - largura) / 2;
              let topo = BASE;
              const visiveis = series.filter((s) => x[s.campo] > 0);
              return (
                <g key={x.dia} onMouseEnter={() => setSobre(i)} onMouseLeave={() => setSobre(null)}>
                  <rect x={ESQ + vao * i} y={TOPO} width={vao} height={BASE - TOPO} className={sobre === i ? "alvo sobre" : "alvo"} />
                  {visiveis.map((s, j) => {
                    const h = Math.max(2, altura(x[s.campo]));
                    topo -= h;
                    const r = j === visiveis.length - 1 ? Math.min(4, h, largura / 2) : 0;
                    return (
                      <path key={s.campo} fill={s.cor} stroke="#0a0a0a" strokeWidth={j ? 2 : 0}
                        d={`M${cx} ${topo + h}V${topo + r}Q${cx} ${topo} ${cx + r} ${topo}H${cx + largura - r}Q${cx + largura} ${topo} ${cx + largura} ${topo + r}V${topo + h}Z`} />
                    );
                  })}
                  {(dias.length <= 14 || i % 3 === 0) && <text x={cx + largura / 2} y={BASE + 18} textAnchor="middle">{data(x.dia)}</text>}
                </g>
              );
            })}
          </svg>
          {d && (
            <div className="balao" style={{ left: `${((ESQ + vao * (sobre! + 0.5)) / L) * 100}%` }}>
              <b>{data(d.dia)}</b>
              {series.map((s) => <span key={s.campo}><i style={{ background: s.cor }} />{s.nome}: {d[s.campo].toLocaleString("pt-BR")}</span>)}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
