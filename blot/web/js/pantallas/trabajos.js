// Trabajos: imprevistos que esperan respuesta, la cola y el tablero para elegir el próximo.

import { IMPREVISTOS, OBJETOS, TRABAJOS } from "../textos.js";
import { duracion, el, fmt, hora, plata } from "../util.js";

const ESCALONES = ["sin maestría", "bronce", "plata", "oro"];

export function pantallaTrabajos(juego) {
  const { jugador: j } = juego.estado;
  const cat = juego.catalogo;
  const relojes = [];

  // --- Imprevistos pendientes
  const imprevistos = juego.estado.imprevistos.map((imp) => tarjetaImprevisto(juego, imp, relojes));

  // --- En marcha y en la cola
  const enCurso = j.trabajos.filter((t) => t.inicio);
  const enCola = j.trabajos.filter((t) => !t.inicio);
  const nombreMiembro = (id) => (id === 0 ? "el jefe" : j.secuaces.find((s) => s.id === id)?.nombre || `secuaz ${id}`);

  const filaCurso = (tr) => {
    const derecha = el("div", { class: "derecha" });
    const barra = el("div");
    relojes.push(() => {
      const ini = new Date(tr.inicio).getTime(), fin = new Date(tr.fin).getTime(), ahora = juego.ahora();
      barra.style.width = Math.min(100, (100 * (ahora - ini)) / Math.max(1, fin - ini)) + "%";
      derecha.replaceChildren(el("strong", {}, fin > ahora ? duracion(fin - ahora) : "listo"), fin > ahora ? `termina ${hora(tr.fin)}` : "volviendo");
    });
    const resueltos = tr.resueltos.map((r) => `${IMPREVISTOS[r.tipo] ?? r.tipo}: ${OPCION[r.opcion]}, ${r.salio_bien ? "salió bien" : "salió mal"}`);
    const abortar = el("button", { class: "chico", title: "La banda vuelve y la energía no se devuelve" }, "Abortar");
    abortar.onclick = () => confirm(`¿Abortar «${TRABAJOS[tr.nombre]}»? La banda vuelve y la energía no se devuelve.`)
      && juego.hacer("abortar", { trabajo_id: tr.id }, "La banda está volviendo.");
    return el("div", { class: "fila" },
      el("img", { class: "miniatura", src: `/arte/ilus/trabajos/${tr.nombre}.webp`, alt: "" }),
      el("div", { class: "cuerpo" },
        el("div", { class: "nombre" }, TRABAJOS[tr.nombre] ?? tr.nombre),
        el("div", { class: "detalle" }, "Van ", tr.miembros.map(nombreMiembro).join(", ")),
        resueltos.length ? el("div", { class: "detalle" }, resueltos.join(" · ")) : null,
        el("div", { class: "progreso" }, barra)),
      derecha, abortar);
  };
  const filaCola = (tr, i) => {
    const sacar = el("button", { class: "chico" }, "Sacar");
    sacar.onclick = () => juego.hacer("abortar", { trabajo_id: tr.id }, "Lo sacaste de la cola.");
    const f = juego.estado.trabajos_info.find((x) => x.nombre === tr.nombre);
    return el("div", { class: "fila" },
      el("img", { class: "miniatura", src: `/arte/ilus/trabajos/${tr.nombre}.webp`, alt: "", style: { opacity: ".6" } }),
      el("div", { class: "cuerpo" },
        el("div", { class: "nombre" }, `${i + 1}. ${TRABAJOS[tr.nombre] ?? tr.nombre}`),
        el("div", { class: "detalle" }, `Espera su turno: necesita ${f?.energia ?? "?"} de energía y ${f?.miembros === 1 ? "al jefe libre" : `${f?.miembros} miembros libres`}`)),
      sacar);
  };
  const marcha = el("section", { class: "tarjeta" },
    el("h2", {}, "En marcha", el("small", {}, `${enCola.length} de ${juego.estado.lugares_cola} lugares en la cola`)),
    ...(enCurso.length ? enCurso.map(filaCurso) : [el("div", { class: "vacio" }, "Nadie está trabajando ahora.")]),
    ...enCola.map(filaCola),
    el("p", { class: "suave", style: { fontSize: "13px", marginBottom: 0 } },
      "La cola arranca sola, en orden, apenas hay energía y gente libre. Los trabajos terminados se cobran solos."));

  // --- Tablero
  const colaLlena = enCola.length >= juego.estado.lugares_cola;
  const tablero = el("div", { class: "grilla tablero" }, ...juego.estado.trabajos_info.map((f) => tarjetaTrabajo(juego, f, colaLlena)));

  // --- Columna derecha
  const { energia } = juego.barras();
  const reserva = el("input", { type: "number", min: 0, max: juego.estado.energia_maxima, step: 1, value: j.reserva_energia, class: "numero" });
  const guardar = el("button", { class: "chico" }, "Guardar");
  guardar.onclick = () => juego.hacer("reserva_energia", { reserva: Number(reserva.value) || 0 }, "Reserva guardada.");
  const ajustes = el("section", { class: "tarjeta" }, el("h2", {}, "Energía"),
    el("div", { class: "dato-grande" }, `${fmt(Math.floor(energia))} / ${fmt(juego.estado.energia_maxima)}`),
    el("p", { class: "suave", style: { fontSize: "13px" } },
      `Se recarga toda en ${cat.energia.horas_llenado} horas, también con el servidor cerrado.`),
    el("div", { class: "fila" }, el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, "Reserva de energía"),
      el("div", { class: "detalle" }, "La cola no arranca un trabajo que te deje por debajo de esto. Sirve para guardar energía para pelear.")),
    reserva, guardar));

  const libres = [0, ...j.secuaces.map((s) => s.id)];
  const ocupados = new Set(enCurso.flatMap((t) => t.miembros));
  const banda = el("section", { class: "tarjeta" }, el("h2", {}, "Banda"),
    ...libres.map((id) => {
      const s = j.secuaces.find((x) => x.id === id);
      const herido = s?.herido_hasta && new Date(s.herido_hasta) > juego.ahora();
      return el("div", { class: "fila" }, el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, id === 0 ? "El jefe" : s.nombre || `Secuaz ${id}`)),
        el("span", { class: "chip " + (herido ? "alerta" : ocupados.has(id) ? "gris" : "") }, herido ? `herido hasta ${hora(s.herido_hasta)}` : ocupados.has(id) ? "trabajando" : "libre"));
    }));

  const usables = ["sobre", "ganzua", "bomba_humo", "venda"];
  const objetos = el("section", { class: "tarjeta" }, el("h2", {}, "Objetos para imprevistos"),
    ...usables.map((o) => el("div", { class: "fila" },
      el("img", { src: `/arte/ilus/objetos/${o === "bomba_humo" ? "humo" : o}.webp`, alt: "", style: { width: "34px", height: "34px", borderRadius: "4px" } }),
      el("div", { class: "cuerpo" }, OBJETOS[o]), el("strong", { class: "num" }, "× " + (j.inventario[o] ?? 0)))),
    el("p", { class: "suave", style: { fontSize: "13px", marginBottom: 0 } },
      "Si tenés el objeto justo, aparece una tercera opción mejor que las otras dos. Cada imprevisto que tu banda ve queda anotado en la libreta."));

  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, "Trabajos")),
    el("div", { class: "grilla dos-columnas" },
      el("div", { class: "grilla" }, ...imprevistos, marcha,
        el("h2", { class: "encabezado-seccion" }, "Elegir un trabajo"), tablero),
      el("div", { class: "grilla" }, ajustes, banda, objetos)));
  const latir = () => relojes.forEach((f) => f());
  latir();
  return { nodo, latir };
}

const OPCION = { arriesgada: "arriesgó", segura: "fue a lo seguro", objeto: "usó un objeto" };

function tarjetaTrabajo(juego, f, colaLlena) {
  const pct = (x) => `${Math.round(x * 100)}%`;
  const dur = f.minutos[0] === f.minutos[1] ? `${f.minutos[0]} min` : f.minutos[1] >= 120
    ? `${(f.minutos[0] / 60).toFixed(1).replace(".0", "")}–${(f.minutos[1] / 60).toFixed(1).replace(".0", "")} h`
    : `${f.minutos[0]}–${f.minutos[1]} min`;
  const [imin, imax] = f.imprevistos;
  const objetos = f.objetos.filter(([, chance]) => chance > 0);
  const boton = el("button", { class: "primario chico", disabled: Boolean(f.motivo) || colaLlena }, "Encolar");
  boton.onclick = async () => { boton.disabled = true; await juego.hacer("encolar", { trabajo: f.nombre }, `«${TRABAJOS[f.nombre]}» a la cola.`); };
  const bloqueado = f.motivo?.startsWith("se desbloquea");
  return el("article", { class: "tarjeta trabajo" + (bloqueado ? " bloqueado" : "") },
    el("div", { class: "imagen", style: { "--img": `url(/arte/ilus/trabajos/${f.nombre}.webp)` } },
      el("span", { class: "chip gris" }, `Nivel ${f.nivel}`),
      f.contextual ? el("span", { class: "chip", title: `Después de hacerlo, vuelve a estar en ${f.espera_horas} h` }, "del puerto") : null),
    el("h3", {}, TRABAJOS[f.nombre] ?? f.nombre),
    el("dl", { class: "clave-valor" },
      el("dt", {}, "Energía"), el("dd", {}, f.energia),
      el("dt", {}, "Duración"), el("dd", {}, dur),
      el("dt", {}, "Botín"), el("dd", {}, `${plata(f.botin[0])}–${fmt(f.botin[1])}`),
      el("dt", {}, "Éxito"), el("dd", {}, pct(f.exito)),
      el("dt", {}, "Van"), el("dd", {}, f.miembros === 1 ? "1 (el jefe alcanza)" : `${f.miembros} de la banda`),
      el("dt", {}, "Imprevistos"), el("dd", {}, imax === 0 ? "ninguno" : imin === imax ? imin : `${imin} o ${imax}`),
      objetos.length ? el("dt", {}, "Puede dar") : null,
      objetos.length ? el("dd", {}, objetos.map(([o, c]) => `${OBJETOS[o] ?? o} ${pct(c)}`).join(", ")) : null),
    el("div", { class: "maestria" },
      el("span", { class: "chip " + (f.escalon ? "" : "gris") }, ESCALONES[f.escalon]),
      el("span", { class: "suave" }, f.siguiente_escalon === null ? `${f.veces} veces · maestría completa` : `${f.veces} de ${f.siguiente_escalon} para ${ESCALONES[f.escalon + 1]}`)),
    el("div", { class: "pie" }, boton,
      f.motivo ? el("span", { class: "suave", style: { fontSize: "13px" } }, motivo(f.motivo)) : colaLlena ? el("span", { class: "suave", style: { fontSize: "13px" } }, "La cola está llena") : null));
}

function motivo(m) {
  if (m.startsWith("hace falta: ")) return "Hace falta " + ({ arma_de_fuego: "un arma de fuego", taladro: "un taladro", tableta: "una tableta" }[m.slice(12)] ?? m.slice(12));
  return m[0].toUpperCase() + m.slice(1);
}

/** Un efecto del catálogo en palabras: {tiempo: -0.2} → «terminan 20% antes». */
export function efecto(e) {
  const partes = [];
  if (e.tiempo) partes.push(e.tiempo < 0 ? `terminan ${Math.round(-e.tiempo * 100)}% antes` : `el trabajo tarda ${Math.round(e.tiempo * 100)}% más`);
  if (e.botin) partes.push(`${e.botin > 0 ? "+" : "−"}${Math.round(Math.abs(e.botin) * 100)}% de botín`);
  if (e.herido) partes.push("alguien vuelve herido");
  if (e.cancela) partes.push("el trabajo se cae y la energía no vuelve");
  if (e.cura) partes.push("nadie vuelve herido");
  return partes.length ? partes.join(", ") : "sin consecuencias";
}

const AYUDA_VISTA = "blot.ayuda_imprevisto";

function tarjetaImprevisto(juego, imp, relojes) {
  const { jugador: j } = juego.estado;
  const tr = j.trabajos.find((x) => x.id === imp.trabajo_id);
  const datos = juego.catalogo.imprevistos.tipos[imp.tipo];
  const vence = el("span", { class: "suave", style: { fontSize: "13px" } });
  relojes.push(() => { vence.textContent = `Respondé en ${duracion(new Date(imp.vence) - juego.ahora())} · si no, se aplica la opción segura`; });
  const responder = (opcion) => {
    localStorage.setItem(AYUDA_VISTA, "1");
    return juego.hacer("responder", { trabajo_id: imp.trabajo_id, opcion }, "Ya saben qué hacer.");
  };
  // El primer imprevisto llega con una ayuda, esa única vez.
  const ayuda = localStorage.getItem(AYUDA_VISTA) ? null : el("div", { class: "ayuda" },
    el("strong", {}, "Tu primer imprevisto. "),
    "En medio del trabajo pasó algo y la banda espera que decidas. La arriesgada puede salir mejor o peor; la segura cuesta un poco y no falla. ",
    "Con el objeto justo aparece una tercera salida, mejor que las dos. Si no respondés a tiempo, se aplica la segura.");
  const opcion = (clave, rotulo, titulo, texto, extra) => {
    const b = el("button", { class: "opcion-imprevisto " + clave }, el("small", {}, rotulo), el("strong", {}, titulo), el("span", {}, texto), extra);
    b.onclick = () => { b.disabled = true; responder(clave); };
    return b;
  };
  const conoce = !imp.objeto_bloqueado;
  const tiene = imp.opciones.includes("objeto");
  const objeto = datos.objeto;
  const opciones = [
    opcion("arriesgada", "Arriesgada", "Seguir adelante", `${Math.round(datos.riesgo * 100)}% de que salga bien: ${efecto(datos.bien)}. Si sale mal: ${efecto(datos.mal)}.`),
    opcion("segura", "Segura", "No arriesgar", efecto(datos.segura) + "."),
  ];
  if (tiene) {
    opciones.push(opcion("objeto", "Con objeto", `Usar ${OBJETOS[objeto]?.toLowerCase() ?? objeto}`,
      `Gasta 1 (tenés ${j.inventario[objeto] ?? 0}): ${efecto(datos.con_objeto)}.`, el("em", { class: "chip" }, "Mejor opción")));
  } else {
    opciones.push(el("div", { class: "opcion-imprevisto bloqueada" }, el("small", {}, "Con objeto"),
      el("strong", {}, conoce ? `Hace falta ${OBJETOS[objeto]?.toLowerCase() ?? objeto}` : "Hay otra salida"),
      el("span", {}, conoce ? "No tenés. Se consigue en el mercado o como botín." : "Pero no sabés cuál. La próxima vez, tu banda va a saberlo.")));
  }
  return el("section", { class: "tarjeta alerta" },
    el("h2", {}, `Imprevisto · ${IMPREVISTOS[imp.tipo] ?? imp.tipo}`, el("span", { class: "espacio" }), vence),
    el("div", { class: "imprevisto" },
      el("img", { src: `/arte/ilus/imprevistos/imprevisto_${imp.tipo}.webp`, alt: "" }),
      el("div", {}, el("div", { class: "nombre" }, TRABAJOS[tr?.nombre] ?? "Un trabajo en curso"),
        el("p", { class: "ambiente" }, RELATOS[imp.tipo] ?? ""))),
    ayuda,
    el("div", { class: "opciones-imprevisto" }, ...opciones));
}

const RELATOS = {
  patrullero: "Un patrullero dobla la esquina despacio, con la luz de búsqueda apagada. Faltan un par de cajas.",
  sereno: "El sereno hace la ronda antes de hora. Se acerca con la linterna, silbando bajito.",
  porton: "El portón lateral no cede. Alguien empuja y el chirrido se oye en todo el muelle.",
  perro: "Detrás del alambrado, un perro grande se despierta y empieza a gruñir.",
  testigo: "Desde una ventana, alguien mira. La cortina se mueve y vuelve a quedarse quieta.",
  camion: "El camión tose, se ahoga y no arranca. La carga ya está arriba.",
};
