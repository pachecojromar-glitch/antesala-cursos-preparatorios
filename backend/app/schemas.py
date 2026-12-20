"""Validación de los datos que llegan a la API."""
import re
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator

Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=150)]
Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Codigo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=20,
                                          to_upper=True, pattern=r"^[A-Za-z0-9-]+$")]
Largo = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Porcentaje = Annotated[float, Field(gt=0, le=100)]
AvanceMinimo = Annotated[float, Field(ge=1, le=100)]


def validar_email(valor: str) -> str:
    valor = valor.strip().lower()
    if len(valor) > 120 or not re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)+", valor):
        raise ValueError("El correo no tiene un formato válido")
    return valor


def validar_clave(valor: str) -> str:
    if len(valor) < 8 or len(valor.encode()) > 72:
        raise ValueError("La contraseña debe tener entre 8 y 72 caracteres")
    if not re.search(r"[A-Za-z]", valor) or not re.search(r"\d", valor):
        raise ValueError("La contraseña debe tener letras y números")
    return valor


def validar_identificacion(valor: str) -> str:
    """Si son 10 dígitos se valida como cédula ecuatoriana (módulo 10); si no, como pasaporte."""
    valor = valor.strip().upper()
    if re.fullmatch(r"\d{10}", valor):
        suma = 0
        for i, d in enumerate(valor[:9]):
            n = int(d) * (2 if i % 2 == 0 else 1)
            suma += n - 9 if n > 9 else n
        provincia = int(valor[:2])
        if not (1 <= provincia <= 24 or provincia == 30) or (10 - suma % 10) % 10 != int(valor[9]):
            raise ValueError("La cédula no es válida")
    elif valor.isdigit() or not re.fullmatch(r"[A-Z0-9-]{5,20}", valor):
        raise ValueError("Ingresa una cédula de 10 dígitos o un pasaporte válido")
    return valor


Email = Annotated[str, AfterValidator(validar_email)]
Clave = Annotated[str, AfterValidator(validar_clave)]
Identificacion = Annotated[str, AfterValidator(validar_identificacion)]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- Acceso y usuarios ----------
class Login(Base):
    email: str = Field(max_length=120)
    clave: str = Field(max_length=200)


class Perfil(Base):
    nombres: Nombre
    apellidos: Nombre
    identificacion: Identificacion
    telefono: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 ]{7,18}$")]
    ciudad: Nombre
    direccion: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    titulo_grado: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    universidad: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""


class Registro(Perfil):
    email: Email
    clave: Clave
    acepta_datos: Literal[True]


class CambioClave(Base):
    actual: str = Field(max_length=200)
    nueva: Clave


class UsuarioNuevo(Base):
    nombres: Nombre
    apellidos: Nombre
    email: Email
    clave: Clave
    # Los postulantes se registran solos porque necesitan completar su ficha personal.
    rol: Literal["ADMINISTRADOR", "COORDINADOR", "TUTOR"]


class UsuarioEditar(Base):
    nombres: Nombre
    apellidos: Nombre
    activo: bool
    clave_nueva: Clave | None = None


class ParametroEditar(Base):
    valor: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


# ---------- Programas, convocatorias y cursos ----------
class ProgramaDatos(Base):
    codigo: Codigo
    nombre: Texto
    descripcion: Largo = ""
    requisitos: Largo = ""
    activo: bool = True


class CambioCoordinador(Base):
    coordinador_id: int


class RangoFechas(Base):
    fecha_inicio: date
    fecha_fin: date

    @model_validator(mode="after")
    def fechas_en_orden(self):
        if self.fecha_fin < self.fecha_inicio:
            raise ValueError("La fecha final no puede ser anterior a la fecha de inicio")
        return self


class ConvocatoriaDatos(Base):
    programa_id: int
    nombre: Nombre
    fecha_inicio: date
    fecha_cierre: date
    avance_minimo: AvanceMinimo = 80
    requisitos: Largo = ""
    activo: bool = True

    @model_validator(mode="after")
    def fechas_en_orden(self):
        if self.fecha_cierre < self.fecha_inicio:
            raise ValueError("La fecha de cierre no puede ser anterior a la de inicio")
        return self


class CursoAsociado(Base):
    curso_id: int
    ponderacion: Porcentaje


class CursosDeConvocatoria(Base):
    cursos: list[CursoAsociado] = Field(max_length=30)


class CursoDatos(RangoFechas):
    codigo: Codigo
    nombre: Texto
    descripcion: Largo = ""
    horas: int = Field(ge=1, le=1000)
    avance_minimo: AvanceMinimo = 70
    requisitos: Largo = ""
    activo: bool = True


class ActividadDatos(Base):
    tipo: Literal["ACTIVIDAD", "PROYECTO"]
    nombre: Texto
    descripcion: Largo = ""
    ponderacion: Porcentaje
    fecha_limite: date
    obligatoria: bool = True


# ---------- Proceso del postulante ----------
class InscripcionNueva(Base):
    convocatoria_id: int


class AsignarTutor(Base):
    tutor_id: int | None


class CambioEstado(Base):
    estado: Literal["EN_PROCESO", "APROBADO", "NO_APROBADO", "RETIRADO"]
    motivo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


class Revision(Base):
    estado: Literal["APROBADA", "RECHAZADA"]
    observaciones: Largo = ""

    @model_validator(mode="after")
    def motivo_si_rechaza(self):
        if self.estado == "RECHAZADA" and len(self.observaciones) < 5:
            raise ValueError("Para rechazar debes explicar el motivo en las observaciones")
        return self


class Respuesta(Base):
    respuesta: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=2000)]


class EstadoCaso(Base):
    estado_caso: Literal["ABIERTO", "EN_SEGUIMIENTO", "CERRADO"]
