import { useState } from "react";
import { api, Card, Mapa, Modulo, No, q, quando, useBusca } from "../api";
import { Contexto } from "../App";
import { Aviso, Copiar, Icone, NOMES_TIPO, Titulo, Vazio } from "../enfeites";
import { Grafo } from "../Grafo";

export function MapaTela({ projeto, branch }: Contexto) {
  const base = `/projetos/${projeto.id}`;
  const lista = useBusca<Modulo[]>(`${base}/modulos?${q({ branch })}`);
  const [escolhaModulo, setModulo] = useState("");
  const [escolhido, setEscolhido] = useState("");
  const modulo = lista.dados?.find((m) => m.modulo === escolhaModulo)?.modulo ?? lista.dados?.[0]?.modulo ?? "";
  const mapa = useBusca<Mapa>(modulo ? `${base}/fluxo?${q({ modulo, branch })}` : "");
  const no = mapa.dados?.nos.find((n) => n.id === escolhido);
  const atualizar = () => { lista.recarregar(); mapa.recarregar(); };

  return (
    <>
      <Titulo titulo="Mapa do fluxo"
        explicacao="Clique em um lugar do mapa para ver o código, as explicações e os caminhos que passam por ele.">
        <button onClick={atualizar}>Atualizar mapa</button>
      </Titulo>
      <Aviso erro={lista.erro || mapa.erro} />

      {lista.dados?.length === 0 ? (
        <Vazio titulo="Este projeto ainda não tem mapa">
          <p>Abra o Claude Code na pasta do projeto e peça o primeiro fluxo. Depois volte e atualize.</p>
          <Copiar texto={`Use o Atlas para criar o fluxo do módulo principal do projeto ${projeto.nome}.`} />
        </Vazio>
      ) : (
        <>
          <nav className="modulos" aria-label="Módulos">
            {lista.dados?.map((m) => (
              <button key={m.modulo} className="item" aria-pressed={m.modulo === modulo}
                onClick={() => { setModulo(m.modulo); setEscolhido(""); }}>
                <strong>{m.modulo}</strong>
                <small>{m.mudados ? `◐ ${m.mudados} desatualizado(s)` : `● ${m.nos} lugares em dia`}
                  {m.herdado ? ", herdado da base" : ""}</small>
              </button>
            ))}
          </nav>
          <Legenda />
          <div className={no ? "oficina aberta" : "oficina"}>
            <section className="centro">
              {mapa.dados && (
                <>
                  <p className="procedencia">
                    Desenhado na branch <b>{mapa.dados.branch_do_mapa}</b> em {quando(mapa.dados.criado_em)}
                    {mapa.dados.sujo ? ", com mudanças ainda sem commit" : ""}.
                    {mapa.dados.herdado ? ` A branch ${mapa.dados.branch} herda este mapa.` : ""}
                    {" "}Arraste o fundo para mover e use a roda para aproximar.
                  </p>
                  <Grafo key={`${modulo}-${branch}`} nome={`${projeto.nome}-${modulo}`} nos={mapa.dados.nos} ligacoes={mapa.dados.ligacoes}
                    escolhido={escolhido} onEscolher={setEscolhido}
                    onMover={(id, x, y) => api(`${base}/posicao`, "PUT", { modulo, branch, no: id, x, y })}
                    onReorganizar={() => api(`${base}/posicoes?${q({ modulo, branch })}`, "DELETE").then(mapa.recarregar)} />
                </>
              )}
            </section>

            {no && mapa.dados && (
              <aside className="detalhe painel">
                <button className="fechar" onClick={() => setEscolhido("")}>Fechar ficha</button>
                <Detalhe key={no.id} base={base} modulo={modulo} branch={branch} no={no} mapa={mapa.dados} ir={setEscolhido} />
              </aside>
            )}
          </div>
        </>
      )}
    </>
  );
}

function Legenda() {
  return (
    <div className="legenda">
      <ul aria-label="Legenda">
        <li><svg width="34" height="8"><path d="M0 4h34" className="l-cheia" /></svg> Ligação conferida no código</li>
        <li><svg width="34" height="8"><path d="M0 4h34" className="l-tracejada" /></svg> Sem prova, confira você</li>
        {Object.entries(NOMES_TIPO).map(([tipo, nome]) => (
          <li key={tipo}><span className={`pingo tipo-${tipo}`}><Icone nome={tipo} tamanho={15} /></span> {nome}</li>
        ))}
      </ul>
    </div>
  );
}

type PropsDetalhe = { base: string; modulo: string; branch: string; no: No; mapa: Mapa; ir: (id: string) => void };

function Detalhe({ base, modulo, branch, no, mapa, ir }: PropsDetalhe) {
  const codigo = useBusca<{ inicio: number; linhas: string[] }>(`${base}/trecho?${q({ modulo, branch, no: no.id })}`);
  const cards = useBusca<Card[]>(`${base}/cards?${q({ modulo, alvo: no.id })}`);
  const nome = (id: string) => mapa.nos.find((n) => n.id === id)?.titulo ?? id;
  const caminhos = mapa.ligacoes.filter((l) => l.de === no.id || l.para === no.id);

  return (
    <>
      <span className={`medalha grande tipo-${no.tipo}`}><Icone nome={no.tipo} tamanho={28} /></span>
      <h2>{no.titulo}</h2>
      <p className="suave">{NOMES_TIPO[no.tipo]}</p>
      {no.arquivo && <p className="caminho">{no.arquivo}:{no.linha}</p>}
      {no.estado === "mudou" && <p className="aviso ambar">O código mudou depois que o mapa foi desenhado.</p>}
      {no.estado === "sumiu" && <p className="aviso">Este trecho não existe mais nesta branch.</p>}

      {!!codigo.dados?.linhas.length && (
        <pre className="codigo">{codigo.dados.linhas.map((l, i) => (
          <span key={i}><i>{codigo.dados!.inicio + i}</i>{l || " "}{"\n"}</span>
        ))}</pre>
      )}

      <h3>Explicações</h3>
      {cards.dados?.map((c) => (
        <details key={c.id} className="explicacao">
          <summary>{c.pergunta}</summary>
          <p>{c.resposta}</p>
        </details>
      ))}
      {cards.dados?.length === 0 && (
        <Copiar texto={`Use o Atlas e crie um card explicando "${no.titulo}" (nó ${no.id}) no módulo ${modulo}.`} />
      )}

      <h3>Caminhos</h3>
      <ul className="caminhos">
        {caminhos.map((l) => {
          const saida = l.de === no.id;
          const outro = saida ? l.para : l.de;
          return (
            <li key={`${l.de}${l.para}${l.tipo}`}>
              <button onClick={() => ir(outro)}>{saida ? "Vai para " : "Vem de "}<b>{nome(outro)}</b></button>
              <small>{l.verificada ? `conferido em ${l.evidencia}` : "sem prova no código"}</small>
            </li>
          );
        })}
      </ul>
    </>
  );
}
