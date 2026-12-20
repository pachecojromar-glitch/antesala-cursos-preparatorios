// Arranque, inicio de sesión, menú y rutas.
import { api, sesion } from "./api.js";
import { al, avisar, campo, html, leer, pintar, texto, ventana } from "./ui.js";
import { verPanel } from "./vistas/panel.js";
import { verFicha, verPostulantes } from "./vistas/postulantes.js";
import { verCursos, verProgramas } from "./vistas/academico.js";
import { verEvidencias, verNotificaciones, verReportes } from "./vistas/gestion.js";
import { verBitacora, verParametros, verUsuarios } from "./vistas/administracion.js";
import { verMiAvance, verMiPerfil } from "./vistas/portal.js";

const app = document.getElementById("app");

// Cada ruta dice qué roles pueden abrirla. El backend vuelve a comprobarlo en cada petición.
const RUTAS = [
  ["panel", "Panel", verPanel, ["ADMINISTRADOR", "COORDINADOR", "TUTOR"]],
  ["mi-avance", "Mi avance", verMiAvance, ["POSTULANTE"]],
  ["postulantes", "Postulantes", verPostulantes, ["ADMINISTRADOR", "COORDINADOR", "TUTOR"]],
  ["evidencias", "Evidencias", verEvidencias, ["COORDINADOR", "TUTOR"]],
  ["programas", "Programas", verProgramas, ["ADMINISTRADOR", "COORDINADOR"]],
  ["cursos", "Cursos", verCursos, ["ADMINISTRADOR", "COORDINADOR"]],
  ["reportes", "Reportes", verReportes, ["ADMINISTRADOR", "COORDINADOR", "TUTOR"]],
  ["usuarios", "Usuarios", verUsuarios, ["ADMINISTRADOR"]],
  ["parametros", "Riesgo y alertas", verParametros, ["ADMINISTRADOR"]],
  ["bitacora", "Bitácora", verBitacora, ["ADMINISTRADOR"]],
  ["notificaciones", "Notificaciones", verNotificaciones, ["ADMINISTRADOR", "COORDINADOR", "TUTOR", "POSTULANTE"]],
  ["mi-perfil", "Mis datos", verMiPerfil, ["POSTULANTE"]],
];

// ---------- Acceso ----------
const marca = html`<a class="marca-app" href="#/"><img src="icono.svg" alt="">Antesala</a>`;

function pantallaAcceso(formulario) {
  pintar(app, html`<div class="acceso"><section class="portada">${marca}
    <div><h1>Tu camino a la maestría, paso a paso</h1>
    <p>Inscríbete en tus cursos preparatorios, entrega tus evidencias a tiempo y sigue tu avance con tu tutor.</p></div>
    <ol><li>Inscripción</li><li>Cursos</li><li>Evidencias</li><li>Aprobación</li></ol></section>
    <section class="formulario-acceso">${formulario}</section></div>`);
  return app.querySelector("form");
}

function alEnviar(form, accion) {
  const error = form.querySelector(".error");
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    const boton = form.querySelector(".principal");
    boton.disabled = true;
    error.hidden = true;
    try {
      const r = await accion(leer(form));
      sesion.token = r.token;
      sesion.usuario = r.usuario;
      location.hash = "#/";
      mostrarMarco();
      navegar();
    } catch (e) {
      error.textContent = e.message;
      error.hidden = false;
      boton.disabled = false;
    }
  };
}

function verIngreso() {
  const form = pantallaAcceso(html`<form><h2>Inicia sesión</h2>
    ${campo({ n: "email", t: "Correo", tipo: "email", req: true, atr: 'autocomplete="username"' })}
    ${campo({ n: "clave", t: "Contraseña", tipo: "password", req: true, atr: 'autocomplete="current-password"' })}
    <p class="error" role="alert" hidden></p><button class="principal">Iniciar sesión</button>
    <p>¿Eres postulante nuevo? <a href="#/registro">Crea tu cuenta</a></p></form>`);
  alEnviar(form, (datos) => api.post("/login", datos));
}

export const camposPerfil = (p = {}) => [
  { n: "nombres", t: "Nombres", v: p.nombres, req: true },
  { n: "apellidos", t: "Apellidos", v: p.apellidos, req: true },
  { n: "identificacion", t: "Cédula o pasaporte", v: p.identificacion, req: true },
  { n: "telefono", t: "Teléfono", tipo: "tel", v: p.telefono, req: true },
  { n: "ciudad", t: "Ciudad", v: p.ciudad, req: true },
  { n: "direccion", t: "Dirección", v: p.direccion },
  { n: "titulo_grado", t: "Título de grado", v: p.titulo_grado },
  { n: "universidad", t: "Universidad", v: p.universidad },
];

function verRegistro() {
  const form = pantallaAcceso(html`<form class="grande"><h2>Crea tu cuenta de postulante</h2>
    <div class="campos">${camposPerfil().map(campo)}
    ${campo({ n: "email", t: "Correo", tipo: "email", req: true, atr: 'autocomplete="username"' })}
    ${campo({ n: "clave", t: "Contraseña", tipo: "password", req: true, ayuda: "8 caracteres o más, con letras y números.", atr: 'autocomplete="new-password" minlength="8"' })}
    ${campo({ n: "acepta_datos", tipo: "marca", req: true, t: "Acepto que mis datos se usen para gestionar mi proceso de admisión." })}</div>
    <p class="error" role="alert" hidden></p><button class="principal">Crear cuenta</button>
    <p>¿Ya tienes cuenta? <a href="#/ingresar">Inicia sesión</a></p></form>`);
  alEnviar(form, (datos) => api.post("/registro", datos));
}

// ---------- Marco con menú ----------
function mostrarMarco() {
  const u = sesion.usuario;
  pintar(app, html`<div class="marco"><div class="barra-movil">${marca}<button data-menu aria-expanded="false">Menú</button></div>
    <aside class="lateral">${marca}<nav aria-label="Principal">${RUTAS.filter((r) => r[3].includes(u.rol)).map(([ruta, nombre]) =>
      html`<a href="#/${ruta}" data-ruta="${ruta}">${nombre}</a>`)}</nav>
      <div class="cuenta"><strong>${u.nombre}</strong><p>${texto(u.rol)}</p>
      <button data-clave>Cambiar contraseña</button><button data-salir>Salir</button></div></aside>
    <main id="contenido" tabindex="-1"></main></div>`);
  const lateral = app.querySelector(".lateral");
  const menu = app.querySelector("[data-menu]");
  menu.onclick = () => menu.setAttribute("aria-expanded", lateral.classList.toggle("abierto"));
  al(lateral, "nav a", "click", () => { lateral.classList.remove("abierto"); menu.setAttribute("aria-expanded", "false"); });
  app.querySelector("[data-salir]").onclick = () => { sesion.token = null; sesion.usuario = null; location.hash = "#/ingresar"; navegar(); };
  app.querySelector("[data-clave]").onclick = () => ventana({
    titulo: "Cambiar contraseña", boton: "Cambiar contraseña",
    campos: [{ n: "actual", t: "Contraseña actual", tipo: "password", req: true, ancho: true, atr: 'autocomplete="current-password"' },
      { n: "nueva", t: "Contraseña nueva", tipo: "password", req: true, ancho: true, ayuda: "8 caracteres o más, con letras y números.", atr: 'autocomplete="new-password"' }],
    enviar: async (d) => { sesion.token = (await api.put("/yo/clave", d)).token; avisar("Contraseña cambiada"); },
  });
}

// Números del menú: evidencias por revisar y notificaciones sin leer.
export async function actualizarContadores() {
  const poner = (ruta, n) => {
    const enlace = app.querySelector(`[data-ruta=${ruta}]`);
    enlace?.querySelector(".contador")?.remove();
    if (enlace && n) enlace.insertAdjacentHTML("beforeend", `<span class="contador">${Number(n)}</span>`);
  };
  try {
    poner("notificaciones", (await api.get("/notificaciones")).filter((n) => !n.leida).length);
    if (["COORDINADOR", "TUTOR"].includes(sesion.usuario.rol)) poner("evidencias", (await api.get("/evidencias")).length);
  } catch { /* los contadores son un extra: si fallan, la pantalla sigue funcionando */ }
}

// ---------- Rutas: #/postulantes/5?riesgo=ALTO ----------
async function navegar() {
  const [camino, consulta] = location.hash.slice(2).split("?");
  const [nombre, id] = camino.split("/");
  if (!sesion.usuario) return nombre === "registro" ? verRegistro() : verIngreso();

  const propias = RUTAS.filter((r) => r[3].includes(sesion.usuario.rol));
  const ruta = propias.find((r) => r[0] === nombre) || propias[0];
  app.querySelectorAll("[data-ruta]").forEach((a) =>
    (a.dataset.ruta === ruta[0] ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  document.title = `${ruta[1]} | Antesala`;

  // Cada navegación usa un contenedor nuevo: una respuesta lenta no pisa la pantalla actual.
  const contenido = document.getElementById("contenido");
  const vista = document.createElement("div");
  pintar(vista, html`<p class="cargando">Cargando…</p>`);
  contenido.replaceChildren(vista);
  window.scrollTo(0, 0);
  try {
    const ver = ruta[0] === "postulantes" && id ? verFicha : ruta[2];
    await ver(vista, { id, filtros: new URLSearchParams(consulta) });
  } catch (e) {
    pintar(vista, html`<p class="error">${e.message}</p>`);
  }
  if (sesion.usuario) actualizarContadores();
}

window.addEventListener("hashchange", navegar);
if (sesion.token) {
  try { sesion.usuario = await api.get("/yo"); mostrarMarco(); } catch { sesion.token = null; }
}
navegar();
