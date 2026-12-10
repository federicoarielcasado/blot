// Utilidades de la interfaz: armar elementos, formatear plata y tiempos.

/** Crea un elemento: el("div", {class: "x", onclick}, hijo1, "texto", ...). */
export function el(tag, props = {}, ...hijos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k === "style" && typeof v === "object") {
      for (const [p, valor] of Object.entries(v)) {
        if (p.startsWith("--")) e.style.setProperty(p, valor);   // variables de CSS
        else e.style[p] = valor;
      }
    }
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k in e && typeof v !== "string") e[k] = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const h of hijos.flat()) {
    if (h === undefined || h === null || h === false) continue;
    e.append(h instanceof Node ? h : document.createTextNode(String(h)));
  }
  return e;
}

/** Un elemento desde HTML de confianza (SVG armado por nosotros). */
export function html(texto) {
  const t = document.createElement("template");
  t.innerHTML = texto.trim();
  return t.content.firstElementChild;
}

/** Ícono de las grillas, coloreado con el color del texto. */
export function icono(nombre, tam = 18) {
  return el("span", { class: "icono", style: { "--i": `url(/arte/${nombre}.svg)`, width: tam + "px", height: tam + "px" } });
}

const numero = new Intl.NumberFormat("es-AR", { maximumFractionDigits: 0 });
export const fmt = (n) => numero.format(Math.round(n ?? 0));
export const plata = (n) => "$" + fmt(n);

/** «45 min», «2 h 10 min», «menos de 1 min». */
export function duracion(ms) {
  const min = Math.max(0, Math.round(ms / 60000));
  if (min < 1) return "menos de 1 min";
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60), m = min % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

export function hora(fecha) {
  return new Date(fecha).toLocaleTimeString("es-AR", { hour: "2-digit", minute: "2-digit" });
}

export function fechaCorta(fecha) {
  return new Date(fecha).toLocaleString("es-AR", { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
}

/** Muestra un mensaje abajo a la derecha unos segundos. */
export function avisar(texto, error = false) {
  const a = document.getElementById("aviso");
  a.textContent = texto;
  a.className = error ? "error" : "";
  clearTimeout(avisar.t);
  avisar.t = setTimeout(() => a.classList.add("oculto"), error ? 6000 : 3500);
}

/** Primera letra en mayúscula (los mensajes del servidor vienen en minúscula). */
export const capital = (t) => (t ? t[0].toUpperCase() + t.slice(1) : t);

/** El logo: BLOT con la O reemplazada por la mancha. */
export function logo(tam = 34) {
  return el("span", { class: "logo", style: { fontSize: tam + "px" } }, "BL", el("img", { src: "/img/mancha.svg", alt: "O" }), "T");
}
