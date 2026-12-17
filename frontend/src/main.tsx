import "@fontsource-variable/jetbrains-mono";
import "@xyflow/react/dist/style.css";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./estilos.css";

createRoot(document.getElementById("raiz")!).render(<App />);
