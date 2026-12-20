// Usuarios, criterios de riesgo y bitácora (solo administrador).
import { api, sesion } from "../api.js";
import { al, avisar, fechaHora, html, opciones, pintar, tabla, texto, ventana } from "../ui.js";

export async function verUsuarios(vista) {
  const usuarios = await api.get("/usuarios");
  const recargar = () => verUsuarios(vista);
  pintar(vista, html`<header class="cabeza"><div><h1>Usuarios</h1><p>Los postulantes crean su propia cuenta. Aquí se crean las del equipo.</p></div>
    <button class="principal" data-nuevo>Crear usuario</button></header>
    <section class="bloque"><div class="filtros"><label>Rol<select data-rol><option value="">Todos</option>
      ${opciones("ADMINISTRADOR", "COORDINADOR", "TUTOR", "POSTULANTE").map(([v, t]) => html`<option value="${v}">${t}</option>`)}</select></label></div><div data-lista></div></section>`);
  const rol = vista.querySelector("[data-rol]");
  const mostrar = () => {
    const caja = vista.querySelector("[data-lista]");
    pintar(caja, tabla(["Nombre", "Correo", "Rol", "Último ingreso", "Cuenta", "Acciones"], usuarios.filter((u) => !rol.value || u.rol === rol.value).map((u) => ({
      celdas: [html`<strong>${u.nombre}</strong>`, u.email, texto(u.rol), fechaHora(u.ultimo_acceso) || "Nunca", u.activo ? "Activa" : "Desactivada", html`<button data-editar="${u.id}">Editar</button>`] }))));
    al(caja, "[data-editar]", "click", (b) => {
      const u = usuarios.find((x) => String(x.id) === b.dataset.editar);
      ventana({ titulo: `Editar a ${u.nombre}`, boton: "Guardar cambios",
        campos: [{ n: "nombres", t: "Nombres", v: u.nombres, req: true }, { n: "apellidos", t: "Apellidos", v: u.apellidos, req: true },
          { n: "clave_nueva", t: "Contraseña nueva", tipo: "password", ancho: true, ayuda: "Déjala vacía para no cambiarla.", atr: 'autocomplete="new-password"' },
          ...(u.id === sesion.usuario.id ? [] : [{ n: "activo", t: "Cuenta activa", tipo: "marca", v: u.activo }])],
        enviar: async (d) => { await api.put(`/usuarios/${u.id}`, { activo: true, ...d, clave_nueva: d.clave_nueva || null }); avisar("Usuario actualizado"); recargar(); } });
    });
  };
  rol.onchange = mostrar;
  mostrar();
  vista.querySelector("[data-nuevo]").onclick = () => ventana({
    titulo: "Crear usuario", boton: "Crear usuario",
    campos: [{ n: "nombres", t: "Nombres", req: true }, { n: "apellidos", t: "Apellidos", req: true }, { n: "email", t: "Correo", tipo: "email", req: true },
      { n: "rol", t: "Rol", op: opciones("TUTOR", "COORDINADOR", "ADMINISTRADOR") },
      { n: "clave", t: "Contraseña temporal", tipo: "password", req: true, ancho: true, ayuda: "8 caracteres o más, con letras y números.", atr: 'autocomplete="new-password"' }],
    enviar: async (d) => { await api.post("/usuarios", d); avisar("Usuario creado"); recargar(); },
  });
}

export async function verParametros(vista) {
  const lista = await api.get("/parametros");
  pintar(vista, html`<header class="cabeza"><div><h1>Riesgo y alertas</h1><p>Criterios del semáforo y días de aviso. Los cambios se aplican de inmediato.</p></div></header>
    <section class="bloque">${tabla(["Criterio", "Valor", "Acciones"], lista.map((p) => ({
      celdas: [p.descripcion, html`<strong>${p.valor.replaceAll(",", ", ")}</strong>`, html`<button data-editar="${p.clave}">Editar</button>`] })))}</section>
    <section class="bloque"><h2>Cómo se decide el color</h2><p>Basta un criterio de riesgo alto para que el postulante quede en alto. Si no cumple ninguno, se revisan los de riesgo medio. Si tampoco cumple esos, queda en bajo.</p></section>`);
  al(vista, "[data-editar]", "click", (b) => {
    const p = lista.find((x) => x.clave === b.dataset.editar);
    ventana({ titulo: "Editar criterio", intro: p.descripcion, campos: [{ n: "valor", t: "Valor", v: p.valor, req: true, ancho: true, ayuda: p.clave === "ALERTA_DIAS" ? "Números separados por comas." : "Un número entero." }],
      enviar: async (d) => { await api.put(`/parametros/${p.clave}`, d); avisar("Criterio actualizado"); verParametros(vista); } });
  });
}

export async function verBitacora(vista) {
  let pagina = 1;
  pintar(vista, html`<header class="cabeza"><div><h1>Bitácora</h1><p>Registro de todas las acciones. Nadie puede modificarlo ni borrarlo.</p></div></header>
    <section class="bloque"><div class="filtros"><label>Buscar<input type="search" name="buscar" placeholder="Correo o detalle"></label>
      <label>Acción<select name="accion"><option value="">Todas</option></select></label></div><div data-lista></div>
      <div class="acciones" style="margin-top:12px"><button data-mover="-1">Anterior</button><button data-mover="1">Siguiente</button><span class="suave" data-pagina></span></div></section>`);
  const buscar = vista.querySelector("[name=buscar]");
  const accion = vista.querySelector("[name=accion]");
  const leible = (a) => { const t = a.replaceAll("_", " ").toLowerCase().replace(/cion\b/, "ción"); return t[0].toUpperCase() + t.slice(1); };
  const mostrar = async () => {
    const r = await api.get(`/bitacora?${new URLSearchParams({ buscar: buscar.value, accion: accion.value, pagina })}`);
    if (accion.options.length === 1) r.acciones.forEach((a) => accion.add(new Option(leible(a), a)));
    const paginas = Math.max(1, Math.ceil(r.total / 50));
    pintar(vista.querySelector("[data-lista]"), tabla(["Fecha y hora", "Usuario", "Acción", "Detalle", "IP"], r.filas.map((b) => ({
      celdas: [fechaHora(b.fecha_hora), html`${b.usuario}${b.rol ? html`<br><span class="suave chico">${texto(b.rol)}</span>` : ""}`, leible(b.accion), b.detalle, b.ip || "No aplica"] }))));
    vista.querySelector("[data-pagina]").textContent = `Página ${pagina} de ${paginas}, ${r.total} registros`;
    vista.querySelector("[data-mover='-1']").disabled = pagina <= 1;
    vista.querySelector("[data-mover='1']").disabled = pagina >= paginas;
  };
  const intentar = () => mostrar().catch((e) => avisar(e.message, true));
  buscar.onchange = accion.onchange = () => { pagina = 1; intentar(); };
  al(vista, "[data-mover]", "click", (b) => { pagina += Number(b.dataset.mover); intentar(); });
  await mostrar();
}
