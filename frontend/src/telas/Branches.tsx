import { useState } from "react";
import { Branch, Diff, Ligacao, Modulo, No, q, quando, useBusca } from "../api";
import { Contexto } from "../App";
import { Aviso, Titulo, Vazio } from "../enfeites";
import { Grafo } from "../Grafo";

type Comparacao = {
  nos: No[]; ligacoes: Ligacao[];
  arquivos: { arquivo: string; mudanca: string; no_mapa: boolean }[];
};

const grupo = (b: Branch) => (b.remota ? "No servidor" : b.nome.includes("/") ? b.nome.split("/")[0] : "Principais");

export function Branches({ projeto }: Contexto) {
  const base = `/projetos/${projeto.id}`;
  const resumo = useBusca<{ base: string; branches: Branch[] }>(`${base}/branches`);
  const [de, setDe] = useState("");
  const [para, setPara] = useState("");
  const lista = resumo.dados?.branches ?? [];
  const origem = de || resumo.dados?.base || "";
  const maior = Math.max(1, ...lista.map((b) => Math.max(b.a_frente, b.atras)));

  if (!projeto.estado?.git) {
    return (
      <>
        <Titulo titulo="Branches" explicacao="Veja cada linha de trabalho separada e compare os caminhos." />
        <Vazio titulo="Este projeto não usa Git"><p>Sem Git não há branches para separar.</p></Vazio>
      </>
    );
  }

  const grupos = [...new Set(lista.map(grupo))];
  return (
    <>
      <Titulo titulo="Branches"
        explicacao={`Cada branch guarda os próprios mapas. A base é "${resumo.dados?.base ?? ""}". O Atlas só lê: nada é criado, trocado ou apagado.`}>
        <button onClick={resumo.recarregar}>Atualizar</button>
      </Titulo>
      <Aviso erro={resumo.erro} />

      <div className="frota">
        {grupos.map((g) => (
          <section key={g} className="painel">
            <h2>{g}</h2>
            {lista.filter((b) => grupo(b) === g).map((b) => (
              <div key={b.nome} className={`ramo ${para === b.nome ? "escolhido" : ""}`}>
                <div className="ramo-nome">
                  <strong>{b.nome}</strong>
                  {b.em_uso && <span className="etiqueta latao">em uso</span>}
                  {b.incorporada && <span className="etiqueta">já na base</span>}
                  <span className="etiqueta">{b.mapas ? `${b.mapas} mapa(s)` : "sem mapa próprio"}</span>
                </div>
                <p className="suave">{b.assunto}. {b.autor}, {quando(b.data)}.</p>
                <div className="distancia" title={`${b.atras} atrás e ${b.a_frente} à frente da base`}>
                  <span>{b.atras} atrás</span>
                  <i className="atras"><b style={{ width: `${(b.atras / maior) * 100}%` }} /></i>
                  <i className="frente"><b style={{ width: `${(b.a_frente / maior) * 100}%` }} /></i>
                  <span>{b.a_frente} à frente</span>
                </div>
                {b.nome !== origem && (
                  <button onClick={() => setPara(b.nome)}>Comparar com {origem}</button>
                )}
              </div>
            ))}
          </section>
        ))}
      </div>

      {para && para !== origem && (
        <Comparar base={base} de={origem} para={para} branches={lista} setDe={setDe} setPara={setPara} />
      )}
    </>
  );
}

type PropsComparar = {
  base: string; de: string; para: string; branches: Branch[];
  setDe: (b: string) => void; setPara: (b: string) => void;
};

const MARCAS: [Diff, string][] = [["novo", "+ Novo"], ["removido", "✕ Removido"], ["mudou", "≈ Mudou"], ["igual", "Igual"]];

function Comparar({ base, de, para, branches, setDe, setPara }: PropsComparar) {
  const modulos = useBusca<Modulo[]>(`${base}/modulos?${q({ branch: para })}`);
  const [escolha, setModulo] = useState("");
  const modulo = escolha || modulos.dados?.[0]?.modulo || "";
  const comp = useBusca<Comparacao>(modulo ? `${base}/comparar?${q({ modulo, de, para })}` : "");
  const opcoes = branches.map((b) => <option key={b.nome}>{b.nome}</option>);

  return (
    <section className="comparacao" ref={(e) => e?.scrollIntoView({ block: "nearest" })}>
      <h2>O que muda no caminho</h2>
      <div className="filtros">
        <label>De<select value={de} onChange={(e) => setDe(e.target.value)}>{opcoes}</select></label>
        <label>Para<select value={para} onChange={(e) => setPara(e.target.value)}>{opcoes}</select></label>
        <label>Módulo
          <select value={modulo} onChange={(e) => setModulo(e.target.value)}>
            {modulos.dados?.map((m) => <option key={m.modulo}>{m.modulo}</option>)}
          </select>
        </label>
      </div>
      <Aviso erro={comp.erro || modulos.erro} />
      {comp.dados && (
        <>
          <ul className="resumo-diff">
            {MARCAS.map(([d, nome]) => (
              <li key={d} className={`d-${d}`}>
                <b>{comp.dados!.nos.filter((n) => n.diff === d).length}</b> {nome}
              </li>
            ))}
          </ul>
          <p className="procedencia">Nas linhas: verde é caminho novo, vermelho pontilhado foi removido.</p>
          <div className="comparacao-corpo">
            <Grafo key={`${modulo}${de}${para}`} nos={comp.dados.nos.map((n) => ({ ...n, x: null, y: null }))}
              ligacoes={comp.dados.ligacoes} />
            <aside className="painel">
              <h3>Arquivos alterados</h3>
              <ul className="arquivos">
                {comp.dados.arquivos.map((f) => (
                  <li key={f.arquivo}>
                    <span className="caminho">{f.arquivo}</span>
                    <small>{f.mudanca}{f.no_mapa ? ", aparece no mapa" : ", fora deste mapa"}</small>
                  </li>
                ))}
              </ul>
              {!comp.dados.arquivos.length && <p className="suave">Nenhum arquivo difere.</p>}
            </aside>
          </div>
        </>
      )}
    </section>
  );
}
