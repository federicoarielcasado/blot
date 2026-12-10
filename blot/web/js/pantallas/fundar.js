// Fundar la organización: nombre, emblema (de listas cerradas) y la cara del jefe.

import { api } from "../api.js";
import { emblemaSvg } from "../emblema.js";
import { COLORES, MARCOS, SIMBOLOS, retrato } from "../textos.js";
import { capital, el, html, logo } from "../util.js";

export function pantallaFundar(raiz, estado, catalogo, listo) {
  const org = catalogo.organizacion;
  const [minimo, maximo] = org.largo_nombre;
  const elegido = {
    nombre: "",
    marco: org.marcos[0],
    color: org.colores[1] ?? org.colores[0],
    estilo: org.estilos[0],
    simbolo: org.simbolos[0],
    iniciales: "",
    usarIniciales: false,
    retrato: org.retratos_jugador[0],
  };

  const emblema = () => ({
    marco: elegido.marco, color: elegido.color, estilo: elegido.estilo,
    simbolo: elegido.usarIniciales ? null : elegido.simbolo,
    iniciales: elegido.usarIniciales ? elegido.iniciales.toUpperCase() : null,
  });

  const vista = el("div", { class: "emblema-grande" });
  const nombreVista = el("div", { class: "nombre-org" });
  const retratoVista = el("img", { width: 150, style: { borderRadius: "8px", filter: "grayscale(1)", border: "1px solid #ffffff22" } });
  const error = el("div", { class: "error" });
  const boton = el("button", { class: "primario", type: "submit" }, "Fundar la organización");

  function grupo(valores, render, clave) {
    const caja = el("div", { class: "opciones" });
    const pintar = () => {
      caja.replaceChildren(...valores.map((v) => {
        const b = render(v);
        b.classList.toggle("elegida", elegido[clave] === v && (clave !== "simbolo" || !elegido.usarIniciales));
        b.type = "button";
        b.onclick = () => { elegido[clave] = v; if (clave === "simbolo") elegido.usarIniciales = false; actualizar(); };
        return b;
      }));
    };
    grupos.push(pintar);
    return caja;
  }
  const grupos = [];

  const muestra = (cambio) => html(emblemaSvg({ ...emblema(), ...cambio, iniciales: null }, 44));
  const marcos = grupo(org.marcos, (m) => el("button", { class: "opcion" }, muestra({ marco: m, simbolo: elegido.usarIniciales ? "estrella" : elegido.simbolo }), MARCOS[m] ?? m), "marco");
  const simbolos = grupo(org.simbolos, (s) => el("button", { class: "opcion" }, muestra({ simbolo: s }), SIMBOLOS[s] ?? s), "simbolo");
  const estilos = grupo(org.estilos, (s) => el("button", { class: "opcion" }, muestra({ estilo: s, simbolo: elegido.usarIniciales ? "estrella" : elegido.simbolo }), s === "lleno" ? "Lleno" : "Contorno"), "estilo");
  const colores = grupo(org.colores, (c) => el("button", { class: "color", title: COLORES[c]?.nombre ?? c, style: { background: COLORES[c]?.hex ?? "#888" } }), "color");
  const retratos = el("div", { class: "retratos" });
  grupos.push(() => retratos.replaceChildren(...org.retratos_jugador.map((r) => {
    const b = el("button", { type: "button", class: elegido.retrato === r ? "elegida" : "", title: "Elegir esta cara" },
      el("img", { src: retrato(r), alt: "" }));
    b.onclick = () => { elegido.retrato = r; actualizar(); };
    return b;
  })));

  const [minIni, maxIni] = org.largo_iniciales;
  const iniciales = el("input", { type: "text", class: "iniciales-campo", maxlength: maxIni, placeholder: "LQ", autocomplete: "off" });
  iniciales.oninput = () => {
    elegido.iniciales = iniciales.value.replace(/[^a-zA-ZñÑ]/g, "").toUpperCase();
    iniciales.value = elegido.iniciales;
    elegido.usarIniciales = elegido.iniciales.length > 0;
    actualizar();
  };

  const nombre = el("input", { type: "text", maxlength: maximo, placeholder: "Los del Dique", autocomplete: "off", id: "nombre" });
  nombre.oninput = () => { elegido.nombre = nombre.value; actualizar(); };

  function actualizar() {
    for (const g of grupos) g();
    vista.replaceChildren(html(emblemaSvg(emblema(), 170)));
    nombreVista.textContent = elegido.nombre.trim() || "Tu organización";
    retratoVista.src = retrato(elegido.retrato);
    const largo = elegido.nombre.trim().length;
    const inicialesOk = !elegido.usarIniciales || elegido.iniciales.length >= minIni;
    boton.disabled = largo < minimo || !inicialesOk;
  }

  async function enviar(ev) {
    ev.preventDefault();
    boton.disabled = true;
    error.textContent = "";
    try {
      await api("/organizacion", { metodo: "POST", cuerpo: { nombre: elegido.nombre.trim(), emblema: emblema(), retrato: elegido.retrato } });
      listo();
    } catch (e) {
      error.textContent = capital(e.message) + ".";
      boton.disabled = false;
    }
  }

  const seccion = (titulo, ...hijos) => el("section", {}, el("h3", {}, titulo), ...hijos);
  raiz.replaceChildren(el("form", { class: "fundar", onsubmit: enviar },
    el("div", { style: { marginBottom: "26px" } }, logo(40)),
    el("h1", {}, "Fundá tu organización"),
    el("p", { class: "intro" }, "En el puerto nadie trabaja solo. Elegí un nombre y un emblema: es lo que van a ver tus rivales en el ranking y antes de atacarte."),
    el("div", { class: "pasos" },
      el("div", {},
        seccion("Nombre", nombre, el("div", { class: "suave", style: { fontSize: "13px", marginTop: "6px" } },
          `De ${minimo} a ${maximo} letras. Por ejemplo: Los Medina, Los del Dique, La Usina. No puede repetirse.`)),
        seccion("Marco", marcos),
        seccion("Símbolo", simbolos, el("div", { style: { display: "flex", alignItems: "center", gap: "12px", marginTop: "10px" } },
          el("span", { class: "suave" }, "o iniciales:"), iniciales,
          el("span", { class: "suave", style: { fontSize: "13px" } }, `${minIni} o ${maxIni} letras, en lugar del símbolo`))),
        seccion("Color", colores),
        seccion("Estilo", estilos),
        seccion("La cara del jefe", retratos),
      ),
      el("aside", { class: "vista-previa tarjeta" },
        el("h3", {}, "Así te van a ver"),
        vista, nombreVista, retratoVista,
        error, boton,
        el("div", { class: "suave", style: { fontSize: "13px" } }, `Podés cambiar el nombre o el emblema ${org.cambios_gratis === 1 ? "una vez" : org.cambios_gratis + " veces"} por temporada.`),
      ),
    ),
  ));
  actualizar();
  nombre.focus();
}
