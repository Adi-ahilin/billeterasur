const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1";

/**
 * La cookie de sesión es HttpOnly: el navegador la envía sola, pero solo si
 * cada petición declara credentials: "include". El token CSRF es al revés:
 * su cookia sí es legible por JavaScript, justamente porque el cliente tiene
 * que reenviarlo en una cabecera.
 */
function leerCookie(nombre) {
  for (const parte of document.cookie.split(";")) {
    const [clave, ...resto] = parte.trim().split("=");
    if (clave === nombre) return decodeURIComponent(resto.join("="));
  }
  return null;
}

async function pedir(ruta, opciones = {}) {
  const metodo = opciones.method ?? "GET";
  const cabeceras = { ...(opciones.headers ?? {}) };

  // Django exige el token CSRF en los métodos que modifican estado, pero solo
  // cuando ya hay sesión. Se envía siempre que exista; si no hace falta, se ignora.
  if (!["GET", "HEAD", "OPTIONS"].includes(metodo)) {
    const token = leerCookie("csrftoken");
    if (token) cabeceras["X-CSRFToken"] = token;
  }

  let respuesta;
  try {
    respuesta = await fetch(`${BASE}${ruta}`, {
      ...opciones,
      headers: cabeceras,
      credentials: "include", // sin esto el navegador no manda la cookie de sesión
    });
  } catch {
    return {
      ok: false,
      estado: 0,
      errores: { general: ["No se pudo conectar con el servidor. ¿Está corriendo la API?"] },
    };
  }

  if (respuesta.status === 204) return { ok: true, estado: 204, datos: null };

  let cuerpo = null;
  try {
    cuerpo = await respuesta.json();
  } catch {
    // Respuesta sin cuerpo JSON: queda en null y se maneja más abajo.
  }

  if (respuesta.ok) return { ok: true, estado: respuesta.status, datos: cuerpo };

  if (respuesta.status === 429) {
    const espera = respuesta.headers.get("Retry-After");
    const minutos = espera ? Math.ceil(Number(espera) / 60) : null;
    return {
      ok: false,
      estado: 429,
      errores: {
        general: [
          cuerpo?.detail ??
            (minutos
              ? `Demasiados intentos. Vuelve a intentar en ${minutos} minutos.`
              : "Demasiados intentos. Intenta más tarde."),
        ],
      },
    };
  }

  if (cuerpo && typeof cuerpo === "object" && cuerpo.detail) {
    return { ok: false, estado: respuesta.status, errores: { general: [cuerpo.detail] } };
  }

  return {
    ok: false,
    estado: respuesta.status,
    errores: cuerpo ?? { general: ["El servidor respondió de forma inesperada."] },
  };
}

export const registrarUsuario = (datos) =>
  pedir("/registro/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(datos),
  });

export const iniciarSesion = (datos) =>
  pedir("/auth/login/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(datos),
  });

export const cerrarSesion = () => pedir("/auth/logout/", { method: "POST" });

export const obtenerPerfil = () => pedir("/auth/perfil/");

export const obtenerSaldo = () => pedir("/billetera/saldo/");


export const crearCobro = (monto) =>
  pedir("/billetera/cobros/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ monto }),
  });

export const consultarCobro = (token) =>
  pedir(`/billetera/cobros/${encodeURIComponent(token)}/`);

export const pagarCobro = (token) =>
  pedir("/billetera/cobros/pagar/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });