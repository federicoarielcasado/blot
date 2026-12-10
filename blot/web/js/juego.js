// El juego: cabecera fija con los recursos, pestañas y la pantalla de cada una.
//
// El estado llega del servidor cada 30 segundos y después de cada acción. Entre
// medio, la cabecera estima la energía y la salud con el ritmo de recarga del
// catálogo, para que las barras se muevan sin pedir nada.

import { accion, api, cerrarSesion, ErrorApi } from "./api.js";
import { emblemaSvg } from "./emblema.js";
import { pantallaInicio } from "./pantallas/inicio.js";
import { pantallaTrabajos } from "./pantallas/trabajos.js";
import { pantallaNegocios } from "./pantallas/negocios.js";
import { pantallaBanda } from "./pantallas/banda.js";
import { pantallaInventario } from "./pantallas/inventario.js";
import { pantallaMercado } from "./pantallas/mercado.js";
import { pantallaCombate } from "./pantallas/combate.js";
import { PESTANAS } from "./textos.js";
import { avisar, capital, el, fmt, html, logo, plata } from "./util.js";

const REFRESCO = 30_000;

export class Juego {
  constructor(raiz, estado, catalogo, { alCerrar }) {
    this.raiz = raiz;
    this.catalogo = catalogo;
    this.alCerrar = alCerrar;
    this.recibir(estado);
    this.armar();
    this.alCambiarRuta = () => this.mostrar();
    addEventListener("hashchange", this.alCambiarRuta);
    this.relojes = [setInterval(() => this.latir(), 1000), setInterval(() => this.refrescar(), REFRESCO)];
    this.mostrar();
  }

  detener() {
    this.relojes.forEach(clearInterval);
    removeEventListener("hashchange", this.alCambiarRuta);
  }

  /** Guarda el estado y la diferencia entre el reloj del servidor y el de esta PC. */
  recibir(estado) {
    this.estado = estado;
    this.desfase = new Date(estado.jugador.actualizado).getTime() - Date.now();
  }

  /** La hora del servidor, según el último estado recibido. */
  ahora() {
    return Date.now() + this.desfase;
  }

  async refrescar() {
    try {
      this.recibir(await api("/estado"));
      this.pintarCabecera();
      this.mostrar(false);
    } catch (e) {
      this.fallo(e);
    }
  }

  /** Ejecuta una acción del juego y repinta. Devuelve true si salió bien. */
  async hacer(nombre, args = {}, mensaje) {
    try {
      const nuevo = await accion(nombre, args);
      this.recibir({ ...this.estado, ...nuevo });
      this.pintarCabecera();
      this.mostrar(false);
      if (mensaje) avisar(mensaje);
      return true;
    } catch (e) {
      if (e instanceof ErrorApi && e.estado >= 400 && e.estado < 500 && e.estado !== 401 && e.estado !== 403) {
        avisar(capital(e.message) + ".", true);
        return false;
      }
      this.fallo(e);
      return false;
    }
  }

  fallo(e) {
    if (e instanceof ErrorApi && e.estado === 401) {
      cerrarSesion();
      location.reload();
    } else if (e instanceof ErrorApi && (e.estado === 503 || e.estado === 403 || e.estado === 0)) {
      this.alCerrar(e);
    } else {
      avisar(capital(e.message) + ".", true);
    }
  }

  // --- Armado ------------------------------------------------------------

  armar() {
    const j = this.estado.jugador;
    this.cab = {
      org: el("div", { class: "org" }),
      temporada: el("span", { class: "suave" }),
      sucio: el("div", { class: "valor num" }),
      limpio: el("div", { class: "valor num" }),
      energia: el("div", { class: "valor num" }),
      energiaBarra: el("div"),
      energiaNota: el("small"),
      salud: el("div", { class: "valor num" }),
      saludBarra: el("div"),
      saludNota: el("small"),
      nivelRotulo: el("span"),
      respeto: el("div", { class: "valor num" }),
      respetoBarra: el("div"),
      pestanas: el("nav", { class: "pestanas" }),
    };
    const c = this.cab;
    const recurso = (rotulo, valor, extra = []) => el("div", { class: "recurso" }, el("div", { class: "rotulo" }, ...[rotulo].flat()), valor, ...extra);
    const barra = (rotulo, valor, relleno, clase) =>
      el("div", { class: "recurso barra-recurso" }, el("div", { class: "rotulo" }, ...[rotulo].flat()),
        el("div", { class: "barrita " + clase }, relleno), valor);
    const salir = el("button", { class: "salir", title: "Cerrar la sesión en este dispositivo" }, "Salir");
    salir.onclick = () => {
      if (confirm("¿Cerrar la sesión en este dispositivo? Para volver vas a necesitar tu código de invitación.")) {
        cerrarSesion();
        location.reload();
      }
    };
    const cabecera = el("header", { class: "cabecera" },
      el("div", { class: "fila1" }, logo(34), el("span", { class: "separador" }), c.org,
        el("span", { class: "chip" }, "Puerto"), c.temporada, el("span", { class: "espacio" }), salir),
      el("div", { class: "recursos" },
        recurso("Efectivo sucio", c.sucio),
        recurso("Efectivo limpio", c.limpio),
        barra(["Energía", c.energiaNota], c.energia, c.energiaBarra, ""),
        barra(["Salud", c.saludNota], c.salud, c.saludBarra, "salud"),
        barra([c.nivelRotulo, "· Respeto"], c.respeto, c.respetoBarra, "nivel"),
      ),
      c.pestanas,
    );
    this.contenido = el("main", { class: "contenido" });
    this.raiz.replaceChildren(cabecera, this.contenido);
    this.pintarCabecera();
    if (!j) return;
  }

  pintarCabecera() {
    const { jugador: j, temporada: t } = this.estado;
    const c = this.cab;
    c.org.replaceChildren(html(emblemaSvg(j.emblema, 30)), j.nombre);
    c.temporada.textContent = t?.dia ? `Temporada de prueba · día ${t.dia} de ${this.catalogo.temporada.dias}` : "Temporada de prueba";
    c.sucio.textContent = plata(j.sucio);
    c.limpio.textContent = plata(j.limpio);
    const minutosPorPunto = (horas, maximo) => Math.round((horas * 60) / maximo);
    c.energiaNota.textContent = `+1 c/${minutosPorPunto(this.catalogo.energia.horas_llenado, this.estado.energia_maxima)} min`;
    c.saludNota.textContent = `+1 c/${minutosPorPunto(this.catalogo.salud.horas_llenado, this.estado.salud_maxima)} min`;
    c.nivelRotulo.textContent = `Nivel ${j.nivel}`;
    const { respeto_nivel: desde, respeto_siguiente: hasta } = this.estado;
    c.respeto.replaceChildren(fmt(j.respeto), el("small", {}, ` / ${fmt(hasta)}`));
    c.respetoBarra.style.width = Math.min(100, (100 * (j.respeto - desde)) / Math.max(1, hasta - desde)) + "%";
    this.latir();
    this.pintarPestanas();
  }

  /** Energía y salud estimadas a esta hora: suben solas hasta el máximo. */
  barras() {
    const { jugador: j, energia_maxima: emax, salud_maxima: smax } = this.estado;
    const horas = Math.max(0, (this.ahora() - new Date(j.actualizado).getTime()) / 3_600_000);
    const sube = (valor, maximo, llenado) => (valor >= maximo ? valor : Math.min(maximo, valor + (horas * maximo) / llenado));
    return {
      energia: sube(j.energia, emax, this.catalogo.energia.horas_llenado),
      salud: sube(j.salud, smax, this.catalogo.salud.horas_llenado),
    };
  }

  latir() {
    const { energia, salud } = this.barras();
    const c = this.cab;
    const { energia_maxima: emax, salud_maxima: smax } = this.estado;
    c.energia.replaceChildren(fmt(Math.floor(energia)), el("small", {}, ` / ${fmt(emax)}`));
    c.energiaBarra.style.width = Math.min(100, (100 * energia) / emax) + "%";
    c.salud.replaceChildren(fmt(Math.floor(salud)), el("small", {}, ` / ${fmt(smax)}`));
    c.saludBarra.style.width = Math.min(100, (100 * salud) / smax) + "%";
    this.pantalla?.latir?.();
  }

  pintarPestanas() {
    const actual = this.ruta();
    const pendientes = this.estado.imprevistos.length;
    this.cab.pestanas.replaceChildren(...PESTANAS.map(([clave, nombre]) =>
      el("a", { href: "#" + clave, class: clave === actual ? "activa" : "" },
        nombre, clave === "trabajos" && pendientes ? el("span", { class: "chip alerta", style: { marginLeft: "6px" } }, pendientes) : null)));
  }

  ruta() {
    const r = location.hash.slice(1);
    return PESTANAS.some(([clave]) => clave === r) ? r : "inicio";
  }

  /** Pinta la pestaña actual. Con `arriba`, vuelve al principio de la página. */
  mostrar(arriba = true) {
    this.pintarPestanas();
    // Un refresco automático no pisa lo que el jugador está escribiendo.
    const foco = document.activeElement;
    if (!arriba && foco && this.contenido.contains(foco) && ["INPUT", "SELECT", "TEXTAREA"].includes(foco.tagName)) return;
    const ruta = this.ruta();
    const pantalla = PANTALLAS[ruta] ?? proximamente;
    this.pantalla = pantalla(this, ruta) ?? null;
    this.contenido.replaceChildren(this.pantalla.nodo);
    if (arriba) scrollTo(0, 0);
  }
}

const PANTALLAS = {
  inicio: pantallaInicio, trabajos: pantallaTrabajos, negocios: pantallaNegocios,
  banda: pantallaBanda, inventario: pantallaInventario, mercado: pantallaMercado, combate: pantallaCombate,
};

const PROXIMAS = {
  trabajos: ["/arte/ilus/trabajos/traslado_nocturno.webp", "La cola de trabajos, los imprevistos y la bitácora."],
  combate: ["/arte/ilus/pelea/pelea_choque.webp", "Elegir rival, la pelea por rondas y la defensa programada."],
  negocios: ["/arte/ilus/instalaciones/deposito.webp", "Depósito, punto de venta, lavadero y cuartel, con sus mejoras y guardias."],
  banda: ["/arte/ilus/escenas/escena_puerto.webp", "Los candidatos del día, los secuaces y sus armas."],
  mercado: ["/arte/ilus/lugares/puesto_armero.webp", "Armero, ferretería, farmacia y médico."],
  inventario: ["/arte/ilus/objetos/libreta.webp", "Armas, herramientas y objetos para los imprevistos."],
  ranking: ["/arte/ilus/lugares/cierre_temporada.webp", "Patrimonio y poderío de la temporada."],
};

function proximamente(juego, ruta) {
  const [imagen, texto] = PROXIMAS[ruta];
  const nombre = PESTANAS.find(([c]) => c === ruta)[1];
  return {
    nodo: el("div", {},
      el("div", { class: "encabezado" }, el("h1", {}, nombre)),
      el("div", { class: "tarjeta proximamente" }, el("img", { src: imagen, alt: "" }),
        el("div", {}, el("p", { class: "ambiente", style: { fontSize: "18px" } }, "Esta parte de la ciudad todavía está cerrada."),
          el("p", { class: "suave" }, texto + " Llega en las próximas versiones de la prueba.")))),
  };
}
