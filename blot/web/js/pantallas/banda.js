// Banda: el jefe, los secuaces con sus armas y los candidatos del día.

import { ARMAS, retrato } from "../textos.js";
import { el, hora, plata } from "../util.js";

export function pantallaBanda(juego) {
  const { jugador: j } = juego.estado;
  const cat = juego.catalogo;
  const lugares = juego.estado.lugares_secuaces;
  const ahora = juego.ahora();
  const ocupados = new Set(j.trabajos.filter((t) => t.inicio).flatMap((t) => t.miembros));

  const selectorArma = (miembro) => {
    const actual = j.equipo[String(miembro)] ?? null;
    const info = juego.estado.inventario_info;
    const opciones = Object.keys(ARMAS).filter((a) => a === actual || (info[a]?.libres ?? 0) > 0);
    const s = el("select", { class: "selector" }, el("option", { value: "" }, "Sin arma"),
      ...opciones.map((a) => el("option", { value: a, selected: a === actual }, `${ARMAS[a]} · poder ${cat.armas.catalogo[a].poder}`)));
    s.onchange = () => juego.hacer("equipar", { miembro, arma: s.value || null }, "Listo.");
    return s;
  };

  const ficha = ({ id, nombre, imagen, rol, herido }) => {
    let estado;
    if (herido) estado = el("span", { class: "chip alerta" }, `herido hasta ${hora(herido)}`);
    else if (ocupados.has(id)) estado = el("span", { class: "chip gris" }, "trabajando");
    else estado = el("span", { class: "chip" }, "libre");
    let curar = null;
    if (herido && id !== 0) {
      const precio = juego.estado.medico.secuaz;
      curar = el("div", { class: "pie" }, ...["sucio", "limpio"].map((moneda) => {
        const b = el("button", { class: "chico", disabled: j[moneda] < precio }, `Curar: ${plata(precio)} ${moneda}`);
        b.onclick = () => juego.hacer("curar_secuaz", { secuaz: id, moneda }, `${nombre} ya está bien.`);
        return b;
      }));
    }
    return el("article", { class: "tarjeta miembro" },
      el("img", { class: "retrato", src: imagen, alt: "" }),
      el("div", { class: "datos" },
        el("div", { class: "rol" }, rol), el("h3", {}, nombre), estado,
        el("label", { class: "suave" }, "Arma"), selectorArma(id), curar));
  };

  const herido = (s) => (s.herido_hasta && new Date(s.herido_hasta) > ahora ? s.herido_hasta : null);
  const miembros = [
    ficha({ id: 0, nombre: "El jefe", imagen: retrato(j.retrato) ?? "/arte/ilus/retratos_jugador/jugador_01.webp", rol: j.nombre }),
    ...j.secuaces.map((s) => ficha({ id: s.id, nombre: s.nombre || `Secuaz ${s.id}`, imagen: retrato(s.retrato) ?? "/arte/ilus/retratos_secuaces/secuaz_01.webp", rol: "Secuaz", herido: herido(s) })),
  ];
  for (let i = j.secuaces.length; i < lugares; i++) {
    miembros.push(el("article", { class: "tarjeta miembro vacio-lugar" }, el("div", { class: "datos" },
      el("div", { class: "rol" }, "Lugar libre"), el("p", { class: "suave" }, "Contratá a alguien de los candidatos de hoy."))));
  }

  // Candidatos
  const costo = cat.secuaces.costo_contratacion;
  const lleno = j.secuaces.length >= lugares;
  const candidatos = (j.candidatos ?? []).map((c, i) => {
    const b = el("button", { class: "primario chico", disabled: lleno || j.sucio < costo }, `Contratar por ${plata(costo)} sucio`);
    b.onclick = () => { b.disabled = true; juego.hacer("contratar", { candidato: i }, `${c.nombre} ${c.apellido} se suma a la banda.`); };
    return el("article", { class: "tarjeta candidato" },
      el("img", { src: retrato(c.retrato), alt: "" }),
      el("h3", {}, `${c.nombre} ${c.apellido}`),
      el("p", { class: "suave" }, `Poder ${cat.secuaces.poder_base}, más el arma que le des.`),
      b);
  });

  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, "Banda"), el("span", { class: "suave" }, `${j.secuaces.length} de ${lugares} secuaces · el cuartel define cuántos entran`)),
    el("div", { class: "grilla miembros" }, ...miembros),
    el("h2", { class: "encabezado-seccion" }, "Candidatos de hoy"),
    el("p", { class: "suave", style: { marginTop: 0 } },
      lleno ? "No hay lugar en el cuartel. Mejoralo en Negocios para sumar gente." : "Cada día llegan otros. Los que no contrates se van a la noche."),
    el("div", { class: "grilla candidatos" }, ...(candidatos.length ? candidatos : [el("div", { class: "vacio" }, "Hoy no vino nadie.")])));
  return { nodo };
}
