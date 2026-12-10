// Lo que es solo para la prueba: el botón «Reportar», el aviso de problemas conocidos y la encuesta.

import { api } from "./api.js";
import { avisar, capital, el } from "./util.js";

/** Botón fijo que abre un cuadro para contar qué pasó; manda también lo que se ve en pantalla. */
export function botonReportar(juego) {
  const texto = el("textarea", { rows: 5, maxLength: 2000, placeholder: "¿Qué pasó? ¿Qué esperabas que pasara?" });
  const enviar = el("button", { class: "primario" }, "Enviar");
  const cancelar = el("button", { type: "button" }, "Cancelar");
  const dialogo = el("dialog", { class: "dialogo" },
    el("form", { method: "dialog" },
      el("h2", {}, "Reportar"),
      el("p", { class: "suave" }, "Junto con tu comentario se guarda la pantalla en la que estás y el estado de tu organización, así lo podemos reproducir."),
      texto,
      el("div", { class: "pie" }, enviar, cancelar)));
  cancelar.onclick = () => dialogo.close();
  enviar.onclick = async (ev) => {
    ev.preventDefault();
    if (!texto.value.trim()) return texto.focus();
    enviar.disabled = true;
    try {
      await api("/reporte", { metodo: "POST", cuerpo: {
        texto: texto.value.trim(), pantalla: juego.ruta(),
        contexto: juego.contenido.innerText.slice(0, 4000),
      } });
      texto.value = "";
      dialogo.close();
      avisar("Gracias. Lo vamos a mirar.");
    } catch (e) {
      avisar(capital(e.message) + ".", true);
    } finally {
      enviar.disabled = false;
    }
  };
  const boton = el("button", { class: "reportar", title: "Contanos si algo anda mal o no se entiende" }, "Reportar");
  boton.onclick = () => { dialogo.showModal(); texto.focus(); };
  return [boton, dialogo];
}

const AVISO_VISTO = "blot.aviso_visto";

/** El aviso de problemas conocidos, si hay uno que este dispositivo todavía no cerró. */
export async function avisoConocido() {
  try {
    const a = await api("/aviso");
    if (!a.texto || localStorage.getItem(AVISO_VISTO) === a.version) return null;
    const cerrar = el("button", { class: "chico" }, "Entendido");
    const nodo = el("div", { class: "aviso-conocido" },
      el("strong", {}, "Problemas conocidos"), el("span", {}, a.texto), cerrar);
    cerrar.onclick = () => { localStorage.setItem(AVISO_VISTO, a.version); nodo.remove(); };
    return nodo;
  } catch {
    return null;  // el aviso nunca impide jugar
  }
}

const ENCUESTA_HECHA = "blot.encuesta_hecha";

/** La encuesta del cierre de temporada. */
export function encuesta() {
  if (localStorage.getItem(ENCUESTA_HECHA)) {
    return el("section", { class: "tarjeta" }, el("h2", {}, "Encuesta"), el("p", { class: "suave" }, "Ya la respondiste. Gracias."));
  }
  let puntaje = 0;
  const estrellas = el("div", { class: "puntaje" });
  const pintar = () => estrellas.replaceChildren(...[1, 2, 3, 4, 5].map((n) => {
    const b = el("button", { type: "button", class: n <= puntaje ? "primario" : "" }, n);
    b.onclick = () => { puntaje = n; pintar(); };
    return b;
  }));
  pintar();
  const gusto = el("textarea", { rows: 3, maxLength: 2000, placeholder: "Lo que más te gustó" });
  const cambiaria = el("textarea", { rows: 3, maxLength: 2000, placeholder: "Lo que cambiarías o te costó entender" });
  const volveria = el("select", { class: "selector" },
    el("option", { value: "" }, "—"), el("option", { value: "si" }, "Sí"), el("option", { value: "no" }, "No"));
  const error = el("p", { class: "error" });
  const enviar = el("button", { class: "primario" }, "Enviar la encuesta");
  const caja = el("section", { class: "tarjeta encuesta" },
    el("h2", {}, "Encuesta"),
    el("p", { class: "suave" }, "Dos minutos. Nos sirve para decidir qué cambiar antes de la próxima temporada."),
    el("label", {}, "¿Qué tal la prueba, del 1 al 5?"), estrellas,
    gusto, cambiaria,
    el("label", {}, "¿Jugarías otra temporada? ", volveria),
    error, enviar);
  enviar.onclick = async () => {
    if (!puntaje) { error.textContent = "Elegí un puntaje del 1 al 5."; return; }
    enviar.disabled = true;
    try {
      await api("/encuesta", { metodo: "POST", cuerpo: {
        puntaje, gusto: gusto.value.trim(), cambiaria: cambiaria.value.trim(),
        volveria: volveria.value ? volveria.value === "si" : null,
      } });
      localStorage.setItem(ENCUESTA_HECHA, "1");
      caja.replaceChildren(el("h2", {}, "Encuesta"), el("p", { class: "suave" }, "Gracias por responder."));
    } catch (e) {
      if (e.estado === 409) localStorage.setItem(ENCUESTA_HECHA, "1");
      error.textContent = capital(e.message) + ".";
      enviar.disabled = false;
    }
  };
  return caja;
}
