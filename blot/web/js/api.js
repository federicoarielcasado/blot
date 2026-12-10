// Conversación con el servidor. Cada dispositivo guarda su propio token.

const TOKEN = "blot.token";
const CODIGO = "blot.codigo";

export const token = () => localStorage.getItem(TOKEN);
export const codigoGuardado = () => localStorage.getItem(CODIGO);

export function guardarSesion(nuevoToken, codigo) {
  localStorage.setItem(TOKEN, nuevoToken);
  localStorage.setItem(CODIGO, codigo.trim().toUpperCase());
}

export function cerrarSesion() {
  localStorage.removeItem(TOKEN);
  localStorage.removeItem(CODIGO);
}

/** Qué pantalla es esta: el servidor lo anota para saber desde dónde juega cada uno. */
export function plataforma() {
  const tactil = matchMedia("(pointer: coarse)").matches;
  if (!tactil) return "escritorio";
  return Math.min(screen.width, screen.height) >= 600 ? "tableta" : "celular";
}

export class ErrorApi extends Error {
  constructor(mensaje, estado) {
    super(mensaje);
    this.estado = estado;
  }
}

/** Pide algo al servidor. Lanza ErrorApi con el mensaje del servidor si sale mal. */
export async function api(ruta, { metodo = "GET", cuerpo } = {}) {
  const cabeceras = { "X-Blot-Plataforma": plataforma() };
  if (token()) cabeceras.Authorization = `Bearer ${token()}`;
  if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";
  let r;
  try {
    r = await fetch(ruta, { method: metodo, headers: cabeceras, body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo) });
  } catch {
    throw new ErrorApi("no hay conexión con el servidor", 0);
  }
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) {
    let mensaje = datos.detail;
    if (Array.isArray(mensaje)) mensaje = "faltan datos en el pedido";
    throw new ErrorApi(mensaje || `error ${r.status}`, r.status);
  }
  return datos;
}

/** Ejecuta una acción del juego y devuelve el estado nuevo del jugador. */
export const accion = (nombre, args = {}) => api(`/acciones/${nombre}`, { metodo: "POST", cuerpo: args });
