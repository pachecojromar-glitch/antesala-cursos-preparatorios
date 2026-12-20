// Pantallas del postulante.
import { api, sesion } from "../api.js";
import { camposPerfil } from "../app.js";
import { activarPlazos, al, avance, avisar, campo, dias, ejecutar, estado, fecha, html, leer, lineaPlazos, pct, pintar, vacio, ventana } from "../ui.js";
import { actividad, activarArchivos, bloqueCursos, bloqueSeguimiento } from "./postulantes.js";

export async function verMiAvance(vista) {
  const lista = await api.get("/inscripciones");
  const actual = lista.find((i) => i.estado === "EN_PROCESO") || lista.at(-1);
  const puedeInscribirse = !lista.some((i) => i.estado === "EN_PROCESO");
  const oferta = puedeInscribirse ? (await api.get("/oferta")).filter((c) => !lista.some((i) => i.convocatoria_id === c.id)) : [];
  if (!actual) return verOferta(vista, oferta);

  const f = await api.get(`/inscripciones/${actual.id}`);
  const recargar = () => verMiAvance(vista);
  const puedeEntregar = (a) => f.estado === "EN_PROCESO" && !["APROBADA", "EN_REVISION"].includes(a.estado);
  const cargar = (a) => (puedeEntregar(a) ? html`<button class="principal" data-cargar="${a.id}">${a.estado === "RECHAZADA" ? "Cargar corrección" : "Cargar evidencia"}</button>` : "");

  pintar(vista, html`<header class="cabeza"><div><h1>${f.programa}</h1><p>${f.convocatoria}, cierra el ${fecha(f.fecha_cierre)}</p></div></header>
    <section class="bloque"><div class="rejilla"><dl class="pares"><dt>Avance</dt><dd>${avance(f.avance)}</dd><dt>Para aprobar</dt><dd>${pct(f.avance_minimo)} y todos los cursos</dd></dl>
      <dl class="pares"><dt>Estado</dt><dd>${estado(f.estado)}</dd><dt>Próximo plazo</dt><dd>${dias(f.dias)}</dd><dt>Tutor</dt><dd>${f.tutor || "Se te asignará pronto"}</dd></dl></div></section>
    <section class="bloque"><h2>Línea de plazos</h2>${lineaPlazos(f) || vacio("Los cursos todavía no tienen actividades.")}</section>
    <section class="bloque"><h2>Actividades y evidencias</h2>${f.actividades.length ? f.actividades.map((a) => actividad(a, null, cargar)) : vacio("Sin actividades.")}</section>
    ${bloqueCursos(f)}
    <section class="bloque"><h2>Mensajes de tu tutor</h2>${f.detalle_seguimientos.length
      ? [...f.detalle_seguimientos].reverse().map((s) => bloqueSeguimiento(s, false, true)) : vacio("Tu tutor todavía no ha registrado seguimientos.")}</section>
    ${oferta.length ? html`<h2 style="margin:26px 0 12px">Otras convocatorias abiertas</h2><div data-oferta></div>` : ""}`);

  activarPlazos(vista);
  activarArchivos(vista);
  al(vista, "[data-cargar]", "click", (b) => {
    const a = f.actividades.find((x) => String(x.id) === b.dataset.cargar);
    ventana({
      titulo: `Entregar «${a.nombre}»`, intro: `Fecha límite: ${fecha(a.fecha_limite)}. ${a.dias < 0 ? "La entrega quedará marcada como fuera de plazo." : ""}`, boton: "Cargar evidencia",
      campos: [{ n: "archivo", t: "Archivo", tipo: "file", req: true, ancho: true, ayuda: "PDF, Word, Excel, PowerPoint, ZIP, PNG o JPG. Máximo 10 MB.", atr: 'accept=".pdf,.docx,.xlsx,.pptx,.zip,.png,.jpg,.jpeg"' },
        { n: "comentario", t: "Comentario para el revisor", tipo: "area" }],
      enviar: async (d, form) => {
        const datos = new FormData();
        datos.append("archivo", form.elements.archivo.files[0]);
        datos.append("comentario", d.comentario);
        await api.post(`/inscripciones/${f.id}/actividades/${a.id}/evidencias`, datos);
        avisar("Evidencia cargada. Está en revisión");
        recargar();
      },
    });
  });
  al(vista, "[data-responder]", "click", (b) => ventana({ titulo: "Responder a tu tutor", campos: [{ n: "respuesta", t: "Respuesta", tipo: "area", req: true }], boton: "Enviar respuesta",
    enviar: async (d) => { await api.put(`/seguimientos/${b.dataset.responder}/respuesta`, d); avisar("Respuesta enviada"); recargar(); } }));
  const caja = vista.querySelector("[data-oferta]");
  if (caja) pintarOferta(caja, oferta, recargar);
}

function verOferta(vista, oferta) {
  pintar(vista, html`<header class="cabeza"><div><h1>Hola, ${sesion.usuario.nombres}</h1><p>Elige la maestría a la que postulas. Puedes tener un solo proceso activo.</p></div></header><div data-oferta></div>`);
  pintarOferta(vista.querySelector("[data-oferta]"), oferta, () => verMiAvance(vista));
}

function pintarOferta(caja, oferta, alTerminar) {
  pintar(caja, oferta.length ? oferta.map((c) => html`<section class="bloque"><div class="titulo-fila"><div><h2>${c.programa}</h2>
    <p class="suave">${c.convocatoria}, del ${fecha(c.fecha_inicio)} al ${fecha(c.fecha_cierre)}</p></div><button class="principal" data-inscribir="${c.id}">Inscribirme</button></div>
    ${c.descripcion ? html`<p>${c.descripcion}</p>` : ""}<p>Cursos preparatorios: ${c.cursos.join(", ")}.</p>${c.requisitos ? html`<p class="suave">Requisitos: ${c.requisitos}</p>` : ""}</section>`)
    : html`<section class="bloque">${vacio("No hay convocatorias abiertas en este momento. Vuelve a revisar más adelante.")}</section>`);
  al(caja, "[data-inscribir]", "click", (b) => ejecutar(b, async () => { await api.post("/inscripciones", { convocatoria_id: Number(b.dataset.inscribir) }); alTerminar(); }, "Inscripción registrada"));
}

export async function verMiPerfil(vista) {
  const p = await api.get("/mi-perfil");
  pintar(vista, html`<header class="cabeza"><div><h1>Mis datos</h1><p>Tu correo de acceso es ${p.email}.</p></div></header>
    <form class="bloque" style="max-width:720px"><div class="campos">${camposPerfil(p).map(campo)}</div>
    <div class="acciones" style="margin-top:16px"><button class="principal">Guardar cambios</button></div></form>`);
  const form = vista.querySelector("form");
  form.onsubmit = (ev) => {
    ev.preventDefault();
    ejecutar(form.querySelector("button"), () => api.put("/mi-perfil", leer(form)), "Datos actualizados");
  };
}
