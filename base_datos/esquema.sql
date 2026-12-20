--
-- PostgreSQL database dump
--

-- Dumped from database version 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)
-- Dumped by pg_dump version 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)

--
-- Name: bitacora_solo_lectura(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.bitacora_solo_lectura() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN RAISE EXCEPTION 'La bitacora es de solo lectura'; END;
$$;

--
-- Name: actividades; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.actividades (
    id integer NOT NULL,
    curso_id integer NOT NULL,
    tipo character varying(20) NOT NULL,
    nombre character varying(150) NOT NULL,
    descripcion text,
    ponderacion double precision NOT NULL,
    fecha_limite date NOT NULL,
    obligatoria boolean NOT NULL,
    creado_en timestamp without time zone NOT NULL,
    CONSTRAINT ck_act_ponderacion CHECK (((ponderacion > (0)::double precision) AND (ponderacion <= (100)::double precision))),
    CONSTRAINT ck_tipo_permitido CHECK (((tipo)::text = ANY ((ARRAY['ACTIVIDAD'::character varying, 'PROYECTO'::character varying])::text[])))
);

--
-- Name: actividades_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.actividades_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: actividades_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.actividades_id_seq OWNED BY public.actividades.id;

--
-- Name: bitacora; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bitacora (
    id integer NOT NULL,
    fecha_hora timestamp without time zone NOT NULL,
    usuario_id integer,
    accion character varying(40) NOT NULL,
    entidad character varying(40) NOT NULL,
    entidad_id integer,
    inscripcion_id integer,
    detalle text NOT NULL,
    ip character varying(45)
);

--
-- Name: bitacora_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bitacora_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: bitacora_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bitacora_id_seq OWNED BY public.bitacora.id;

--
-- Name: convocatoria_curso; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.convocatoria_curso (
    convocatoria_id integer NOT NULL,
    curso_id integer NOT NULL,
    ponderacion double precision NOT NULL,
    CONSTRAINT ck_conv_curso_ponderacion CHECK (((ponderacion > (0)::double precision) AND (ponderacion <= (100)::double precision)))
);

--
-- Name: convocatorias; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.convocatorias (
    id integer NOT NULL,
    programa_id integer NOT NULL,
    nombre character varying(80) NOT NULL,
    fecha_inicio date NOT NULL,
    fecha_cierre date NOT NULL,
    avance_minimo double precision NOT NULL,
    requisitos text,
    activo boolean NOT NULL,
    CONSTRAINT ck_convocatoria_avance CHECK (((avance_minimo >= (1)::double precision) AND (avance_minimo <= (100)::double precision))),
    CONSTRAINT ck_convocatoria_fechas CHECK ((fecha_cierre >= fecha_inicio))
);

--
-- Name: convocatorias_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.convocatorias_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: convocatorias_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.convocatorias_id_seq OWNED BY public.convocatorias.id;

--
-- Name: cursos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.cursos (
    id integer NOT NULL,
    codigo character varying(20) NOT NULL,
    nombre character varying(150) NOT NULL,
    descripcion text,
    horas integer NOT NULL,
    fecha_inicio date NOT NULL,
    fecha_fin date NOT NULL,
    avance_minimo double precision NOT NULL,
    requisitos text,
    activo boolean NOT NULL,
    coordinador_id integer NOT NULL,
    CONSTRAINT ck_curso_avance CHECK (((avance_minimo >= (1)::double precision) AND (avance_minimo <= (100)::double precision))),
    CONSTRAINT ck_curso_fechas CHECK ((fecha_fin >= fecha_inicio))
);

--
-- Name: cursos_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.cursos_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: cursos_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.cursos_id_seq OWNED BY public.cursos.id;

--
-- Name: evidencias; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.evidencias (
    id integer NOT NULL,
    inscripcion_id integer NOT NULL,
    actividad_id integer NOT NULL,
    version integer NOT NULL,
    archivo_nombre character varying(200) NOT NULL,
    archivo_guardado character varying(60) NOT NULL,
    archivo_tamano integer NOT NULL,
    archivo_sha256 character varying(64) NOT NULL,
    comentario text,
    fecha_carga timestamp without time zone NOT NULL,
    estado character varying(20) NOT NULL,
    observaciones text,
    revisor_id integer,
    fecha_revision timestamp without time zone,
    CONSTRAINT ck_estado_permitido CHECK (((estado)::text = ANY ((ARRAY['PENDIENTE'::character varying, 'APROBADA'::character varying, 'RECHAZADA'::character varying])::text[])))
);

--
-- Name: evidencias_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.evidencias_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: evidencias_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.evidencias_id_seq OWNED BY public.evidencias.id;

--
-- Name: inscripciones; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.inscripciones (
    id integer NOT NULL,
    postulante_id integer NOT NULL,
    convocatoria_id integer NOT NULL,
    tutor_id integer,
    fecha_inscripcion timestamp without time zone NOT NULL,
    estado character varying(20) NOT NULL,
    ultimo_riesgo character varying(10),
    CONSTRAINT ck_estado_permitido CHECK (((estado)::text = ANY ((ARRAY['EN_PROCESO'::character varying, 'APROBADO'::character varying, 'NO_APROBADO'::character varying, 'RETIRADO'::character varying])::text[])))
);

--
-- Name: inscripciones_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.inscripciones_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: inscripciones_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.inscripciones_id_seq OWNED BY public.inscripciones.id;

--
-- Name: notificaciones; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notificaciones (
    id integer NOT NULL,
    clave character varying(150) NOT NULL,
    tipo character varying(30) NOT NULL,
    usuario_id integer NOT NULL,
    inscripcion_id integer,
    asunto character varying(250) NOT NULL,
    cuerpo text NOT NULL,
    estado character varying(20) NOT NULL,
    intentos integer NOT NULL,
    error text,
    creada_en timestamp without time zone NOT NULL,
    enviada_en timestamp without time zone,
    leida boolean NOT NULL,
    CONSTRAINT ck_estado_permitido CHECK (((estado)::text = ANY ((ARRAY['PENDIENTE'::character varying, 'ENVIADA'::character varying, 'SIMULADA'::character varying, 'ERROR'::character varying])::text[])))
);

--
-- Name: notificaciones_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.notificaciones_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: notificaciones_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.notificaciones_id_seq OWNED BY public.notificaciones.id;

--
-- Name: parametros; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.parametros (
    clave character varying(50) NOT NULL,
    valor character varying(100) NOT NULL,
    descripcion character varying(250) NOT NULL
);

--
-- Name: postulantes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.postulantes (
    id integer NOT NULL,
    usuario_id integer NOT NULL,
    identificacion character varying(20) NOT NULL,
    telefono character varying(20),
    ciudad character varying(80),
    direccion character varying(200),
    titulo_grado character varying(120),
    universidad character varying(120),
    acepta_datos_en timestamp without time zone NOT NULL
);

--
-- Name: postulantes_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.postulantes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: postulantes_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.postulantes_id_seq OWNED BY public.postulantes.id;

--
-- Name: programas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.programas (
    id integer NOT NULL,
    codigo character varying(20) NOT NULL,
    nombre character varying(150) NOT NULL,
    descripcion text,
    requisitos text,
    activo boolean NOT NULL,
    coordinador_id integer NOT NULL,
    creado_en timestamp without time zone NOT NULL
);

--
-- Name: programas_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.programas_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: programas_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.programas_id_seq OWNED BY public.programas.id;

--
-- Name: seguimientos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.seguimientos (
    id integer NOT NULL,
    inscripcion_id integer NOT NULL,
    numero integer NOT NULL,
    fecha_hora timestamp without time zone NOT NULL,
    tutor_id integer NOT NULL,
    tipo_contacto character varying(20) NOT NULL,
    resultado character varying(20) NOT NULL,
    observaciones text NOT NULL,
    compromisos text,
    recomendaciones text,
    proxima_accion text,
    fecha_proxima date,
    respuesta_postulante text,
    fecha_respuesta timestamp without time zone,
    estado_caso character varying(20) NOT NULL,
    archivo_nombre character varying(200),
    archivo_guardado character varying(60),
    CONSTRAINT ck_estado_caso_permitido CHECK (((estado_caso)::text = ANY ((ARRAY['ABIERTO'::character varying, 'EN_SEGUIMIENTO'::character varying, 'CERRADO'::character varying])::text[]))),
    CONSTRAINT ck_resultado_permitido CHECK (((resultado)::text = ANY ((ARRAY['EFECTIVO'::character varying, 'SIN_RESPUESTA'::character varying, 'REPROGRAMADO'::character varying])::text[]))),
    CONSTRAINT ck_tipo_contacto_permitido CHECK (((tipo_contacto)::text = ANY ((ARRAY['LLAMADA'::character varying, 'CORREO'::character varying, 'WHATSAPP'::character varying, 'VIDEOCONFERENCIA'::character varying, 'PRESENCIAL'::character varying])::text[])))
);

--
-- Name: seguimientos_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.seguimientos_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: seguimientos_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.seguimientos_id_seq OWNED BY public.seguimientos.id;

--
-- Name: usuarios; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.usuarios (
    id integer NOT NULL,
    nombres character varying(80) NOT NULL,
    apellidos character varying(80) NOT NULL,
    email character varying(120) NOT NULL,
    clave_hash character varying(100) NOT NULL,
    rol character varying(20) NOT NULL,
    activo boolean NOT NULL,
    intentos_fallidos integer NOT NULL,
    bloqueado_hasta timestamp without time zone,
    ultimo_acceso timestamp without time zone,
    creado_en timestamp without time zone NOT NULL,
    CONSTRAINT ck_rol_permitido CHECK (((rol)::text = ANY ((ARRAY['ADMINISTRADOR'::character varying, 'COORDINADOR'::character varying, 'TUTOR'::character varying, 'POSTULANTE'::character varying])::text[])))
);

--
-- Name: usuarios_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.usuarios_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: usuarios_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.usuarios_id_seq OWNED BY public.usuarios.id;

--
-- Name: actividades id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.actividades ALTER COLUMN id SET DEFAULT nextval('public.actividades_id_seq'::regclass);

--
-- Name: bitacora id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bitacora ALTER COLUMN id SET DEFAULT nextval('public.bitacora_id_seq'::regclass);

--
-- Name: convocatorias id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.convocatorias ALTER COLUMN id SET DEFAULT nextval('public.convocatorias_id_seq'::regclass);

--
-- Name: cursos id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cursos ALTER COLUMN id SET DEFAULT nextval('public.cursos_id_seq'::regclass);

--
-- Name: evidencias id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.evidencias ALTER COLUMN id SET DEFAULT nextval('public.evidencias_id_seq'::regclass);

--
-- Name: inscripciones id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inscripciones ALTER COLUMN id SET DEFAULT nextval('public.inscripciones_id_seq'::regclass);

--
-- Name: notificaciones id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificaciones ALTER COLUMN id SET DEFAULT nextval('public.notificaciones_id_seq'::regclass);

--
-- Name: postulantes id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.postulantes ALTER COLUMN id SET DEFAULT nextval('public.postulantes_id_seq'::regclass);

--
-- Name: programas id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.programas ALTER COLUMN id SET DEFAULT nextval('public.programas_id_seq'::regclass);

--
-- Name: seguimientos id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.seguimientos ALTER COLUMN id SET DEFAULT nextval('public.seguimientos_id_seq'::regclass);

--
-- Name: usuarios id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios ALTER COLUMN id SET DEFAULT nextval('public.usuarios_id_seq'::regclass);

--
-- Name: actividades actividades_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.actividades
    ADD CONSTRAINT actividades_pkey PRIMARY KEY (id);

--
-- Name: bitacora bitacora_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bitacora
    ADD CONSTRAINT bitacora_pkey PRIMARY KEY (id);

--
-- Name: convocatoria_curso convocatoria_curso_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.convocatoria_curso
    ADD CONSTRAINT convocatoria_curso_pkey PRIMARY KEY (convocatoria_id, curso_id);

--
-- Name: convocatorias convocatorias_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.convocatorias
    ADD CONSTRAINT convocatorias_pkey PRIMARY KEY (id);

--
-- Name: convocatorias convocatorias_programa_id_nombre_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.convocatorias
    ADD CONSTRAINT convocatorias_programa_id_nombre_key UNIQUE (programa_id, nombre);

--
-- Name: cursos cursos_codigo_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cursos
    ADD CONSTRAINT cursos_codigo_key UNIQUE (codigo);

--
-- Name: cursos cursos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cursos
    ADD CONSTRAINT cursos_pkey PRIMARY KEY (id);

--
-- Name: evidencias evidencias_archivo_guardado_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.evidencias
    ADD CONSTRAINT evidencias_archivo_guardado_key UNIQUE (archivo_guardado);

--
-- Name: evidencias evidencias_inscripcion_id_actividad_id_version_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.evidencias
    ADD CONSTRAINT evidencias_inscripcion_id_actividad_id_version_key UNIQUE (inscripcion_id, actividad_id, version);

--
-- Name: evidencias evidencias_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.evidencias
    ADD CONSTRAINT evidencias_pkey PRIMARY KEY (id);

--
-- Name: inscripciones inscripciones_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inscripciones
    ADD CONSTRAINT inscripciones_pkey PRIMARY KEY (id);

--
-- Name: inscripciones inscripciones_postulante_id_convocatoria_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inscripciones
    ADD CONSTRAINT inscripciones_postulante_id_convocatoria_id_key UNIQUE (postulante_id, convocatoria_id);

--
-- Name: notificaciones notificaciones_clave_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificaciones
    ADD CONSTRAINT notificaciones_clave_key UNIQUE (clave);

--
-- Name: notificaciones notificaciones_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificaciones
    ADD CONSTRAINT notificaciones_pkey PRIMARY KEY (id);

--
-- Name: parametros parametros_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.parametros
    ADD CONSTRAINT parametros_pkey PRIMARY KEY (clave);

--
-- Name: postulantes postulantes_identificacion_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.postulantes
    ADD CONSTRAINT postulantes_identificacion_key UNIQUE (identificacion);

--
-- Name: postulantes postulantes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.postulantes
    ADD CONSTRAINT postulantes_pkey PRIMARY KEY (id);

--
-- Name: postulantes postulantes_usuario_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.postulantes
    ADD CONSTRAINT postulantes_usuario_id_key UNIQUE (usuario_id);

--
-- Name: programas programas_codigo_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.programas
    ADD CONSTRAINT programas_codigo_key UNIQUE (codigo);

--
-- Name: programas programas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.programas
    ADD CONSTRAINT programas_pkey PRIMARY KEY (id);

--
-- Name: seguimientos seguimientos_archivo_guardado_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.seguimientos
    ADD CONSTRAINT seguimientos_archivo_guardado_key UNIQUE (archivo_guardado);

--
-- Name: seguimientos seguimientos_inscripcion_id_numero_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.seguimientos
    ADD CONSTRAINT seguimientos_inscripcion_id_numero_key UNIQUE (inscripcion_id, numero);

--
-- Name: seguimientos seguimientos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.seguimientos
    ADD CONSTRAINT seguimientos_pkey PRIMARY KEY (id);

--
-- Name: usuarios usuarios_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT usuarios_email_key UNIQUE (email);

--
-- Name: usuarios usuarios_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT usuarios_pkey PRIMARY KEY (id);

--
-- Name: ix_actividades_curso_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_actividades_curso_id ON public.actividades USING btree (curso_id);

--
-- Name: ix_actividades_fecha_limite; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_actividades_fecha_limite ON public.actividades USING btree (fecha_limite);

--
-- Name: ix_bitacora_accion; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_bitacora_accion ON public.bitacora USING btree (accion);

--
-- Name: ix_bitacora_fecha_hora; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_bitacora_fecha_hora ON public.bitacora USING btree (fecha_hora);

--
-- Name: ix_bitacora_inscripcion_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_bitacora_inscripcion_id ON public.bitacora USING btree (inscripcion_id);

--
-- Name: ix_bitacora_usuario_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_bitacora_usuario_id ON public.bitacora USING btree (usuario_id);

--
-- Name: ix_convocatorias_programa_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_convocatorias_programa_id ON public.convocatorias USING btree (programa_id);

--
-- Name: ix_cursos_coordinador_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_cursos_coordinador_id ON public.cursos USING btree (coordinador_id);

--
-- Name: ix_evidencias_actividad_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_evidencias_actividad_id ON public.evidencias USING btree (actividad_id);

--
-- Name: ix_evidencias_inscripcion_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_evidencias_inscripcion_id ON public.evidencias USING btree (inscripcion_id);

--
-- Name: ix_inscripciones_convocatoria_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_inscripciones_convocatoria_id ON public.inscripciones USING btree (convocatoria_id);

--
-- Name: ix_inscripciones_postulante_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_inscripciones_postulante_id ON public.inscripciones USING btree (postulante_id);

--
-- Name: ix_inscripciones_tutor_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_inscripciones_tutor_id ON public.inscripciones USING btree (tutor_id);

--
-- Name: ix_notificaciones_inscripcion_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notificaciones_inscripcion_id ON public.notificaciones USING btree (inscripcion_id);

--
-- Name: ix_notificaciones_usuario_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notificaciones_usuario_id ON public.notificaciones USING btree (usuario_id);

--
-- Name: ix_programas_coordinador_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_programas_coordinador_id ON public.programas USING btree (coordinador_id);

--
-- Name: ix_seguimientos_inscripcion_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_seguimientos_inscripcion_id ON public.seguimientos USING btree (inscripcion_id);

--
-- Name: ix_seguimientos_tutor_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_seguimientos_tutor_id ON public.seguimientos USING btree (tutor_id);

--
-- Name: bitacora bitacora_protegida; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER bitacora_protegida BEFORE DELETE OR UPDATE ON public.bitacora FOR EACH ROW EXECUTE FUNCTION public.bitacora_solo_lectura();

--
-- Name: actividades actividades_curso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.actividades
    ADD CONSTRAINT actividades_curso_id_fkey FOREIGN KEY (curso_id) REFERENCES public.cursos(id);

--
-- Name: bitacora bitacora_inscripcion_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bitacora
    ADD CONSTRAINT bitacora_inscripcion_id_fkey FOREIGN KEY (inscripcion_id) REFERENCES public.inscripciones(id);

--
-- Name: bitacora bitacora_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bitacora
    ADD CONSTRAINT bitacora_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id);

--
-- Name: convocatoria_curso convocatoria_curso_convocatoria_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.convocatoria_curso
    ADD CONSTRAINT convocatoria_curso_convocatoria_id_fkey FOREIGN KEY (convocatoria_id) REFERENCES public.convocatorias(id);

--
-- Name: convocatoria_curso convocatoria_curso_curso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.convocatoria_curso
    ADD CONSTRAINT convocatoria_curso_curso_id_fkey FOREIGN KEY (curso_id) REFERENCES public.cursos(id);

--
-- Name: convocatorias convocatorias_programa_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.convocatorias
    ADD CONSTRAINT convocatorias_programa_id_fkey FOREIGN KEY (programa_id) REFERENCES public.programas(id);

--
-- Name: cursos cursos_coordinador_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cursos
    ADD CONSTRAINT cursos_coordinador_id_fkey FOREIGN KEY (coordinador_id) REFERENCES public.usuarios(id);

--
-- Name: evidencias evidencias_actividad_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.evidencias
    ADD CONSTRAINT evidencias_actividad_id_fkey FOREIGN KEY (actividad_id) REFERENCES public.actividades(id);

--
-- Name: evidencias evidencias_inscripcion_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.evidencias
    ADD CONSTRAINT evidencias_inscripcion_id_fkey FOREIGN KEY (inscripcion_id) REFERENCES public.inscripciones(id);

--
-- Name: evidencias evidencias_revisor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.evidencias
    ADD CONSTRAINT evidencias_revisor_id_fkey FOREIGN KEY (revisor_id) REFERENCES public.usuarios(id);

--
-- Name: inscripciones inscripciones_convocatoria_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inscripciones
    ADD CONSTRAINT inscripciones_convocatoria_id_fkey FOREIGN KEY (convocatoria_id) REFERENCES public.convocatorias(id);

--
-- Name: inscripciones inscripciones_postulante_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inscripciones
    ADD CONSTRAINT inscripciones_postulante_id_fkey FOREIGN KEY (postulante_id) REFERENCES public.postulantes(id);

--
-- Name: inscripciones inscripciones_tutor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inscripciones
    ADD CONSTRAINT inscripciones_tutor_id_fkey FOREIGN KEY (tutor_id) REFERENCES public.usuarios(id);

--
-- Name: notificaciones notificaciones_inscripcion_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificaciones
    ADD CONSTRAINT notificaciones_inscripcion_id_fkey FOREIGN KEY (inscripcion_id) REFERENCES public.inscripciones(id);

--
-- Name: notificaciones notificaciones_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificaciones
    ADD CONSTRAINT notificaciones_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id);

--
-- Name: postulantes postulantes_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.postulantes
    ADD CONSTRAINT postulantes_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id);

--
-- Name: programas programas_coordinador_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.programas
    ADD CONSTRAINT programas_coordinador_id_fkey FOREIGN KEY (coordinador_id) REFERENCES public.usuarios(id);

--
-- Name: seguimientos seguimientos_inscripcion_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.seguimientos
    ADD CONSTRAINT seguimientos_inscripcion_id_fkey FOREIGN KEY (inscripcion_id) REFERENCES public.inscripciones(id);

--
-- Name: seguimientos seguimientos_tutor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.seguimientos
    ADD CONSTRAINT seguimientos_tutor_id_fkey FOREIGN KEY (tutor_id) REFERENCES public.usuarios(id);

--
-- PostgreSQL database dump complete
--

