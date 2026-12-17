import { useEffect, useState } from "react";
import { Branch, Projeto, useBusca } from "./api";
import { Aviso, Icone, Rosa, Vazio } from "./enfeites";
import { Branches } from "./telas/Branches";
import { Estudo } from "./telas/Estudo";
import { Execucoes } from "./telas/Execucoes";
import { Laboratorio } from "./telas/Laboratorio";
import { MapaTela } from "./telas/Mapa";
import { Projetos } from "./telas/Projetos";
import { Tokens } from "./telas/Tokens";

const TELAS = [
  ["projetos", "Projetos"], ["mapa", "Mapa"], ["branches", "Branches"], ["estudo", "Estudo"],
  ["tokens", "Tokens"], ["execucoes", "Execuções"], ["lab", "Laboratório"],
] as const;

export type Contexto = { projeto: Projeto; branch: string };

const telaDoEndereco = () => window.location.hash.replace("#/", "") || "projetos";

export function App() {
  const [tela, setTela] = useState(telaDoEndereco);
  const [projetoId, setProjetoId] = useState(() => Number(localStorage.getItem("atlas.projeto") ?? 0));
  const [branchEscolhida, setBranch] = useState("");
  const projetos = useBusca<Projeto[]>("/projetos");

  useEffect(() => {
    const aoMudar = () => setTela(telaDoEndereco());
    window.addEventListener("hashchange", aoMudar);
    return () => window.removeEventListener("hashchange", aoMudar);
  }, []);

  const projeto = projetos.dados?.find((p) => p.id === projetoId) ?? projetos.dados?.[0];
  const branches = useBusca<{ branches: Branch[] }>(projeto?.estado?.git ? `/projetos/${projeto.id}/branches` : "");
  const branch = branchEscolhida || projeto?.estado?.branch || "";
  const abrir = (id: number, destino = "mapa") => {
    setProjetoId(id);
    setBranch("");
    localStorage.setItem("atlas.projeto", String(id));
    window.location.hash = `#/${destino}`;
  };

  const precisaDeProjeto = !["projetos", "tokens", "lab"].includes(tela);
  const ctx = projeto ? { projeto, branch } : null;

  return (
    <div className="casco">
      <nav className="lateral" aria-label="Telas">
        <a className="marca" href="#/projetos">
          <Rosa tamanho={52} />
          <span>Atlas</span>
        </a>
        {TELAS.map(([id, nome]) => (
          <a key={id} href={`#/${id}`} className="porta" aria-current={tela === id ? "page" : undefined}>
            <Icone nome={id} /> <span>{nome}</span>
          </a>
        ))}
        <p className="lema">O mapa do seu sistema</p>
      </nav>

      <div className="palco">
        <div className="barra">
          {projeto ? (
            <>
              <label>Projeto
                <select value={projeto.id} onChange={(e) => abrir(Number(e.target.value), tela)}>
                  {projetos.dados!.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
                </select>
              </label>
              {projeto.estado?.git && (
                <label>Vendo a branch
                  <select value={branch} onChange={(e) => setBranch(e.target.value)}>
                    {(branches.dados?.branches ?? []).map((b) => <option key={b.nome}>{b.nome}</option>)}
                  </select>
                </label>
              )}
              <span className="situacao">
                {projeto.estado?.git
                  ? <>No disco: <b>{projeto.estado.branch}</b>{projeto.estado.sujo ? ", com mudanças sem commit" : ""}</>
                  : "Projeto sem Git"}
              </span>
            </>
          ) : <span className="situacao">Nenhum projeto registrado ainda</span>}
        </div>

        <main key={`${tela}-${projeto?.id}`}>
          <Aviso erro={projetos.erro} />
          {precisaDeProjeto && projetos.dados && !ctx && (
            <Vazio titulo="Comece registrando um projeto">
              <p>Registre uma pasta ou crie o projeto de exemplo para conhecer o Atlas.</p>
              <a className="botao principal" href="#/projetos">Ir para Projetos</a>
            </Vazio>
          )}
          {tela === "projetos" && projetos.dados && (
            <Projetos lista={projetos.dados} abrir={abrir} recarregar={projetos.recarregar} />
          )}
          {tela === "mapa" && ctx && <MapaTela {...ctx} />}
          {tela === "branches" && ctx && <Branches {...ctx} />}
          {tela === "estudo" && ctx && <Estudo {...ctx} />}
          {tela === "execucoes" && ctx && <Execucoes {...ctx} />}
          {tela === "tokens" && <Tokens projeto={projeto} />}
          {tela === "lab" && <Laboratorio />}
        </main>
      </div>
    </div>
  );
}
