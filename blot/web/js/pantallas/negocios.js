// Negocios: la cadena depósito → punto de venta → lavadero, el cuartel y los guardias.

import { ARMAS, NEGOCIOS } from "../textos.js";
import { el, fmt, hora, plata } from "../util.js";

const TEXTO = {
  deposito: "Guarda la mercadería que llega al puerto. Produce cajas solo, sin que hagas nada.",
  punto_de_venta: "Vende las cajas del depósito y junta efectivo sucio en la caja. Hay que pasar a cobrar.",
  lavadero: "Convierte efectivo sucio en limpio, de a poco y cobrando una comisión. Lo limpio no se roba.",
};

export function pantallaNegocios(juego) {
  const { jugador: j } = juego.estado;
  const cat = juego.catalogo;
  const enCaja = Math.floor(j.punto_de_venta?.caja ?? 0) + Math.floor(j.lavadero?.caja ?? 0);
  const cobrar = el("button", { class: "primario", disabled: enCaja < 1 }, enCaja >= 1 ? `Cobrar ${plata(enCaja)}` : "Nada para cobrar");
  cobrar.onclick = () => { cobrar.disabled = true; juego.hacer("cobrar", {}, `Cobraste ${plata(enCaja)}.`); };

  const tarjetas = Object.keys(NEGOCIOS).map((tipo) => j[tipo] ? abierto(juego, tipo) : cerrado(juego, tipo));
  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, "Negocios"), el("span", { class: "espacio" }), cobrar),
    el("p", { class: "suave", style: { marginTop: "-6px" } },
      `Las cajas se venden a ${plata(cat.economia.precio_caja)}. Con ${cat.economia.horas_tope_almacen} horas sin cobrar, los negocios dejan de producir.`),
    el("div", { class: "grilla negocios" }, ...tarjetas, cuartel(juego)));
  return { nodo };
}

function costoMejora(cat, nivel) {
  return cat.mejoras.find((m) => m.nivel === nivel + 1);
}

function cerrado(juego, tipo) {
  const cat = juego.catalogo;
  const n = cat.negocios[tipo];
  const abrir = el("button", { class: "primario" }, `Abrir por ${plata(n.costo_apertura)} ${n.moneda_apertura}`);
  abrir.onclick = () => { abrir.disabled = true; juego.hacer("abrir", { tipo }, `Abriste el ${NEGOCIOS[tipo].nombre.toLowerCase()}.`); };
  return el("article", { class: "tarjeta negocio cerrado" },
    el("div", { class: "imagen", style: { "--img": `url(/arte/ilus/instalaciones/${NEGOCIOS[tipo].imagen}.webp)` } }),
    el("div", { class: "cuerpo-negocio" },
      el("h2", {}, NEGOCIOS[tipo].nombre, el("small", {}, "cerrado")),
      el("p", { class: "suave" }, TEXTO[tipo]),
      el("div", { class: "pie" }, abrir)));
}

function abierto(juego, tipo) {
  const { jugador: j, negocios_info: info } = juego.estado;
  const cat = juego.catalogo;
  const n = j[tipo];
  const i = info[tipo];
  const filas = [];
  if (tipo === "deposito") {
    filas.push(["Produce", `${fmt(i.por_hora)} cajas por hora`], ["Guardadas", `${fmt(n.stock)} cajas`]);
  } else if (tipo === "punto_de_venta") {
    filas.push(["Vende", `${fmt(i.por_hora)} cajas por hora (${plata(i.por_hora * cat.economia.precio_caja)})`],
      ["Cajas para vender", fmt(n.stock)], ["En la caja", plata(Math.floor(n.caja)) + " sucio"]);
  } else {
    filas.push(["Lava", `${plata(cat.negocios.lavadero.capacidad[n.nivel - 1])} por día`],
      ["Lavándose", plata(n.stock)], ["Comisión", `${Math.round(cat.economia.comision_lavado * 100)}%`],
      ["En la caja", plata(Math.floor(n.caja)) + " limpio"]);
  }
  if (tipo !== "deposito") {
    filas.push(["Bajo llave", plata(i.bajo_llave)], ["Expuesto a un golpe", plata(i.expuesto)]);
  }

  // Mejora
  const maximo = cat.mejoras.length + 1;
  const mejora = costoMejora(cat, n.nivel);
  const mejorar = el("button", { disabled: !mejora },
    mejora ? `Subir a nivel ${n.nivel + 1}: ${plata(mejora.dinero)} ${mejora.moneda} y ${mejora.energia} de energía` : "Nivel máximo");
  mejorar.onclick = () => { mejorar.disabled = true; juego.hacer("mejorar", { tipo }, `${NEGOCIOS[tipo].nombre} en nivel ${n.nivel + 1}.`); };
  const siguiente = i.por_hora_siguiente !== null && mejora
    ? el("div", { class: "detalle suave", style: { fontSize: "13px" } }, `En nivel ${n.nivel + 1}: ${tipo === "lavadero" ? plata(cat.negocios.lavadero.capacidad[n.nivel]) + " por día" : fmt(i.por_hora_siguiente) + " cajas por hora"}`)
    : null;

  // Lavar
  let lavar = null;
  if (tipo === "lavadero") {
    const tope = Math.min(j.sucio, juego.estado.carga_lavadero);
    const monto = el("input", { type: "number", class: "numero", min: 1, max: tope, step: 100, value: Math.max(0, Math.floor(tope)), style: { width: "110px" } });
    const boton = el("button", { class: "primario", disabled: tope < 1 }, "Cargar");
    boton.onclick = () => juego.hacer("lavar", { monto: Math.floor(Number(monto.value)) }, `Cargaste ${plata(Number(monto.value))} para lavar.`);
    lavar = el("div", { class: "fila" },
      el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, "Cargar efectivo sucio"),
        el("div", { class: "detalle" }, `Acepta hasta ${plata(juego.estado.carga_lavadero)} más. Tenés ${plata(j.sucio)} sucio.`)),
      monto, boton);
  }

  return el("article", { class: "tarjeta negocio" },
    el("div", { class: "imagen", style: { "--img": `url(/arte/ilus/instalaciones/${NEGOCIOS[tipo].imagen}.webp)` } },
      el("span", { class: "chip gris" }, `Nivel ${n.nivel} de ${maximo}`)),
    el("div", { class: "cuerpo-negocio" },
      el("h2", {}, NEGOCIOS[tipo].nombre),
      el("dl", { class: "clave-valor" }, ...filas.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])),
      lavar,
      tipo === "deposito" ? el("p", { class: "suave", style: { fontSize: "13px" } }, "Guarda mercadería, no plata: un golpe no se lleva nada de acá.") : guardia(juego, tipo),
      el("div", { class: "pie", style: { flexWrap: "wrap" } }, mejorar), siguiente));
}

function guardia(juego, tipo) {
  const { jugador: j } = juego.estado;
  const cat = juego.catalogo;
  const n = j[tipo];
  const ahora = juego.ahora();
  if (!n.guardia_hasta) {
    const poner = el("button", { class: "chico" }, `Contratar por ${plata(cat.guardia.costo_diario)} sucio al día`);
    poner.onclick = () => juego.hacer("poner_guardia", { tipo }, "El guardia ya está en la puerta.");
    return el("div", { class: "fila guardia" }, el("span", { class: "icono", style: { "--i": "url(/arte/grilla5/guardia.svg)", width: "26px", height: "26px" } }),
      el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, "Sin guardia"),
        el("div", { class: "detalle" }, "Cualquiera puede llevarse lo expuesto sin pelear.")), poner);
  }
  const herido = n.guardia_herido_hasta && new Date(n.guardia_herido_hasta) > ahora;
  const sacar = el("button", { class: "chico" }, "Despedir");
  sacar.onclick = () => confirm("¿Despedir al guardia? Lo ya pagado no se devuelve.") && juego.hacer("sacar_guardia", { tipo }, "El guardia se fue.");
  const usadas = {};
  for (const a of Object.values(j.equipo)) usadas[a] = (usadas[a] ?? 0) + 1;
  for (const t of ["deposito", "punto_de_venta", "lavadero"]) if (j[t]?.guardia_arma) usadas[j[t].guardia_arma] = (usadas[j[t].guardia_arma] ?? 0) + 1;
  const opciones = Object.keys(ARMAS).filter((a) => a === n.guardia_arma || (j.inventario[a] ?? 0) > (usadas[a] ?? 0));
  const arma = el("select", { class: "selector" }, el("option", { value: "" }, "Sin arma"),
    ...opciones.map((a) => el("option", { value: a, selected: a === n.guardia_arma }, `${ARMAS[a]} (poder ${cat.armas.catalogo[a].poder})`)));
  arma.onchange = () => juego.hacer("armar_guardia", { tipo, arma: arma.value || null }, "Listo.");
  return el("div", { class: "fila guardia" }, el("span", { class: "icono", style: { "--i": "url(/arte/grilla5/guardia.svg)", width: "26px", height: "26px", color: herido ? "var(--alerta)" : "var(--acento)" } }),
    el("div", { class: "cuerpo" },
      el("div", { class: "nombre" }, herido ? `Guardia herido hasta las ${hora(n.guardia_herido_hasta)}` : "Con guardia"),
      el("div", { class: "detalle" }, `Pago hasta ${new Date(n.guardia_hasta).toLocaleString("es-AR", { weekday: "short", hour: "2-digit", minute: "2-digit" })}. Se renueva solo si hay sucio.`)),
    arma, sacar);
}

function cuartel(juego) {
  const { jugador: j } = juego.estado;
  const c = juego.catalogo.cuartel;
  const nivel = j.cuartel;
  const costo = c.costo_mejora[nivel - 1];
  const mejorar = el("button", { disabled: costo === undefined },
    costo !== undefined ? `Subir a nivel ${nivel + 1}: ${plata(costo)} ${c.moneda_mejora} y ${c.energia_mejora[nivel - 1]} de energía` : "Nivel máximo");
  mejorar.onclick = () => { mejorar.disabled = true; juego.hacer("mejorar_cuartel", {}, `Cuartel en nivel ${nivel + 1}.`); };
  return el("article", { class: "tarjeta negocio" },
    el("div", { class: "imagen", style: { "--img": "url(/arte/ilus/instalaciones/cuartel.webp)" } }, el("span", { class: "chip gris" }, `Nivel ${nivel} de ${c.niveles}`)),
    el("div", { class: "cuerpo-negocio" },
      el("h2", {}, "Cuartel"),
      el("p", { class: "suave" }, "Donde vive la banda. Más grande, más gente y más trabajos en la cola."),
      el("dl", { class: "clave-valor" },
        el("dt", {}, "Secuaces"), el("dd", {}, `hasta ${c.lugares_secuaces[nivel - 1]}`),
        el("dt", {}, "Cola de trabajos"), el("dd", {}, `${c.lugares_cola[nivel - 1]} lugares`),
        costo !== undefined ? el("dt", {}, `En nivel ${nivel + 1}`) : null,
        costo !== undefined ? el("dd", {}, `${c.lugares_secuaces[nivel]} secuaces y ${c.lugares_cola[nivel]} en la cola`) : null),
      el("div", { class: "pie" }, mejorar)));
}
