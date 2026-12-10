// Mercado: cuatro puestos, y cada uno acepta un tipo de plata.

import { articulo, imagenArticulo } from "../textos.js";
import { el, fmt, plata } from "../util.js";

export function pantallaMercado(juego) {
  const { jugador: j } = juego.estado;
  const cat = juego.catalogo;
  const m = cat.mercado;

  const fila = (clave, precio, moneda, detalle) => {
    const tiene = j.inventario[clave] ?? 0;
    const b = el("button", { class: "chico", disabled: j[moneda] < precio }, `Comprar ${plata(precio)}`);
    b.onclick = () => juego.hacer("comprar", { articulo: clave }, `Compraste ${articulo(clave).toLowerCase()}.`);
    return el("div", { class: "fila" },
      el("img", { class: "miniatura cuadrada", src: imagenArticulo(clave), alt: "" }),
      el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, articulo(clave)),
        el("div", { class: "detalle" }, detalle, tiene ? ` · tenés ${tiene}` : "")),
      b);
  };

  const puesto = (imagen, titulo, moneda, texto, ...filas) => el("section", { class: "tarjeta puesto" },
    el("div", { class: "imagen", style: { "--img": `url(/arte/ilus/lugares/${imagen}.webp)` } }),
    el("div", { class: "cuerpo-negocio" },
      el("h2", {}, titulo, el("small", {}, `cobra en ${moneda}`)),
      el("p", { class: "suave" }, texto),
      ...filas));

  // Armero: armas de nivel 1; las mejoras se hacen desde el Inventario.
  const armas = Object.entries(cat.armas.catalogo).filter(([, a]) => !a.mejora_de)
    .map(([clave, a]) => fila(clave, a.precio, m.armero.moneda, `Poder ${a.poder}${a.linea === "blanca" ? " · blanca" : " · de fuego"}`));
  const armero = puesto("puesto_armero", "Armero", m.armero.moneda,
    "Armas de nivel 1. Las mejoras (silenciadores, miras) se encargan desde el Inventario.", ...armas);

  const herramientas = Object.entries(m.ferreteria.precios)
    .map(([clave, precio]) => fila(clave, precio, m.ferreteria.moneda, clave === "taladro" ? "Para abrir contenedores" : "Para el depósito fiscal"));
  const ferreteria = puesto("puesto_ferreteria", "Ferretería", m.ferreteria.moneda,
    "Herramientas para los trabajos grandes del puerto.", ...herramientas);

  const objetos = Object.entries(m.farmacia.precios)
    .map(([clave, precio]) => fila(clave, precio, m.farmacia.moneda, clave === "venda" ? "Cura en una pelea" : "Para escapar o despistar"));
  const farmacia = puesto("puesto_farmacia", "Farmacia", m.farmacia.moneda,
    "Lo que conviene tener a mano en una pelea o en un imprevisto.", ...objetos);

  // Médico
  const { salud } = juego.barras();
  const precioSalud = juego.estado.medico.salud;
  const lleno = salud >= juego.estado.salud_maxima - 0.5;
  const curar = ["sucio", "limpio"].map((moneda) => {
    const b = el("button", { class: "chico", disabled: lleno || j[moneda] < precioSalud }, `Pagar ${plata(precioSalud)} ${moneda}`);
    b.onclick = () => juego.hacer("curar", { moneda }, "Como nuevo.");
    return b;
  });
  const heridos = j.secuaces.filter((s) => s.herido_hasta && new Date(s.herido_hasta) > juego.ahora());
  const medico = puesto("puesto_medico", "Médico", "sucio o limpio",
    "No hace preguntas. El precio sube con tu nivel.",
    el("div", { class: "fila" },
      el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, "Curar al jefe"),
        el("div", { class: "detalle" }, lleno ? "Tu salud está completa." : `Salud ${fmt(Math.floor(salud))} de ${juego.estado.salud_maxima}: te deja al máximo.`)),
      ...curar),
    el("div", { class: "fila" },
      el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, "Curar a un secuaz"),
        el("div", { class: "detalle" }, heridos.length
          ? `${heridos.map((s) => s.nombre).join(", ")}: ${plata(juego.estado.medico.secuaz)} cada uno, desde Banda.`
          : `${plata(juego.estado.medico.secuaz)} cada uno. Ahora no hay heridos.`)),
      heridos.length ? el("a", { class: "boton chico", href: "#banda" }, "Ir a Banda") : null));

  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, "Mercado")),
    el("p", { class: "suave", style: { marginTop: "-6px" } },
      `Tenés ${plata(j.sucio)} sucio y ${plata(j.limpio)} limpio. El sucio se gasta en el armero; lo limpio, en la ferretería y la farmacia.`),
    el("div", { class: "grilla negocios" }, armero, ferreteria, farmacia, medico));
  return { nodo };
}

