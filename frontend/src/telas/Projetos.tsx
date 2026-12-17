import { FormEvent, useState } from "react";
import { api, Projeto, useBusca } from "../api";
import { Aviso, Copiar, Icone, Logo, Titulo } from "../enfeites";

type Props = { lista: Projeto[]; abrir: (id: number) => void; recarregar: () => void };

export function Projetos({ lista, abrir, recarregar }: Props) {
  const [caminho, setCaminho] = useState("");
  const [nome, setNome] = useState("");
  const [erro, setErro] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const [removendo, setRemovendo] = useState(0);
  const conexao = useBusca<{ mcp: string }>("/conexao");

  async function fazer(acao: () => Promise<unknown>) {
    setErro("");
    setOcupado(true);
    try {
      await acao();
      recarregar();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setOcupado(false);
    }
  }

  const registrar = (e: FormEvent) => {
    e.preventDefault();
    fazer(async () => {
      await api("/projetos", "POST", { caminho, nome });
      setCaminho("");
      setNome("");
    });
  };
  const exemplo = () => fazer(async () => abrir((await api<Projeto>("/exemplo", "POST", {})).id));
  const temExemplo = lista.some((p) => p.nome === "Loja de exemplo");

  return (
    <>
      <Titulo titulo="Seus projetos"
        explicacao="Cada projeto é um território. O Atlas só lê a pasta: não altera arquivo nem mexe no Git.">
        {!temExemplo && (
          <button className="principal" disabled={ocupado} onClick={exemplo}>
            {ocupado ? "Desenhando…" : "Criar projeto de exemplo"}
          </button>
        )}
      </Titulo>
      <Aviso erro={erro} />

      <div className="territorios">
        {lista.map((p) => (
          <article key={p.id} className="territorio moldura">
            <Logo tamanho={120} className="marca-dagua" />
            <h2>{p.nome}</h2>
            <p className="caminho">{p.caminho}</p>
            <dl>
              <div><dt>Módulos no mapa</dt><dd>{p.modulos}</dd></div>
              <div><dt>Branches mapeadas</dt><dd>{p.branches_mapeadas}</dd></div>
              <div><dt>Branch atual</dt><dd>{p.existe ? p.estado?.git ? p.estado.branch : "sem Git" : "pasta sumiu"}</dd></div>
            </dl>
            <div className="acoes">
              <button className="principal" onClick={() => abrir(p.id)}><Icone nome="mapa" /> Abrir o mapa</button>
              {removendo === p.id ? (
                <>
                  <button className="perigo" onClick={() => fazer(() => api(`/projetos/${p.id}`, "DELETE"))}>
                    Apagar mapas e cards
                  </button>
                  <button onClick={() => setRemovendo(0)}>Manter</button>
                </>
              ) : (
                <button onClick={() => setRemovendo(p.id)}>Remover do Atlas</button>
              )}
            </div>
          </article>
        ))}
      </div>

      <div className="duas">
        <form className="painel" onSubmit={registrar}>
          <h2>Registrar um projeto</h2>
          <label>Pasta do projeto
            <input required value={caminho} onChange={(e) => setCaminho(e.target.value)}
              placeholder="C:\Users\voce\projetos\minha-api" />
          </label>
          <label>Nome (opcional)
            <input value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Minha API" />
          </label>
          <button className="principal" disabled={ocupado}>Registrar projeto</button>
        </form>

        <section className="painel">
          <h2>Ligar o Claude Code</h2>
          <p>Quem desenha os mapas é o Claude Code, pela sua assinatura. Rode uma vez no terminal:</p>
          {conexao.dados && <Copiar texto={conexao.dados.mcp} />}
          <p>Depois abra o Claude Code na pasta do projeto e peça:</p>
          <Copiar texto="Use o Atlas para criar o fluxo do módulo de login e um card explicando cada nó." />
          <p className="nota">O Claude Code envia ao provedor o código que ele ler. Em projeto de trabalho, use só com autorização.</p>
        </section>
      </div>
    </>
  );
}
