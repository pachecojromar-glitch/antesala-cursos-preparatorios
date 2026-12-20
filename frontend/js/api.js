// Comunicación con la API. Todas las peticiones pasan por aquí.

export const sesion = {
  get token() { return sessionStorage.getItem("token"); },
  set token(valor) { valor ? sessionStorage.setItem("token", valor) : sessionStorage.removeItem("token"); },
  usuario: null,
};

async function pedir(metodo, ruta, cuerpo) {
  const opciones = { method: metodo, headers: {} };
  if (sesion.token) opciones.headers.Authorization = `Bearer ${sesion.token}`;
  if (cuerpo instanceof FormData) {
    opciones.body = cuerpo;                       // archivos
  } else if (cuerpo !== undefined) {
    opciones.headers["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(cuerpo);
  }
  let respuesta;
  try {
    respuesta = await fetch(`/api${ruta}`, opciones);
  } catch {
    throw new Error("No hay conexión con el servidor. Revisa tu red e inténtalo otra vez.");
  }
  if (!respuesta.ok) {
    const error = await respuesta.json().catch(() => ({}));
    if (respuesta.status === 401 && sesion.token) {
      sesion.token = null;
      location.hash = "#/ingresar";
      location.reload();
    }
    throw new Error(error.detail || "No se pudo completar la acción.");
  }
  return respuesta;
}

const json = async (r) => (r.status === 204 ? null : r.json());

export const api = {
  get: async (ruta) => json(await pedir("GET", ruta)),
  post: async (ruta, cuerpo) => json(await pedir("POST", ruta, cuerpo)),
  put: async (ruta, cuerpo) => json(await pedir("PUT", ruta, cuerpo)),
  borrar: async (ruta) => json(await pedir("DELETE", ruta)),

  // Los archivos no tienen enlace público: se piden con el token y luego se guardan.
  async descargar(ruta) {
    const r = await pedir("GET", ruta);
    const cabecera = r.headers.get("Content-Disposition") || "";
    const utf8 = cabecera.match(/filename\*=utf-8''([^;]+)/i);
    const simple = cabecera.match(/filename="([^"]+)"/);
    const enlace = document.createElement("a");
    enlace.href = URL.createObjectURL(await r.blob());
    enlace.download = utf8 ? decodeURIComponent(utf8[1]) : simple ? simple[1] : "archivo";
    enlace.click();
    setTimeout(() => URL.revokeObjectURL(enlace.href), 5000);
  },
};
