"""Modelo de datos: cada clase es una tabla."""
from sqlalchemy import (DDL, Boolean, CheckConstraint, Column, Date, DateTime, Float,
                        ForeignKey, Integer, String, Text, UniqueConstraint, event)
from sqlalchemy.orm import relationship

from .database import Base
from .fechas import ahora

# ---------- Valores permitidos ----------
ROLES = ("ADMINISTRADOR", "COORDINADOR", "TUTOR", "POSTULANTE")
TIPOS_ACTIVIDAD = ("ACTIVIDAD", "PROYECTO")
ESTADOS_INSCRIPCION = ("EN_PROCESO", "APROBADO", "NO_APROBADO", "RETIRADO")
ESTADOS_EVIDENCIA = ("PENDIENTE", "APROBADA", "RECHAZADA")
TIPOS_CONTACTO = ("LLAMADA", "CORREO", "WHATSAPP", "VIDEOCONFERENCIA", "PRESENCIAL")
RESULTADOS_CONTACTO = ("EFECTIVO", "SIN_RESPUESTA", "REPROGRAMADO")
ESTADOS_CASO = ("ABIERTO", "EN_SEGUIMIENTO", "CERRADO")
ESTADOS_NOTIFICACION = ("PENDIENTE", "ENVIADA", "SIMULADA", "ERROR")


def permitido(columna, valores):
    """Restricción CHECK para que la base solo acepte los valores de la lista."""
    lista = ", ".join(f"'{v}'" for v in valores)
    return CheckConstraint(f"{columna} IN ({lista})", name=f"ck_{columna}_permitido")


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (permitido("rol", ROLES),)
    id = Column(Integer, primary_key=True)
    nombres = Column(String(80), nullable=False)
    apellidos = Column(String(80), nullable=False)
    email = Column(String(120), nullable=False, unique=True)
    clave_hash = Column(String(100), nullable=False)
    rol = Column(String(20), nullable=False)
    activo = Column(Boolean, nullable=False, default=True)
    intentos_fallidos = Column(Integer, nullable=False, default=0)
    bloqueado_hasta = Column(DateTime)
    ultimo_acceso = Column(DateTime)
    creado_en = Column(DateTime, nullable=False, default=ahora)
    postulante = relationship("Postulante", back_populates="usuario", uselist=False)

    @property
    def nombre_completo(self):
        return f"{self.nombres} {self.apellidos}"


class Postulante(Base):
    """Datos personales del postulante (relación 1 a 1 con usuarios)."""
    __tablename__ = "postulantes"
    id = Column(Integer, primary_key=True)
    usuario_id = Column(ForeignKey("usuarios.id"), nullable=False, unique=True)
    identificacion = Column(String(20), nullable=False, unique=True)
    telefono = Column(String(20))
    ciudad = Column(String(80))
    direccion = Column(String(200))
    titulo_grado = Column(String(120))
    universidad = Column(String(120))
    acepta_datos_en = Column(DateTime, nullable=False, default=ahora)
    usuario = relationship("Usuario", back_populates="postulante")
    inscripciones = relationship("Inscripcion", back_populates="postulante")


class Programa(Base):
    __tablename__ = "programas"
    id = Column(Integer, primary_key=True)
    codigo = Column(String(20), nullable=False, unique=True)
    nombre = Column(String(150), nullable=False)
    descripcion = Column(Text)
    requisitos = Column(Text)
    activo = Column(Boolean, nullable=False, default=True)
    coordinador_id = Column(ForeignKey("usuarios.id"), nullable=False, index=True)
    creado_en = Column(DateTime, nullable=False, default=ahora)
    coordinador = relationship("Usuario")
    convocatorias = relationship("Convocatoria", back_populates="programa")


class Convocatoria(Base):
    __tablename__ = "convocatorias"
    __table_args__ = (
        CheckConstraint("fecha_cierre >= fecha_inicio", name="ck_convocatoria_fechas"),
        CheckConstraint("avance_minimo BETWEEN 1 AND 100", name="ck_convocatoria_avance"),
        UniqueConstraint("programa_id", "nombre"),
    )
    id = Column(Integer, primary_key=True)
    programa_id = Column(ForeignKey("programas.id"), nullable=False, index=True)
    nombre = Column(String(80), nullable=False)
    fecha_inicio = Column(Date, nullable=False)
    fecha_cierre = Column(Date, nullable=False)
    avance_minimo = Column(Float, nullable=False, default=80)   # % para aprobar
    requisitos = Column(Text)
    activo = Column(Boolean, nullable=False, default=True)
    programa = relationship("Programa", back_populates="convocatorias")
    cursos = relationship("ConvocatoriaCurso", back_populates="convocatoria",
                          cascade="all, delete-orphan")
    inscripciones = relationship("Inscripcion", back_populates="convocatoria")


class Curso(Base):
    __tablename__ = "cursos"
    __table_args__ = (
        CheckConstraint("fecha_fin >= fecha_inicio", name="ck_curso_fechas"),
        CheckConstraint("avance_minimo BETWEEN 1 AND 100", name="ck_curso_avance"),
    )
    id = Column(Integer, primary_key=True)
    codigo = Column(String(20), nullable=False, unique=True)
    nombre = Column(String(150), nullable=False)
    descripcion = Column(Text)
    horas = Column(Integer, nullable=False, default=20)
    fecha_inicio = Column(Date, nullable=False)
    fecha_fin = Column(Date, nullable=False)
    avance_minimo = Column(Float, nullable=False, default=70)   # % para aprobar el curso
    requisitos = Column(Text)
    activo = Column(Boolean, nullable=False, default=True)
    coordinador_id = Column(ForeignKey("usuarios.id"), nullable=False, index=True)
    actividades = relationship("Actividad", back_populates="curso",
                               order_by="Actividad.fecha_limite, Actividad.id")
    convocatorias = relationship("ConvocatoriaCurso", back_populates="curso")


class ConvocatoriaCurso(Base):
    """Tabla intermedia: qué cursos tiene cada convocatoria y cuánto pesan."""
    __tablename__ = "convocatoria_curso"
    __table_args__ = (CheckConstraint("ponderacion > 0 AND ponderacion <= 100",
                                      name="ck_conv_curso_ponderacion"),)
    convocatoria_id = Column(ForeignKey("convocatorias.id"), primary_key=True)
    curso_id = Column(ForeignKey("cursos.id"), primary_key=True)
    ponderacion = Column(Float, nullable=False)
    convocatoria = relationship("Convocatoria", back_populates="cursos")
    curso = relationship("Curso", back_populates="convocatorias")


class Actividad(Base):
    __tablename__ = "actividades"
    __table_args__ = (
        permitido("tipo", TIPOS_ACTIVIDAD),
        CheckConstraint("ponderacion > 0 AND ponderacion <= 100", name="ck_act_ponderacion"),
    )
    id = Column(Integer, primary_key=True)
    curso_id = Column(ForeignKey("cursos.id"), nullable=False, index=True)
    tipo = Column(String(20), nullable=False, default="ACTIVIDAD")
    nombre = Column(String(150), nullable=False)
    descripcion = Column(Text)
    ponderacion = Column(Float, nullable=False)
    fecha_limite = Column(Date, nullable=False, index=True)
    obligatoria = Column(Boolean, nullable=False, default=True)
    creado_en = Column(DateTime, nullable=False, default=ahora)
    curso = relationship("Curso", back_populates="actividades")


class Inscripcion(Base):
    """Un postulante dentro de una convocatoria. Es el centro del seguimiento."""
    __tablename__ = "inscripciones"
    __table_args__ = (
        permitido("estado", ESTADOS_INSCRIPCION),
        UniqueConstraint("postulante_id", "convocatoria_id"),
    )
    id = Column(Integer, primary_key=True)
    postulante_id = Column(ForeignKey("postulantes.id"), nullable=False, index=True)
    convocatoria_id = Column(ForeignKey("convocatorias.id"), nullable=False, index=True)
    tutor_id = Column(ForeignKey("usuarios.id"), index=True)
    fecha_inscripcion = Column(DateTime, nullable=False, default=ahora)
    estado = Column(String(20), nullable=False, default="EN_PROCESO")
    ultimo_riesgo = Column(String(10))      # sirve para detectar cuándo cambia el nivel
    postulante = relationship("Postulante", back_populates="inscripciones")
    convocatoria = relationship("Convocatoria", back_populates="inscripciones")
    tutor = relationship("Usuario")
    evidencias = relationship("Evidencia", back_populates="inscripcion", order_by="Evidencia.id")
    seguimientos = relationship("Seguimiento", back_populates="inscripcion",
                                order_by="Seguimiento.numero")


class Evidencia(Base):
    """Archivo entregado. Si se rechaza, la nueva entrega es otra fila con versión + 1."""
    __tablename__ = "evidencias"
    __table_args__ = (
        permitido("estado", ESTADOS_EVIDENCIA),
        UniqueConstraint("inscripcion_id", "actividad_id", "version"),
    )
    id = Column(Integer, primary_key=True)
    inscripcion_id = Column(ForeignKey("inscripciones.id"), nullable=False, index=True)
    actividad_id = Column(ForeignKey("actividades.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False, default=1)
    archivo_nombre = Column(String(200), nullable=False)        # nombre original
    archivo_guardado = Column(String(60), nullable=False, unique=True)  # nombre interno
    archivo_tamano = Column(Integer, nullable=False)
    archivo_sha256 = Column(String(64), nullable=False)         # huella para verificar integridad
    comentario = Column(Text)
    fecha_carga = Column(DateTime, nullable=False, default=ahora)
    estado = Column(String(20), nullable=False, default="PENDIENTE")
    observaciones = Column(Text)
    revisor_id = Column(ForeignKey("usuarios.id"))
    fecha_revision = Column(DateTime)
    inscripcion = relationship("Inscripcion", back_populates="evidencias")
    actividad = relationship("Actividad")
    revisor = relationship("Usuario")


class Seguimiento(Base):
    __tablename__ = "seguimientos"
    __table_args__ = (
        permitido("tipo_contacto", TIPOS_CONTACTO),
        permitido("resultado", RESULTADOS_CONTACTO),
        permitido("estado_caso", ESTADOS_CASO),
        UniqueConstraint("inscripcion_id", "numero"),
    )
    id = Column(Integer, primary_key=True)
    inscripcion_id = Column(ForeignKey("inscripciones.id"), nullable=False, index=True)
    numero = Column(Integer, nullable=False)        # 1, 2, 3... por cada postulante
    fecha_hora = Column(DateTime, nullable=False, default=ahora)
    tutor_id = Column(ForeignKey("usuarios.id"), nullable=False, index=True)
    tipo_contacto = Column(String(20), nullable=False)
    resultado = Column(String(20), nullable=False)
    observaciones = Column(Text, nullable=False)
    compromisos = Column(Text)
    recomendaciones = Column(Text)
    proxima_accion = Column(Text)
    fecha_proxima = Column(Date)
    respuesta_postulante = Column(Text)
    fecha_respuesta = Column(DateTime)
    estado_caso = Column(String(20), nullable=False, default="ABIERTO")
    archivo_nombre = Column(String(200))
    archivo_guardado = Column(String(60), unique=True)
    inscripcion = relationship("Inscripcion", back_populates="seguimientos")
    tutor = relationship("Usuario")


class Notificacion(Base):
    """Cola de correos. La columna 'clave' es única: así no se repite una alerta."""
    __tablename__ = "notificaciones"
    __table_args__ = (permitido("estado", ESTADOS_NOTIFICACION),)
    id = Column(Integer, primary_key=True)
    clave = Column(String(150), nullable=False, unique=True)
    tipo = Column(String(30), nullable=False)
    usuario_id = Column(ForeignKey("usuarios.id"), nullable=False, index=True)
    inscripcion_id = Column(ForeignKey("inscripciones.id"), index=True)
    asunto = Column(String(250), nullable=False)
    cuerpo = Column(Text, nullable=False)
    estado = Column(String(20), nullable=False, default="PENDIENTE")
    intentos = Column(Integer, nullable=False, default=0)
    error = Column(Text)
    creada_en = Column(DateTime, nullable=False, default=ahora)
    enviada_en = Column(DateTime)
    leida = Column(Boolean, nullable=False, default=False)
    usuario = relationship("Usuario")


class Bitacora(Base):
    """Auditoría: quién hizo qué y cuándo. Solo se puede insertar."""
    __tablename__ = "bitacora"
    id = Column(Integer, primary_key=True)
    fecha_hora = Column(DateTime, nullable=False, default=ahora, index=True)
    usuario_id = Column(ForeignKey("usuarios.id"), index=True)   # vacío = lo hizo el sistema
    accion = Column(String(40), nullable=False, index=True)
    entidad = Column(String(40), nullable=False)
    entidad_id = Column(Integer)
    inscripcion_id = Column(ForeignKey("inscripciones.id"), index=True)
    detalle = Column(Text, nullable=False)
    ip = Column(String(45))
    usuario = relationship("Usuario")


class Parametro(Base):
    """Criterios de riesgo y alertas que el administrador puede cambiar."""
    __tablename__ = "parametros"
    clave = Column(String(50), primary_key=True)
    valor = Column(String(100), nullable=False)
    descripcion = Column(String(250), nullable=False)


# ---------- La bitácora no se puede modificar ni borrar (lo impide la propia base) ----------
for _op in ("UPDATE", "DELETE"):
    event.listen(Bitacora.__table__, "after_create", DDL(
        f"CREATE TRIGGER bitacora_sin_{_op.lower()} BEFORE {_op} ON bitacora "
        "BEGIN SELECT RAISE(ABORT, 'La bitacora es de solo lectura'); END"
    ).execute_if(dialect="sqlite"))

event.listen(Bitacora.__table__, "after_create", DDL("""
CREATE OR REPLACE FUNCTION bitacora_solo_lectura() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'La bitacora es de solo lectura'; END;
$$ LANGUAGE plpgsql""").execute_if(dialect="postgresql"))
event.listen(Bitacora.__table__, "after_create", DDL(
    "CREATE TRIGGER bitacora_protegida BEFORE UPDATE OR DELETE ON bitacora "
    "FOR EACH ROW EXECUTE FUNCTION bitacora_solo_lectura()"
).execute_if(dialect="postgresql"))
