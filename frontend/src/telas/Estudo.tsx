import { useEffect, useState } from "react";
import { api, Card, Modulo, No, q, quando, useBusca } from "../api";
import { Contexto } from "../App";
import { Aviso, Copiar, Titulo, Vazio } from "../enfeites";
import { ArestaExtra, Grafo } from "../Grafo";

type Par = { de: string; para: string };
type Correcao = { certas: Par[]; erradas: Par[]; faltantes: Par[] };
type Tentativa = { quando: string; certas: number; erradas: number; faltantes: number };

export function Estudo({ projeto, branch }: Contexto) {
  const base = `/projetos/${projeto.id}`;
  const modulos = useBusca<Modulo[]>(`${base}/modulos?${q({ branch })}`);
  const [escolha, setModulo] = useState("");
  const [aba, setAba] = useState<"desenho" | "cards">("desenho");
  const modulo = modulos.dados?.find((m) => m.modulo === escolha)?.modulo ?? modulos.dados?.[0]?.modulo ?? "";

  return (
    <>
      <Titulo titulo="Estudo"
        explicacao="Desenhe o caminho de cabeça antes de ver a resposta. É assim que o mapa passa a ser seu.">
        <div className="abas" role="tablist">
          <button role="tab" aria-selected={aba === "desenho"} onClick={() => setAba("desenho")}>Desenhe antes de ver</button>
          <button role="tab" aria-selected={aba === "cards"} onClick={() => setAba("cards")}>Cards de revisão</button>
        </div>
      </Titulo>
      <Aviso erro={modulos.erro} />
      {!modulo ? (
        <Vazio titulo="Nada para estudar ainda"><p>Desenhe o primeiro mapa deste projeto.</p></Vazio>
      ) : (
        <>
          <div className="filtros">
            <label>Módulo
              <select value={modulo} onChange={(e) => setModulo(e.target.value)}>
                {modulos.dados!.map((m) => <option key={m.modulo}>{m.modulo}</option>)}
              </select>
            </label>
          </div>
          {aba === "desenho"
            ? <Desenho key={`${modulo}${branch}`} base={base} modulo={modulo} branch={branch} />
            : <Cards key={modulo} base={base} modulo={modulo} />}
        </>
      )}
    </>
  );
}

function Desenho({ base, modulo, branch }: { base: string; modulo: string; branch: string }) {
  const desafio = useBusca<{ nos: No[]; total_ligacoes: number }>(`${base}/desafio?${q({ modulo, branch })}`);
  const historico = useBusca<Tentativa[]>(`${base}/tentativas?${q({ modulo })}`);
  const [pares, setPares] = useState<Par[]>([]);
  const [correcao, setCorrecao] = useState<Correcao | null>(null);
  const [de, setDe] = useState("");
  const [para, setPara] = useState("");
  const [erro, setErro] = useState("");
  const nos = desafio.dados?.nos ?? [];
  const nome = (id: string) => nos.find((n) => n.id === id)?.titulo ?? id;

  const ligar = (a: string, b: string) => {
    if (correcao || !a || !b || a === b) return;
    setPares((p) => (p.some((x) => x.de === a && x.para === b) ? p : [...p, { de: a, para: b }]));
  };
  const desligar = (a: string, b: string) => !correcao && setPares((p) => p.filter((x) => x.de !== a || x.para !== b));

  async function conferir() {
    try {
      setCorrecao(await api<Correcao>(`${base}/desafio`, "POST", { modulo, branch, ligacoes: pares }));
      historico.recarregar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  const arestas: ArestaExtra[] = correcao
    ? [...correcao.certas.map((p) => ({ ...p, classe: "d-novo" })),
      ...correcao.erradas.map((p) => ({ ...p, classe: "d-removido" })),
      ...correcao.faltantes.map((p) => ({ ...p, classe: "d-mudou sem-prova" }))]
    : pares.map((p) => ({ ...p, classe: "sua" }));
  const total = correcao ? correcao.certas.length + correcao.faltantes.length : 0;

  return (
    <div className="exercicio">
      <Aviso erro={erro || desafio.erro} />
      <div>
        <p className="procedencia">
          Arraste da bolinha direita de um lugar até a esquerda do próximo. Clique em uma linha para apagá-la.
          Este módulo tem <b>{desafio.dados?.total_ligacoes ?? "…"}</b> ligações.
        </p>
        {!!nos.length && <Grafo desenho nos={nos} ligacoes={[]} arestas={arestas} onLigar={ligar} onDesligar={desligar} />}
      </div>

      <aside className="painel">
        {correcao ? (
          <>
            <h2>Você acertou {correcao.certas.length} de {total}</h2>
            <ul className="gabarito">
              {correcao.certas.map((p) => <li key={`c${p.de}${p.para}`} className="d-novo">✓ {nome(p.de)} chama {nome(p.para)}</li>)}
              {correcao.faltantes.map((p) => <li key={`f${p.de}${p.para}`} className="d-mudou">? Faltou: {nome(p.de)} chama {nome(p.para)}</li>)}
              {correcao.erradas.map((p) => <li key={`e${p.de}${p.para}`} className="d-removido">✕ Não existe: {nome(p.de)} chama {nome(p.para)}</li>)}
            </ul>
            <button className="principal" onClick={() => { setCorrecao(null); setPares([]); desafio.recarregar(); }}>
              Tentar de novo
            </button>
          </>
        ) : (
          <>
            <h2>Suas ligações: {pares.length}</h2>
            <label>Sai de
              <select value={de} onChange={(e) => setDe(e.target.value)}>
                <option value="">Escolha</option>
                {nos.map((n) => <option key={n.id} value={n.id}>{n.titulo}</option>)}
              </select>
            </label>
            <label>Chega em
              <select value={para} onChange={(e) => setPara(e.target.value)}>
                <option value="">Escolha</option>
                {nos.map((n) => <option key={n.id} value={n.id}>{n.titulo}</option>)}
              </select>
            </label>
            <button onClick={() => ligar(de, para)}>Ligar</button>
            <button className="principal" disabled={!pares.length} onClick={conferir}>Conferir meu desenho</button>
          </>
        )}
        <h3>Sua evolução</h3>
        {historico.dados?.length ? (
          <ul className="evolucao">
            {historico.dados.map((t) => {
              const acerto = Math.round((t.certas / Math.max(1, t.certas + t.faltantes + t.erradas)) * 100);
              return (
                <li key={t.quando}>
                  <span>{quando(t.quando)}</span><i><b style={{ width: `${acerto}%` }} /></i><span>{acerto}%</span>
                </li>
              );
            })}
          </ul>
        ) : <p className="suave">Ainda sem tentativas neste módulo.</p>}
      </aside>
    </div>
  );
}

function Cards({ base, modulo }: { base: string; modulo: string }) {
  const cards = useBusca<Card[]>(`${base}/cards?${q({ modulo, vencidos: "true" })}`);
  const [aberto, setAberto] = useState(false);
  const [erro, setErro] = useState("");
  const card = cards.dados?.[0];
  useEffect(() => setAberto(false), [card?.id, cards.dados]);

  async function responder(acertou: boolean) {
    try {
      await api(`/cards/${card!.id}/revisao`, "POST", { acertou });
      setAberto(false);
      cards.recarregar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  if (cards.dados && !card) {
    return (
      <Vazio titulo="Revisão em dia">
        <p>Nenhum card para hoje. Para criar novos, peça no Claude Code:</p>
        <Copiar texto={`Use o Atlas e crie cards de estudo sobre o módulo ${modulo}.`} />
      </Vazio>
    );
  }
  return (
    <div className="mesa">
      <Aviso erro={erro || cards.erro} />
      {card && (
        <article className="ficha moldura">
          <p className="suave">{card.alvo.split("#").pop()}</p>
          <h2>{card.pergunta}</h2>
          {aberto ? (
            <>
              <p className="resposta">{card.resposta}</p>
              <div className="acoes">
                <button className="principal" onClick={() => responder(true)}>Eu sabia</button>
                <button onClick={() => responder(false)}>Preciso rever</button>
              </div>
            </>
          ) : (
            <button className="principal" onClick={() => setAberto(true)}>Mostrar a resposta</button>
          )}
        </article>
      )}
      <p className="suave">{cards.dados?.length ?? 0} card(s) para hoje</p>
    </div>
  );
}
