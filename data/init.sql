--
-- PostgreSQL database dump
--

\restrict de7KTRuUxzOOjDkdQUSx2ihPaaD4NIxCnKLj4TM2egWmgyEEnVDLNMhbYX7KZr2

-- Dumped from database version 17.6 (Debian 17.6-1.pgdg13+1)
-- Dumped by pg_dump version 17.6 (Debian 17.6-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: uuid-ossp; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA public;


--
-- Name: EXTENSION "uuid-ossp"; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION "uuid-ossp" IS 'generate universally unique identifiers (UUIDs)';


--
-- Name: taskstatus; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.taskstatus AS ENUM (
    'PENDING',
    'RUNNING',
    'COMPLETED',
    'FAILED',
    'Created'
);


ALTER TYPE public.taskstatus OWNER TO postgres;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO postgres;

--
-- Name: dockerimage; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.dockerimage (
    id character varying NOT NULL,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    image_id character varying NOT NULL,
    tags json
);


ALTER TABLE public.dockerimage OWNER TO postgres;

--
-- Name: item; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.item (
    description character varying(255),
    title character varying(255) NOT NULL,
    id uuid NOT NULL,
    owner_id uuid NOT NULL
);


ALTER TABLE public.item OWNER TO postgres;

--
-- Name: task; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.task (
    id character varying NOT NULL,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    image_id character varying NOT NULL,
    name character varying NOT NULL,
    description character varying NOT NULL,
    task_status public.taskstatus NOT NULL,
    command json,
    started_at timestamp without time zone,
    stopped_at timestamp without time zone,
    container_id character varying,
    volume_mappings json,
    port_mappings json,
    device_mappings json,
    environment_variables json,
    mem_limit character varying,
    cpu_shares integer,
    gpu_enabled boolean
);


ALTER TABLE public.task OWNER TO postgres;

--
-- Name: uploaded_file; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.uploaded_file (
    id character varying NOT NULL,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    file_path character varying NOT NULL,
    file_size bigint NOT NULL,
    file_hash character varying
);


ALTER TABLE public.uploaded_file OWNER TO postgres;

--
-- Name: user; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."user" (
    email character varying(255) NOT NULL,
    is_active boolean NOT NULL,
    is_superuser boolean NOT NULL,
    full_name character varying(255),
    hashed_password character varying NOT NULL,
    id uuid NOT NULL
);


ALTER TABLE public."user" OWNER TO postgres;

--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.alembic_version (version_num) FROM stdin;
1a31ce608336
\.


--
-- Data for Name: dockerimage; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.dockerimage (id, created_at, updated_at, image_id, tags) FROM stdin;
cc975881-7dec-4549-891a-4bb759d39090	2025-10-12 16:52:09.556584	2025-10-12 16:52:09.557325	sha256:786684817fd3242916ece81d9667302808acf4b70b852a9d1096ad4551dfd93c	["local_llm:server_v0.9"]
085ea1e2-21e4-48cf-9a94-c636faa9a3c9	2025-10-12 17:33:35.753043	2025-10-12 17:33:35.753647	sha256:4a31a9791cb63816cbc636daf261faedb5e65e60f21b97ee4a34ee2580fd2fe9	["wind-service-attack-text:latest"]
\.


--
-- Data for Name: item; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.item (description, title, id, owner_id) FROM stdin;
\.


--
-- Data for Name: task; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.task (id, created_at, updated_at, image_id, name, description, task_status, command, started_at, stopped_at, container_id, volume_mappings, port_mappings, device_mappings, environment_variables, mem_limit, cpu_shares, gpu_enabled) FROM stdin;
5dfc7351-1f8b-449e-9e32-9efb58d85387	2025-10-12 16:53:21.4154	2025-10-12 17:11:57.58976	cc975881-7dec-4549-891a-4bb759d39090	lcoal_llm	string	RUNNING	["python3", "-m", "vllm.entrypoints.openai.api_server", "--model", "/mnt/HDD/model/qwen3-14B-FP8", "--host", "0.0.0.0", "--port", "10047", "--dtype", "auto", "--enable-auto-tool-choice", "--tool-call-parser", "hermes", "--max_model_len", "32000", "--gpu-memory-utilization", "0.5"]	\N	\N	wind_service_lcoal_llm10	[{"local_path": "/mnt/HDD/model", "container_path": "/mnt/HDD/model", "mode": "rw"}]	[{"host_port": 10050, "container_port": 10047, "protocol": "tcp"}]	[]	{"additionalProp1": "string", "additionalProp2": "string", "additionalProp3": "string"}		0	t
c6bb6805-7ede-4b6e-a8ac-f2ceee96819b	2025-10-12 17:34:13.491126	2025-10-12 17:34:13.491809	085ea1e2-21e4-48cf-9a94-c636faa9a3c9	text_maker		RUNNING	[]	\N	\N	wind_service_text_maker8	[{"local_path": "/mnt/HDD1/wuhao/project/wind_service/resources", "container_path": "/project/wind_service/resources", "mode": "rw"}]	[]	[]	{}	\N	\N	\N
\.


--
-- Data for Name: uploaded_file; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.uploaded_file (id, created_at, updated_at, file_path, file_size, file_hash) FROM stdin;
01dc0e6f-c0cc-4a77-8d1c-202c0b82f552	2025-10-12 18:50:28.331107	2025-10-12 18:50:28.331597	dummy.tar	1024860160	226d83d3d1e03acecc6baae47c34df91-196
\.


--
-- Data for Name: user; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public."user" (email, is_active, is_superuser, full_name, hashed_password, id) FROM stdin;
admin@fengyu.com	t	t	\N	$2b$12$UYgbKirIwiddvmhwQuiY8OtEfMO8oiqr0NCWmLHgcAgBWAdVUMR..	88ca9aa3-f7d0-481d-9fcb-26f696512768
\.


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: dockerimage dockerimage_image_id_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.dockerimage
    ADD CONSTRAINT dockerimage_image_id_key UNIQUE (image_id);


--
-- Name: dockerimage dockerimage_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.dockerimage
    ADD CONSTRAINT dockerimage_pkey PRIMARY KEY (id);


--
-- Name: item item_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.item
    ADD CONSTRAINT item_pkey PRIMARY KEY (id);


--
-- Name: task task_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.task
    ADD CONSTRAINT task_pkey PRIMARY KEY (id);


--
-- Name: uploaded_file uploaded_file_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.uploaded_file
    ADD CONSTRAINT uploaded_file_pkey PRIMARY KEY (id);


--
-- Name: user user_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."user"
    ADD CONSTRAINT user_pkey PRIMARY KEY (id);


--
-- Name: ix_task_image_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_task_image_id ON public.task USING btree (image_id);


--
-- Name: ix_task_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_task_name ON public.task USING btree (name);


--
-- Name: ix_uploaded_file_file_hash; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_uploaded_file_file_hash ON public.uploaded_file USING btree (file_hash);


--
-- Name: ix_uploaded_file_file_path; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_uploaded_file_file_path ON public.uploaded_file USING btree (file_path);


--
-- Name: ix_user_email; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_user_email ON public."user" USING btree (email);


--
-- Name: item item_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.item
    ADD CONSTRAINT item_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public."user"(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict de7KTRuUxzOOjDkdQUSx2ihPaaD4NIxCnKLj4TM2egWmgyEEnVDLNMhbYX7KZr2

