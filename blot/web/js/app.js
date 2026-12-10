// Punto de entrada: decide qué pantalla mostrar según la sesión y el estado del jugador.

import { accion, api, cerrarSesion, ErrorApi, token } from "./api.js";
import { pantallaEntrar } from "./pantallas/entrar.js";
import { pantallaFundar } from "./pantallas/fundar.js";
import { pantallaLlegada } from "./pantallas/bienvenida.js";
import { pantallaCierre } from "./pantallas/ranking.js";
import { Juego } from "./juego.js";
import { el, logo } from "./util.js";

const raiz = document.getElementById("app");
let catalogo = null;
let juego = null;

export async function arrancar() {
  juego?.detener();
  juego = null;
  if (!token()) return pantallaEntrar(raiz, arrancar);
  try {
    catalogo ??= await api("/catalogo");
    let estado = await api("/estado");
    const paso = estado.bienvenida?.paso;
    if (paso === "llegada") return pantallaLlegada(raiz, arrancar);
    if (!estado.jugador.nombre) return pantallaFundar(raiz, estado, catalogo, arrancar);
    if (paso === "organizacion") estado = { ...estado, ...(await accion("bienvenida_seguir")) };
    juego = new Juego(raiz, estado, catalogo, { alCerrar: cerrado });
  } catch (e) {
    if (e instanceof ErrorApi && e.estado === 401) {
      cerrarSesion();
      return pantallaEntrar(raiz, arrancar);
    }
    cerrado(e);
  }
}

/** Servidor cerrado, en mantenimiento, sin conexión o temporada terminada: se reintenta solo. */
function cerrado(e) {
  juego?.detener();
  juego = null;
  if (e instanceof ErrorApi && e.estado === 403 && /terminó/.test(e.message)) return pantallaCierre(raiz);
  const mensaje = e?.message || "no hay conexión con el servidor";
  raiz.replaceChildren(el("div", { class: "portada", style: { "--img": "url(/arte/ilus/lugares/llegada_puerto.webp)" } },
    el("div", { class: "caja" },
      el("div", { class: "logo-caja" }, logo(56)),
      el("p", { class: "ambiente" }, mensaje[0].toUpperCase() + mensaje.slice(1) + "."),
      el("p", { class: "suave" }, "Esta pantalla vuelve a probar sola cada minuto."),
      el("div", {}, el("button", { class: "primario", onclick: arrancar }, "Probar ahora")),
    )));
  clearTimeout(cerrado.t);
  cerrado.t = setTimeout(arrancar, 60_000);
}

arrancar();
