// Inventario: armas, herramientas y objetos, con lo que vale venderlos y mejorarlos.

import { ARMAS, IMPREVISTOS, articulo, imagenArticulo } from "../textos.js";
import { el, plata } from "../util.js";

const USO = {
  venda: "Cura en una pelea o salva al que muerde el perro.",
  bomba_humo: "Para escapar de una pelea o despistar al sereno.",
  adrenalina: "Da un golpe más fuerte en una pelea.",
  sobre: "Compra el silencio de un patrullero o de un testigo.",
  ganzua: "Abre portones y arranca camiones.",
  libreta: "Pistas de los imprevistos que ya viste.",
  taladro: "Hace falta para abrir un contenedor.",
  tableta: "Hace falta para entrar al depósito fiscal.",
};

export function pantallaInventario(juego) {
  const { jugador: j, inventario_info: info } = juego.estado;
  const cat = juego.catalogo;
  const items = Object.entries(j.inventario).filter(([, n]) => n > 0);
  const armas = items.filter(([a]) => a in ARMAS);
  const otros = items.filter(([a]) => !(a in ARMAS));

  const tarjeta = ([clave, cantidad]) => {
    const i = info[clave] ?? {};
    const esArma = clave in ARMAS;
    const enUso = cantidad - (i.libres ?? cantidad);
    const datos = [];
    if (esArma) {
      const a = cat.armas.catalogo[clave];
      datos.push(`Poder ${a.poder}`, a.silenciada ? "silenciada" : null, enUso ? `${enUso} en uso` : null);
    }
    const acciones = [];
    if (i.mejora) {
      const b = el("button", { class: "chico", disabled: j[cat.mercado.armero.moneda] < i.precio_mejora },
        `Mejorar a ${ARMAS[i.mejora].toLowerCase()}: ${plata(i.precio_mejora)}`);
      b.onclick = () => juego.hacer("mejorar_arma", { arma: clave }, `Ahora tenés ${ARMAS[i.mejora].toLowerCase()}.`);
      acciones.push(b);
    }
    if (i.reventa !== null && i.reventa !== undefined) {
      const b = el("button", { class: "chico", disabled: (i.libres ?? 0) < 1, title: (i.libres ?? 0) < 1 ? "Están todas en uso" : "" },
        `Vender: ${plata(i.reventa)} ${i.moneda_venta}`);
      b.onclick = () => confirm(`¿Vender ${articulo(clave).toLowerCase()} por ${plata(i.reventa)}?`)
        && juego.hacer("vender", { articulo: clave }, `Vendiste ${articulo(clave).toLowerCase()}.`);
      acciones.push(b);
    }
    return el("article", { class: "tarjeta articulo" },
      el("img", { src: imagenArticulo(clave), alt: "" }),
      el("div", {},
        el("h3", {}, articulo(clave), el("span", { class: "cantidad" }, "× " + cantidad)),
        el("div", { class: "suave" }, esArma ? datos.filter(Boolean).join(" · ") : (USO[clave] ?? "")),
        acciones.length ? el("div", { class: "pie" }, ...acciones) : null));
  };

  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, "Inventario")),
    el("h2", { class: "encabezado-seccion" }, "Armas"),
    el("p", { class: "suave", style: { marginTop: 0 } }, "Se reparten en Banda y entre los guardias de los negocios. Se venden a la mitad de lo que costaron."),
    el("div", { class: "grilla articulos" }, ...(armas.length ? armas.map(tarjeta) : [el("div", { class: "vacio" }, "Ninguna. El armero está en el Mercado.")])),
    el("h2", { class: "encabezado-seccion" }, "Herramientas y objetos"),
    el("div", { class: "grilla articulos" }, ...(otros.length ? otros.map(tarjeta) : [el("div", { class: "vacio" }, "Nada por ahora.")])),
    j.libreta?.length ? el("section", { class: "tarjeta", style: { marginTop: "18px" } }, el("h2", {}, "Libreta"),
      el("p", { class: "suave", style: { margin: 0 } }, "Tu banda ya vio: " + j.libreta.map((t) => (IMPREVISTOS[t] ?? t).toLowerCase()).join(", ") + ". Cuando vuelva a pasar, vas a saber qué objeto lo resuelve.")) : null);
  return { nodo };
}

