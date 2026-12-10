// Bienvenida guiada: la llegada, la guía que acompaña cada paso y la pelea de práctica.

import { accion } from "../api.js";
import { avisar, capital, el, logo } from "../util.js";

const LLEGADA = [
  "El puerto nunca duerme. Entre grúas y contenedores, todo tiene precio y todo se puede llevar.",
  "Los que mandan acá empezaron con poco: un depósito, una navaja y gente de confianza.",
  "Vos tenés lo mismo. El resto lo vas a tener que ganar, de a un trabajo por vez.",
];

/** Pantalla completa antes de fundar la organización: tres frases que se pueden saltar. */
export function pantallaLlegada(raiz, listo) {
  let i = 0;
  const frase = el("p", { class: "ambiente llegada-frase" });
  const seguir = el("button", { class: "primario" });
  const pintar = () => {
    frase.textContent = LLEGADA[i];
    seguir.textContent = i < LLEGADA.length - 1 ? "Seguir" : "Fundar mi organización";
  };
  const terminar = async () => {
    try {
      await accion("bienvenida_seguir");
    } catch (e) {
      avisar(capital(e.message) + ".", true);
    }
    listo();
  };
  seguir.onclick = () => (++i < LLEGADA.length ? pintar() : terminar());
  const saltar = el("button", { class: "chico enlace" }, "Saltar");
  saltar.onclick = terminar;
  pintar();
  raiz.replaceChildren(el("div", { class: "portada", style: { "--img": "url(/arte/ilus/escenas/escena_puerto.webp)" } },
    el("div", { class: "caja" }, el("div", { class: "logo-caja" }, logo(56)), frase,
      el("div", { class: "pie", style: { justifyContent: "center" } }, seguir, saltar))));
}

// --- La guía -----------------------------------------------------------------

const TEXTOS = {
  primer_trabajo: {
    titulo: "Tu primer trabajo",
    texto: "Robar mercadería del muelle. Lo hace el jefe solo y esta vez tarda un minuto; después, los trabajos llevan su tiempo y siguen aunque cierres la app.",
    hecho: "Salió bien. El botín es plata sucia: se puede robar, así que conviene gastarla o lavarla.",
  },
  cadena: {
    titulo: "Armar la cadena",
    texto: "El depósito junta cajas solo. Abrí el punto de venta: vende esas cajas y llena su caja de plata sucia. Después la cobrás, y más adelante el lavadero la vuelve limpia, que nadie puede robar.",
    ir: ["#negocios", "Ir a Negocios"],
    hecho: "La cadena está armada. Cada tanto, pasá a cobrar las cajas: después de 24 horas sin cobrar, los negocios dejan de producir.",
  },
  secuaz: {
    titulo: "Tu primer secuaz",
    texto: "Solo no se llega lejos: los trabajos grandes piden más gente y en una pelea suma toda la banda. Cada día llegan candidatos nuevos.",
    ir: ["#banda", "Ir a Banda"],
    hecho: "Ya no estás solo. Dale un arma desde Banda cuando tengas una de sobra.",
  },
  pelea: {
    titulo: "Pelea de práctica",
    texto: "Una pelea por rondas contra un rival de mentira. No gasta energía ni objetos y no cuenta para nada: es para probar.",
    ir: ["#practica", "Ir a la pelea"],
    hecho: "Así son las peleas: por rondas, con objetos, y escapar no es perder.",
  },
  defensa: {
    titulo: "La defensa",
    texto: "Cuando te atacan no hace falta estar conectado: tu banda sigue las reglas que dejes programadas. Empezá con una simple.",
    ir: ["#combate", "Elegir otra en Combate"],
    hecho: "Tu defensa está programada. Se puede cambiar cuando quieras desde Combate.",
  },
  cierre: {
    titulo: "Listo para el puerto",
    texto: "Hasta el nivel 5 o las primeras 48 horas nadie puede atacarte, salvo que ataques vos a otro jugador. La temporada dura 14 días. Antes de irte, dejá trabajos en la cola: siguen solos mientras no estás.",
  },
};

/** El recuadro fijo de la guía; null si no hay bienvenida en curso o el paso tiene su propia pantalla. */
export function guia(juego) {
  const b = juego.estado.bienvenida;
  if (!b || !TEXTOS[b.paso]) return null;
  const j = juego.estado.jugador;
  const t = TEXTOS[b.paso];
  const cumplido = !b.falta;
  const botones = [];

  if (b.paso === "primer_trabajo") {
    const tr = j.trabajos.find((x) => x.acelerado);
    if (!tr && !cumplido) {
      const mandar = el("button", { class: "primario chico" }, "Mandar a robar");
      mandar.onclick = () => juego.hacer("primer_trabajo", {}, "El jefe salió para el muelle.");
      botones.push(mandar);
    } else if (tr && !cumplido) {
      botones.push(el("span", { class: "suave" }, "En marcha. Mirá la barra en Trabajos."));
    }
  }
  if (b.paso === "defensa" && !cumplido) {
    const r = juego.catalogo.bienvenida.regla_propuesta;
    const usar = el("button", { class: "primario chico" }, "Usar la regla propuesta");
    usar.title = `${r.condicion} → ${r.accion}`;
    usar.onclick = () => juego.hacer("defensa_propuesta", {}, "Defensa guardada: si tu salud baja de la mitad, te vendás.");
    botones.push(usar);
  }
  if (t.ir && !cumplido && location.hash !== t.ir[0]) botones.push(el("a", { class: "boton chico", href: t.ir[0] }, t.ir[1]));
  if (cumplido) {
    const seguir = el("button", { class: "primario chico" }, b.paso === "cierre" ? "Terminar la bienvenida" : "Seguir");
    seguir.onclick = () => juego.hacer("bienvenida_seguir").then((ok) => ok && b.paso === "cierre" && avisar("Suerte en el puerto."));
    botones.push(seguir);
  }

  const saltar = el("button", { class: "enlace chico" }, "Saltar la bienvenida");
  saltar.onclick = () => confirm("¿Saltar la bienvenida? Podés seguir jugando igual.") && juego.hacer("bienvenida_saltar");

  return el("aside", { class: "guia" + (cumplido ? " cumplido" : "") },
    el("div", { class: "rotulo" }, `Bienvenida · paso ${b.numero} de ${b.total}`, el("span", { class: "espacio" }), saltar),
    el("h3", {}, t.titulo),
    el("p", {}, cumplido && t.hecho ? t.hecho : t.texto),
    botones.length ? el("div", { class: "pie" }, ...botones) : null);
}

// --- Pelea de práctica -------------------------------------------------------

export function pantallaPractica(juego) {
  const { jugador: j, bienvenida: b } = juego.estado;
  const pr = j.practica;
  if (!b || b.paso !== "pelea") {
    return { nodo: el("div", {}, el("div", { class: "encabezado" }, el("h1", {}, "Pelea de práctica")),
      el("p", { class: "suave" }, "La pelea de práctica es parte de la bienvenida."),
      el("a", { class: "boton", href: "#inicio" }, "Volver a Inicio")) };
  }
  const barra = (titulo, valor) => el("div", { class: "lado" }, el("div", { class: "rotulo" }, titulo),
    el("div", { class: "barrita salud" }, el("div", { style: { width: Math.max(0, valor) + "%" } })),
    el("div", { class: "valor num" }, Math.max(0, Math.round(valor))));

  const controles = [];
  let consejo;
  if (!pr) {
    consejo = "Vas a pelear con la banda que tengas en casa contra un rival más débil. Cada ronda gana el más fuerte, con algo de suerte: el que pierde la ronda pierde salud.";
    const empezar = el("button", { class: "primario" }, "Empezar");
    empezar.onclick = () => juego.hacer("practica_empezar");
    controles.push(empezar);
  } else if (!pr.final) {
    const libres = (o) => (pr.objetos[o] ?? 0) - (pr.usados[o] ?? 0);
    const ronda = (accionRonda, objeto, texto, clase = "") => {
      const b = el("button", { class: clase }, texto);
      b.onclick = () => juego.hacer("practica_ronda", { accion: accionRonda, objeto });
      return b;
    };
    controles.push(ronda("atacar", null, "Atacar", "primario"));
    if (libres("venda") > 0) controles.push(ronda("atacar", "venda", `Atacar y vendarse (${libres("venda")})`));
    controles.push(ronda("escapar", null, `Escapar (${Math.round(juego.catalogo.combate.escape * 100)}%)`));
    if (libres("bomba_humo") > 0) controles.push(ronda("escapar", "bomba_humo", `Escapar con humo (${libres("bomba_humo")})`));
    if (pr.salud_propia <= 50 && libres("venda") > 0) consejo = "Tu salud bajó: una venda cura y además atacás en la misma ronda. La segunda venda de una pelea rinde la mitad.";
    else if (pr.salud_propia <= 50) consejo = "Sin vendas, escapar es una opción: no es derrota. La bomba de humo asegura el escape.";
    else consejo = "Atacá. Si la salud te baja, probá la venda; si la cosa se pone fea, escapá.";
  } else {
    const textos = { gana_atacante: "Ganaste la práctica.", gana_defensor: "Perdiste la práctica: en una de verdad, el que gana se lleva parte de tu sucio.", escape: "Te escapaste: no es derrota, no perdés plata." };
    consejo = (textos[pr.final] ?? "Terminó.") + " Así son las peleas de verdad, contra otras organizaciones, desde Combate.";
    const otra = el("button", {}, "Otra vez");
    otra.onclick = () => juego.hacer("practica_empezar");
    const seguir = el("button", { class: "primario" }, "Seguir con la bienvenida");
    seguir.onclick = async () => { if (await juego.hacer("bienvenida_seguir")) location.hash = "#combate"; };
    controles.push(seguir, otra);
  }

  const rondas = (pr?.rondas ?? []).map((r) => el("div", { class: "fila" },
    el("span", { class: "titulo", style: { fontSize: "22px", width: "70px" } }, `Ronda ${r.numero}`),
    el("div", { class: "cuerpo" }, r.accion === "escapar"
      ? (r.gano === null ? "Te escapaste" : "Intentaste escapar y te alcanzaron")
      : (r.objeto === "venda" ? "Te vendaste y atacaste" : "Atacaste") + (r.gano ? ": ganaste la ronda" : ": perdiste la ronda"))));

  const imagen = !pr?.final ? "pelea/pelea_choque" : pr.final === "escape" ? "pelea/pelea_escape" : pr.final === "gana_atacante" ? "pelea/pelea_victoria" : "pelea/pelea_derrota";
  const nodo = el("div", {},
    el("div", { class: "encabezado" }, el("h1", {}, "Pelea de práctica"), el("span", { class: "suave" }, "no gasta nada y no cuenta para nada")),
    el("div", { class: "grilla dos-columnas" },
      el("div", { class: "grilla" },
        el("div", { class: "escena", style: { "--img": `url(/arte/ilus/${imagen}.webp)` } }),
        pr ? el("section", { class: "tarjeta" }, el("div", { class: "salud-pelea" },
          barra("Tu banda", pr.salud_propia),
          el("span", { class: "titulo", style: { fontSize: "30px", color: "var(--suave)" } }, "VS"),
          barra("Rival de práctica", pr.salud_rival))) : null,
        el("p", { class: "ambiente" }, consejo),
        el("div", { class: "pie controles" }, ...controles)),
      el("section", { class: "tarjeta" }, el("h2", {}, "Rondas"),
        ...(rondas.length ? rondas : [el("div", { class: "vacio" }, "Todavía no hubo ninguna.")]))));
  return { nodo };
}
