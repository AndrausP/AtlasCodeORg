import { useCallback, useState } from "react";

/** Como o organograma é desenhado. Fica salvo neste computador e vale para todos os mapas. */
export type Visual = {
  direcao: "TB" | "LR";
  linha: "curva" | "degrau" | "reta";
  espaco: "compacto" | "normal" | "amplo";
  detalhes: boolean;
  rotulos: boolean;
  grade: boolean;
  minimapa: boolean;
};

export const PADRAO: Visual = {
  direcao: "LR", linha: "curva", espaco: "normal", detalhes: true, rotulos: true, grade: true, minimapa: false,
};

const CHAVE = "atlas.visual";

function ler(): Visual {
  try {
    return { ...PADRAO, ...JSON.parse(localStorage.getItem(CHAVE) ?? "{}") };
  } catch {
    return PADRAO;
  }
}

export function useVisual() {
  const [visual, setVisual] = useState<Visual>(ler);
  const mudar = useCallback((novo: Partial<Visual>) => {
    setVisual((atual) => {
      const proximo = { ...atual, ...novo };
      localStorage.setItem(CHAVE, JSON.stringify(proximo));
      return proximo;
    });
  }, []);
  return [visual, mudar] as const;
}

type Opcao<T extends string> = readonly [T, string];

function Segmento<T extends string>({ nome, valor, opcoes, mudar }: {
  nome: string; valor: T; opcoes: readonly Opcao<T>[]; mudar: (v: T) => void;
}) {
  return (
    <div className="campo">
      <span>{nome}</span>
      <div className="segmento" role="group" aria-label={nome}>
        {opcoes.map(([v, rotulo]) => (
          <button key={v} aria-pressed={valor === v} onClick={() => mudar(v)}>{rotulo}</button>
        ))}
      </div>
    </div>
  );
}

const LIGA: readonly Opcao<"sim" | "nao">[] = [["sim", "Sim"], ["nao", "Não"]];

type Props = {
  visual: Visual;
  mudar: (novo: Partial<Visual>) => void;
  reorganizar?: () => void;
  fechar: () => void;
};

export function PainelVisual({ visual, mudar, reorganizar, fechar }: Props) {
  const sn = (b: boolean) => (b ? "sim" : "nao");
  return (
    <aside className="personalizar" aria-label="Personalizar o organograma">
      <header>
        <strong>Personalizar</strong>
        <button onClick={fechar} aria-label="Fechar">×</button>
      </header>
      <Segmento nome="Direção" valor={visual.direcao} mudar={(direcao) => mudar({ direcao })}
        opcoes={[["TB", "Vertical"], ["LR", "Horizontal"]]} />
      <Segmento nome="Linhas" valor={visual.linha} mudar={(linha) => mudar({ linha })}
        opcoes={[["curva", "Curva"], ["degrau", "Degrau"], ["reta", "Reta"]]} />
      <Segmento nome="Espaço" valor={visual.espaco} mudar={(espaco) => mudar({ espaco })}
        opcoes={[["compacto", "Compacto"], ["normal", "Normal"], ["amplo", "Amplo"]]} />
      <Segmento nome="Detalhes do bloco" valor={sn(visual.detalhes)} opcoes={LIGA}
        mudar={(v) => mudar({ detalhes: v === "sim" })} />
      <Segmento nome="Rótulos das linhas" valor={sn(visual.rotulos)} opcoes={LIGA}
        mudar={(v) => mudar({ rotulos: v === "sim" })} />
      <Segmento nome="Grade" valor={sn(visual.grade)} opcoes={LIGA}
        mudar={(v) => mudar({ grade: v === "sim" })} />
      <Segmento nome="Minimapa" valor={sn(visual.minimapa)} opcoes={LIGA}
        mudar={(v) => mudar({ minimapa: v === "sim" })} />
      <div className="rodape">
        {reorganizar && <button onClick={reorganizar}>Reorganizar</button>}
        <button onClick={() => { mudar(PADRAO); reorganizar?.(); }}>Padrão</button>
      </div>
      <p className="suave">Arraste os blocos para ajustar à mão. “Reorganizar” volta ao layout automático.</p>
    </aside>
  );
}
