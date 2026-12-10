// Combate: elegir rival, la pelea por rondas y la defensa programada.

import { api } from "../api.js";
import { emblemaSvg } from "../emblema.js";
import { ARMAS, NEGOCIOS, articulo } from "../textos.js";
import { avisar, capital, el, html, plata } from "../util.js";

const CONDICIONES = {
  primera_ronda: "En la primera ronda",
  salud_bajo_50: "Si mi salud baja de la mitad",
  salud_bajo_30: "Si mi salud baja del 30%",
  uso_objeto: "Si el que ataca usa un objeto",
  en_negocio: "Si golpean uno de mis negocios",
};
const ACCIONES = {
  venda: "Usar una venda",
  adrenalina: "Usar adrenalina",
  bomba_humo: "Tirar una bomba de humo",
  resguardar_caja: "Resguardar la caja",
  llamar_banda: "Llamar a la banda",
};
const SALUD = { intacto: "intacto", golpeado: "golpeado", malherido: "malherido" };
const FINAL = {
  gana_atacante: "Ganó el que atacó",
  gana_defensor: "Ganó el que defendía",
  escape: "El que atacó se escapó",
  humo: "El que defendía se escapó entre el humo",
};
const pct = ([a, b]) => `${Math.round(a * 100)}–${Math.round(b * 100)}%`;

export function pantallaCombate(juego) {
  if (juego.estado.pelea || juego.resultadoPelea) return pantallaPelea(juego);
  const { jugador: j } = juego.estado;
  const cat = juego.catalogo;
  const { salud, energia } = juego.barras();

  const lista = el("div", { class: "grilla" }, el("div", { class: "vacio" }, "Buscando rivales…"));
  const venganza = el("div", { class: "grilla" });
  api("/rivales").then((r) => {
    lista.replaceChildren(...(r.sugeridos.length ? r.sugeridos.map((x) => tarjetaRival(juego, x)) : [el("div", { class: "vacio" }, "No hay nadie en tu rango ahora. La lista cambia cada hora.")]));
    venganza.replaceChildren(...r.venganza.map((x) => tarjetaRival(juego, x)));
  }).catch((e) => lista.replaceChildren(el("div", { class: "vacio" }, capital(e.message) + ".")));

  const avisos = [];
  if (j.protegido) avisos.push("Sos novato: nadie puede atacarte, pero si atacás vos, perdés la protección.");
  if (salud < cat.salud.minimo_para_atacar) avisos.push(`Con menos de ${cat.salud.minimo_para_atacar} de salud no podés atacar. El médico está en el Mercado.`);
  if (energia < cat.combate.energia_ataque) avisos.push(`Atacar cuesta ${cat.combate.energia_ataque} de energía.`);

  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, "Combate")),
    el("div", { class: "grilla dos-columnas" },
      el("div", { class: "grilla" },
        ...avisos.map((a) => el("div", { class: "tarjeta alerta" }, a)),
        el("h2", { class: "encabezado-seccion" }, "Rivales de esta hora"),
        el("p", { class: "suave", style: { marginTop: "-8px" } },
          `Atacar a la organización cuesta ${cat.combate.energia_ataque} de energía; golpear un negocio, ${cat.combate.energia_golpe}. Lo que ves es una estimación: el poder exacto del otro no se conoce.`),
        lista,
        el("h2", { class: "encabezado-seccion" }, "Venganza"),
        el("p", { class: "suave", style: { marginTop: "-8px" } }, "Quienes te atacaron en las últimas 24 horas, aunque estén fuera de tu rango."),
        venganza),
      el("div", { class: "grilla" }, defensa(juego), poderPropio(juego))));
  return { nodo };
}

function tarjetaRival(juego, r) {
  const cat = juego.catalogo;
  const atacar = (negocio, enfoque) => async () => {
    try {
      const resp = await api("/pelea", { metodo: "POST", cuerpo: { rival: r.id, negocio, enfoque } });
      juego.rivalActual = r;
      if (resp.resultado) juego.resultadoPelea = { resultado: resp.resultado, rival: r, negocio, pelea: null };
      await juego.refrescar();
      location.hash = "#combate";
      juego.mostrar();
    } catch (e) {
      avisar(capital(e.message) + ".", true);
    }
  };
  const bloqueado = Boolean(r.motivo);
  const golpes = Object.entries(r.golpes).map(([tipo, rango]) => {
    const b = el("button", { class: "chico", disabled: bloqueado }, `Golpe al ${NEGOCIOS[tipo].nombre.toLowerCase()}`);
    b.onclick = atacar(tipo, "frontal");
    return el("div", { class: "golpe" }, b,
      el("span", { class: "suave" }, r.con_guardia[tipo] ? `con guardia · ${pct(rango)}` : "sin guardia: se lo llevás sin pelear"));
  });
  const frontal = el("button", { class: "primario chico", disabled: bloqueado }, "Atacar de frente");
  frontal.onclick = atacar(null, "frontal");
  const sigilo = el("button", { class: "chico", disabled: bloqueado, title: "Las armas blancas y silenciadas rinden más; las escopetas, menos" }, "Atacar con sigilo");
  sigilo.onclick = atacar(null, "sigilo");
  return el("article", { class: "tarjeta rival" },
    el("div", { class: "cabeza" },
      html(emblemaSvg(r.emblema, 54)),
      el("div", { class: "cuerpo" },
        el("h3", {}, r.nombre || "Sin nombre", r.es_ia ? el("span", { class: "chip gris" }, "IA") : null,
          r.venganza ? el("span", { class: "chip alerta" }, "venganza") : null),
        el("div", { class: "suave" }, `Nivel ${r.nivel} · banda de ${r.banda} · ${SALUD[r.salud] ?? r.salud}`,
          r.marcado ? " · atacado hace poco" : "")),
      el("div", { class: "probabilidad" }, el("strong", {}, pct(r.probabilidad)), "de ganar")),
    bloqueado ? el("p", { class: "suave", style: { margin: "8px 0 0" } }, capital(r.motivo) + ".") : null,
    el("div", { class: "pie", style: { flexWrap: "wrap" } }, frontal, sigilo),
    golpes.length ? el("div", { class: "golpes" }, ...golpes) : null,
    el("div", { class: "suave", style: { fontSize: "12px", marginTop: "8px" } }, `Si perdés, también pagás: el ganador se lleva parte de tu sucio. Cuesta ${cat.combate.energia_ataque} de energía.`));
}

function defensa(juego) {
  const { jugador: j } = juego.estado;
  const maximo = juego.catalogo.combate.reglas_defensa;
  const filas = [];
  const selects = [];
  for (let i = 0; i < maximo; i++) {
    const r = j.defensa[i];
    const cond = el("select", { class: "selector" }, el("option", { value: "" }, "— sin regla —"),
      ...Object.entries(CONDICIONES).map(([k, v]) => el("option", { value: k, selected: r?.condicion === k }, v)));
    const acc = el("select", { class: "selector" },
      ...Object.entries(ACCIONES).map(([k, v]) => el("option", { value: k, selected: r?.accion === k }, v)));
    selects.push([cond, acc]);
    filas.push(el("div", { class: "regla" }, el("span", { class: "numero-regla" }, i + 1), cond, el("span", { class: "suave" }, "→"), acc));
  }
  const guardar = el("button", { class: "primario chico" }, "Guardar la defensa");
  guardar.onclick = () => juego.hacer("defensa", {
    reglas: selects.filter(([c]) => c.value).map(([c, a]) => ({ condicion: c.value, accion: a.value })),
  }, "Defensa guardada.");
  return el("section", { class: "tarjeta" }, el("h2", {}, "Defensa programada"),
    el("p", { class: "suave", style: { marginTop: 0, fontSize: "13px" } },
      "Cuando te atacan no tenés que estar conectado: se revisan las reglas en orden y se aplica la primera que se cumple en cada ronda."),
    ...filas,
    el("div", { class: "pie" }, guardar));
}

function poderPropio(juego) {
  const { jugador: j } = juego.estado;
  const cat = juego.catalogo;
  const miembros = [["El jefe", j.equipo["0"]], ...j.secuaces.map((s) => [s.nombre || `Secuaz ${s.id}`, j.equipo[String(s.id)]])];
  return el("section", { class: "tarjeta" }, el("h2", {}, "Tu banda"),
    el("dl", { class: "clave-valor" }, ...miembros.flatMap(([n, a]) => [el("dt", {}, n), el("dd", {}, a ? `${(ARMAS[a] ?? a).toLowerCase()} (${cat.armas.catalogo[a].poder})` : "sin arma")])),
    el("p", { class: "suave", style: { fontSize: "13px", marginBottom: 0 } },
      "En una pelea va toda la banda que no esté trabajando. Las armas se reparten en Banda."),
    el("dl", { class: "clave-valor", style: { marginTop: "10px" } },
      el("dt", {}, "Peleas ganadas"), el("dd", {}, j.peleas.gano ?? 0),
      el("dt", {}, "Peleas perdidas"), el("dd", {}, j.peleas.perdio ?? 0)));
}

// --- La pelea --------------------------------------------------------------

function pantallaPelea(juego) {
  const p = juego.estado.pelea ?? juego.resultadoPelea?.pelea;
  const res = juego.resultadoPelea?.resultado;
  const yoAtaco = !p || p.rol === "atacante";
  const rivalId = p ? (yoAtaco ? p.defensor : p.atacante) : juego.resultadoPelea.rival.id;
  const nombreRival = el("span", {}, juego.resultadoPelea?.rival?.nombre ?? juego.rivalActual?.nombre ?? "el rival");
  if (!juego.rivalActual || juego.rivalActual.id !== rivalId) {
    api(`/rivales/${rivalId}`).then((r) => { juego.rivalActual = r; nombreRival.textContent = r.nombre; }).catch(() => {});
  }

  let imagen = p?.tipo === "golpe" ? "pelea2/defensa_caja" : "pelea/pelea_choque";
  if (res) imagen = res.final === "escape" || res.final === "humo" ? "pelea/pelea_escape" : (res.final === "gana_atacante") === yoAtaco ? "pelea/pelea_victoria" : "pelea/pelea_derrota";

  const barra = (titulo, valor) => el("div", { class: "lado" }, el("div", { class: "rotulo" }, titulo),
    el("div", { class: "barrita salud" }, el("div", { style: { width: Math.max(0, valor) + "%" } })),
    el("div", { class: "valor num" }, Math.max(0, Math.round(valor))));

  const rondas = (p?.rondas ?? []).map((r) => el("div", { class: "fila" },
    el("span", { class: "titulo", style: { fontSize: "22px", width: "70px" } }, `Ronda ${r.numero}`),
    el("div", { class: "cuerpo" }, textoRonda(r, yoAtaco))));

  const controles = [];
  if (p && !p.final && p.rol === "atacante") {
    const obj = p.propio.objetos;
    const ronda = (accion, objeto) => async () => {
      try {
        const r = await api("/pelea/ronda", { metodo: "POST", cuerpo: { accion, objeto } });
        if (r.resultado) juego.resultadoPelea = { resultado: r.resultado, pelea: r.pelea, rival: juego.rivalActual };
        await juego.refrescar();
        if (!r.resultado) { juego.estado.pelea = r.pelea; juego.mostrar(false); }
      } catch (e) { avisar(capital(e.message) + ".", true); }
    };
    const boton = (texto, accion, objeto, clase = "") => {
      const b = el("button", { class: clase }, texto);
      b.onclick = ronda(accion, objeto);
      return b;
    };
    controles.push(boton("Atacar", "atacar", null, "primario"));
    if (obj.venda) controles.push(boton(`Atacar y vendarse (${obj.venda})`, "atacar", "venda"));
    if (obj.adrenalina) controles.push(boton(`Atacar con adrenalina (${obj.adrenalina})`, "atacar", "adrenalina"));
    controles.push(boton(`Escapar (${Math.round(juego.catalogo.combate.escape * 100)}%)`, "escapar", null));
    if (obj.bomba_humo) controles.push(boton(`Escapar con humo (${obj.bomba_humo})`, "escapar", "bomba_humo"));
  } else if (p && !p.final) {
    controles.push(el("p", { class: "ambiente" }, "Te están atacando. Tu defensa programada responde por vos; cuando termine vas a ver el resultado."));
  }

  let resumen = null;
  if (res) {
    const gane = res.final === "gana_atacante" ? yoAtaco : res.final === "gana_defensor" ? !yoAtaco : null;
    const plataMia = yoAtaco ? res.botin : -res.botin;
    resumen = el("section", { class: "tarjeta " + (gane ? "" : "alerta") },
      el("h2", {}, gane === true ? "Ganaste" : gane === false ? "Perdiste" : "Se terminó", el("small", {}, FINAL[res.final] ?? res.final)),
      el("dl", { class: "clave-valor" },
        el("dt", {}, "Plata"), el("dd", { style: { color: plataMia >= 0 ? "var(--ok)" : "var(--peligro)" } }, (plataMia >= 0 ? "+" : "−") + plata(Math.abs(plataMia)) + " sucio"),
        el("dt", {}, "Respeto"), el("dd", {}, "+" + (yoAtaco ? res.respeto_atacante : res.respeto_defensor)),
        res.objeto_robado ? el("dt", {}, "Objeto") : null,
        res.objeto_robado ? el("dd", {}, `${gane ? "te llevaste" : "te sacaron"} ${articulo(res.objeto_robado).toLowerCase()}`) : null,
        res.heridos?.length ? el("dt", {}, "Heridos") : null,
        res.heridos?.length ? el("dd", {}, `${res.heridos.length} de la banda que perdió`) : null),
      el("div", { class: "pie" }, Object.assign(el("button", { class: "primario" }, "Volver"), {
        onclick: () => { juego.resultadoPelea = null; juego.mostrar(); },
      })));
  }

  const titulo = p?.tipo === "golpe" || juego.resultadoPelea?.negocio
    ? `Golpe al ${NEGOCIOS[p?.negocio ?? juego.resultadoPelea.negocio]?.nombre.toLowerCase() ?? "negocio"}`
    : yoAtaco ? "Ataque" : "Te atacan";
  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, titulo), el("span", { class: "suave" }, yoAtaco ? "contra " : "de ", nombreRival)),
    el("div", { class: "grilla dos-columnas" },
      el("div", { class: "grilla" },
        el("div", { class: "escena", style: { "--img": `url(/arte/ilus/${imagen}.webp)` } }),
        p ? el("section", { class: "tarjeta" }, el("div", { class: "salud-pelea" },
          barra(yoAtaco ? "Tu banda" : "Los que atacan", yoAtaco ? p.propio.salud : p.rival.salud),
          el("span", { class: "titulo", style: { fontSize: "30px", color: "var(--suave)" } }, "VS"),
          barra(yoAtaco ? "Los que defienden" : "Tu banda", yoAtaco ? p.rival.salud : p.propio.salud))) : null,
        controles.length ? el("div", { class: "pie controles" }, ...controles) : null,
        resumen),
      el("section", { class: "tarjeta" }, el("h2", {}, "Rondas"),
        ...(rondas.length ? rondas : [el("div", { class: "vacio" }, "Todavía no hubo ninguna.")]))));
  return { nodo };
}

function textoRonda(r, yoAtaco) {
  const quien = yoAtaco ? "Atacaste" : "Atacaron";
  let t;
  if (r.accion === "escapar") t = r.objeto ? "Escape entre el humo" : "Intento de escape";
  else t = quien + (r.objeto === "venda" ? " y se vendaron" : r.objeto === "adrenalina" ? " con adrenalina" : "");
  if (r.gano_atacante !== null) t += r.gano_atacante === yoAtaco ? ": ganaste la ronda" : ": perdiste la ronda";
  if (r.defensa) t += ` · la defensa: ${(ACCIONES[r.defensa] ?? r.defensa).toLowerCase()}`;
  return t;
}

