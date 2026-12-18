-- Tabla única donde la aplicación guarda los datos que deben sobrevivir a un reinicio.
-- Cómo usarlo: en Supabase, menú «SQL Editor» → «New query» → pegar todo esto → «Run».
--
-- Cada fila es lo que antes era un fichero: «memoria» (decisiones de la consola),
-- «criterios», «historico_errores», «historial/<módulo>» y «cache_llm/<huella>».

create table if not exists public.datos_app (
    clave        text primary key,
    valor        jsonb not null,
    actualizado  timestamptz not null default now()
);

-- Fecha de la última modificación, para poder auditar cuándo cambió cada dato.
create or replace function public.datos_app_tocar()
returns trigger language plpgsql as $$
begin
    new.actualizado := now();
    return new;
end $$;

drop trigger if exists datos_app_tocar on public.datos_app;
create trigger datos_app_tocar before update on public.datos_app
    for each row execute function public.datos_app_tocar();

-- Seguridad: se activa la seguridad por filas y no se crea ninguna política.
-- Resultado: nadie puede leer ni escribir con la clave pública («anon»).
-- La aplicación usa la «secret key» (sb_secret_…, antes llamada service_role),
-- que solo está en los secrets de Streamlit y nunca en el código ni en GitHub.
-- La «publishable key» (sb_publishable_…) NO sirve: con esta tabla protegida no
-- puede leer ni escribir.
alter table public.datos_app enable row level security;

-- Permisos: en los proyectos nuevos de Supabase una tabla creada por SQL no da
-- acceso automático a la API. Se concede solo al rol de servidor (la secret key).
grant select, insert, update, delete on public.datos_app to service_role;
