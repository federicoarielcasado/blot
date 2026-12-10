// Ranking de la temporada y pantalla de cierre.

import { api } from "../api.js";
import { emblemaSvg } from "../emblema.js";
import { TRABAJOS } from "../textos.js";
import { capital, el, fmt, html, logo, plata } from "../util.js";
import { encuesta } from "../testers.js";

const TIPOS = {
  patrimonio: { titulo: "Patrimonio", texto: "Limpio, más lo invertido en negocios y equipo, más la mitad del sucio.", formato: (v) => plata(Math.round(v)) },
  poderio: { titulo: "Poderío", texto: "Peleas ganadas según la diferencia de nivel, defensas exitosas y golpes. Contra la IA, la mitad.", formato: (v) => fmt(Math.round(v * 10) / 10) },
};
const ESCALONES = ["", "bronce", "plata", "oro"];

let tipoElegido = "patrimonio";

export function pantallaRanking(juego) {
  const tabla = el("div", { class: "tarjeta" }, el("div", { class: "vacio" }, "Cargando…"));
  const podio = el("div", { class: "podio" });
  const botones = Object.entries(TIPOS).map(([tipo, t]) => {
    const b = el("button", { class: tipo === tipoElegido ? "primario" : "" }, t.titulo);
    b.onclick = () => { tipoElegido = tipo; juego.mostrar(); };
    return b;
  });
  const t = TIPOS[tipoElegido];
  api(`/ranking/${tipoElegido}`).then((r) => {
    podio.replaceChildren(...r.podio.map((f, i) => lugarPodio(f, i, t)));
    const yo = juego.estado.jugador.id;
    const filas = r.filas.map((f) => fila(f, t, f.id === yo));
    if (r.propia) filas.push(el("div", { class: "fila separador" }, "…"), fila(r.propia, t, true));
    tabla.replaceChildren(...(filas.length ? filas : [el("div", { class: "vacio" }, "Todavía no hay nadie.")]));
  }).catch((e) => tabla.replaceChildren(el("div", { class: "vacio" }, capital(e.message) + ".")));

  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, "Ranking"), el("div", { class: "pie" }, ...botones)),
    el("p", { class: "suave", style: { marginTop: "-6px" } }, t.texto,
      " Los rivales de la IA aparecen en la tabla, pero no ocupan el podio."),
    podio, tabla);
  return { nodo };
}

function fila(f, t, propia) {
  return el("div", { class: "fila ranking" + (propia ? " propia" : "") },
    el("span", { class: "posicion" }, f.posicion),
    html(emblemaSvg(f.emblema, 34)),
    el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, f.nombre || "Sin nombre",
      f.es_ia ? el("span", { class: "chip gris" }, "IA") : null)),
    el("span", { class: "valor num" }, t.formato(f.valor)));
}

function lugarPodio(f, i, t) {
  return el("article", { class: `tarjeta lugar-${i + 1}` },
    el("div", { class: "medalla" }, i + 1),
    html(emblemaSvg(f.emblema, 64)),
    el("h3", {}, f.nombre || "Sin nombre"),
    el("div", { class: "valor num" }, t.formato(f.valor)));
}

/** La temporada terminó: podios, el resumen propio y nada más para hacer. */
export async function pantallaCierre(raiz) {
  const caja = el("div", { class: "caja cierre" }, el("div", { class: "logo-caja" }, logo(56)),
    el("p", { class: "ambiente" }, "La temporada terminó. Cargando el cierre…"));
  raiz.replaceChildren(el("div", { class: "portada", style: { "--img": "url(/arte/ilus/lugares/cierre_temporada.webp)" } }, caja));
  try {
    const { podios, resumen: r } = await api("/cierre");
    const podioDe = (tipo) => el("section", { class: "tarjeta" }, el("h2", {}, TIPOS[tipo].titulo),
      ...(podios[tipo].length ? podios[tipo].map((f) => el("div", { class: "fila" },
        el("span", { class: "posicion" }, f.posicion), el("div", { class: "cuerpo nombre" }, f.nombre),
        el("span", { class: "num" }, TIPOS[tipo].formato(f.valor))))
        : [el("div", { class: "vacio" }, "Sin podio.")]));
    const maestrias = Object.entries(r.maestrias);
    caja.replaceChildren(
      el("div", { class: "logo-caja" }, logo(56)),
      el("h1", {}, "Cierre de temporada"),
      el("p", { class: "ambiente" }, "El puerto se vacía. Lo que hiciste queda en la tabla."),
      el("div", { class: "grilla dos-iguales" }, podioDe("patrimonio"), podioDe("poderio")),
      el("section", { class: "tarjeta" }, el("h2", {}, "Tu temporada"),
        el("dl", { class: "clave-valor" },
          el("dt", {}, "Patrimonio"), el("dd", {}, plata(Math.round(r.patrimonio))),
          el("dt", {}, "Poderío"), el("dd", {}, fmt(r.poderio)),
          el("dt", {}, "Nivel"), el("dd", {}, r.nivel),
          el("dt", {}, "Peleas ganadas"), el("dd", {}, r.peleas.gano ?? 0),
          el("dt", {}, "Peleas perdidas"), el("dd", {}, r.peleas.perdio ?? 0),
          el("dt", {}, "Maestrías"), el("dd", {}, maestrias.length
            ? maestrias.map(([n, e]) => `${(TRABAJOS[n] ?? n).toLowerCase()} (${ESCALONES[e]})`).join(", ")
            : "ninguna"))),
      encuesta(),
      el("p", { class: "suave" }, "La próxima temporada arranca de cero. Gracias por jugar la prueba."));
  } catch (e) {
    caja.append(el("p", { class: "suave" }, capital(e.message) + "."));
  }
}
