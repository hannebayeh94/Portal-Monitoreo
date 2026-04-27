import streamlit as st
import datetime

# Modules
from config import setup_logging
from styles import apply_css
from auth import init_session_state, render_login_screen, attempt_login_from_token, get_user_roles
from queries import cargar_catalogos, cargar_comunicados_abiertos, cargar_estadisticas_sidebar, cargar_casos_recientes, cargar_plantillas
from tab_apertura import render_tab_apertura
from tab_cierre import render_tab_cierre
from tab_mantenimiento import render_tab_mantenimiento
from tab_edicion import render_tab_edicion
from tab_admin import render_tab_admin
import modulo_reportes as reportes
from db import DBManager

st.set_page_config(page_title="Portal de Comunicados TI", layout="wide", page_icon="🚨")

# 0. CONFIGURACIÓN INICIAL Y SEGURIDAD
setup_logging()
init_session_state()
attempt_login_from_token()
apply_css()

# 1. PANTALLA DE LOGIN
if not st.session_state.get('logged_in'):
    render_login_screen()
    st.stop()

# 2. DATOS Y ROLES DEL USUARIO ACTUAL
USUARIO_ACTUAL, ES_ADMIN, ES_CORPORATE, ES_PUEDE_EDITAR = get_user_roles()

# 3. CARGA DE DATOS PRINCIPALES
st.title("🚨 Portal de Comunicados TI")

analistas, plataformas, tipos, servicios = cargar_catalogos()
plantillas = cargar_plantillas()

if not analistas:
    st.error("No se pudo conectar a la base de datos o las tablas están vacías.")
    st.stop()

abiertos_db = cargar_comunicados_abiertos()
inci_abiertos = [c for c in abiertos_db if not c.get('tipo_comunicado_nom') or "mantenimiento" not in str(c.get('tipo_comunicado_nom')).lower()]
mant_abiertos = [c for c in abiertos_db if c.get('tipo_comunicado_nom') and "mantenimiento" in str(c.get('tipo_comunicado_nom')).lower()]

# 4. SIDEBAR (PANEL DE INFORMACIÓN)
sb_l1, sb_l2, sb_l3 = st.sidebar.columns([1, 4, 1])
with sb_l2: st.image("https://i.ibb.co/rG81HGky/Logo-movii-magenta.png", use_container_width=True)
st.sidebar.divider()

st.sidebar.markdown(f"### 👤 Mi Perfil")
st.sidebar.info(f"**Nombre:** {USUARIO_ACTUAL['nombre']} {USUARIO_ACTUAL['apellido']}\n\n**Rol:** {USUARIO_ACTUAL['rol']}")

if st.sidebar.button("Cerrar Sesión", type="primary", use_container_width=True):
    st.session_state['logged_in'] = False
    st.session_state['user_info'] = None
    st.query_params.clear()
    st.rerun()

st.sidebar.divider()
st.sidebar.title("📊 Panel de Información")
st.sidebar.markdown(f"""
<div class="sidebar-card-incidente">
    <p class="sidebar-card-title">🔴 Incidentes Abiertos</p>
    <p class="sidebar-card-val">{len(inci_abiertos)}</p>
</div>
<div class="sidebar-card-mantenimiento">
    <p class="sidebar-card-title">⚙️ Mantenimientos</p>
    <p class="sidebar-card-val">{len(mant_abiertos)}</p>
</div>
""", unsafe_allow_html=True)

ahora = datetime.datetime.now()
alertas = []
for inc in inci_abiertos:
    if isinstance(inc.get('fecha_creacion'), datetime.datetime):
        diff_horas = (ahora - inc['fecha_creacion']).total_seconds() / 3600
        if diff_horas >= 4: alertas.append(inc)

if alertas:
    st.sidebar.markdown("### ⚠️ Alertas Críticas (>4h)")
    for ac in alertas[:4]: st.sidebar.error(f"**{ac['consecutivo_num']}** - {ac['servicio_nom']}")

st.sidebar.divider()

pct_res, tiempo_prom = cargar_estadisticas_sidebar()
tiempo_str = f"{int(tiempo_prom // 60)}h {int(tiempo_prom % 60)}m" if tiempo_prom >= 60 else f"{int(tiempo_prom)}m"

st.sidebar.markdown("### 📈 Estadísticas Globales")
st.sidebar.markdown(f"""
<div class="stat-box" style="border-left-color: var(--picton-blue);">
    <p>Porcentaje de Resolución</p>
    <h4 style="color: var(--rojo-purpureo);">{pct_res}%</h4>
</div>
<div class="stat-box" style="border-left-color: var(--picton-blue);">
    <p>Tiempo Promedio de Cierre</p>
    <h4 style="color: var(--rojo-purpureo);">{tiempo_str}</h4>
</div>
""", unsafe_allow_html=True)

st.sidebar.divider()
st.sidebar.markdown("### ✅ Casos Cerrados Recientemente")
casos_recientes = cargar_casos_recientes()
if casos_recientes:
    for cr in casos_recientes:
        asunto = cr.get('asunto_final') or ''
        cons = cr.get('consecutivo_num') or ''
        label = asunto if (cons and cons in asunto) else f"{cons} - {asunto}"
        st.sidebar.success(label)
else:
    st.sidebar.info("No hay registros recientes.")


# 5. PESTAÑAS PRINCIPALES
tabs_nombres = ["🔴 Apertura de Novedad", "🟢 Cierre de Novedad", "⚙️ Mantenimientos", "✏️ Editar Comunicados"]

if not ES_CORPORATE:
    tabs_nombres.append("📊 Informes y Métricas")
    
if ES_ADMIN:
    tabs_nombres.append("🛠️ Administración")

tabs_obj = st.tabs(tabs_nombres)

idx = 0
tab_apertura = tabs_obj[idx]; idx += 1
tab_cierre = tabs_obj[idx]; idx += 1
tab_mantenimiento = tabs_obj[idx]; idx += 1
tab_edicion = tabs_obj[idx]; idx += 1

tab_reportes = None
if not ES_CORPORATE:
    tab_reportes = tabs_obj[idx]; idx += 1
    
tab_admin = None
if ES_ADMIN:
    tab_admin = tabs_obj[idx]


# ==== RENDER TABS ====
with tab_apertura:
    render_tab_apertura(analistas, plataformas, tipos, servicios, plantillas, USUARIO_ACTUAL, ES_ADMIN, ES_CORPORATE)

with tab_cierre:
    render_tab_cierre(inci_abiertos, plantillas)

with tab_mantenimiento:
    render_tab_mantenimiento(analistas, plataformas, tipos, servicios, plantillas, mant_abiertos, USUARIO_ACTUAL, ES_ADMIN)

with tab_edicion:
    render_tab_edicion(ES_PUEDE_EDITAR)

if tab_reportes:
    with tab_reportes:
        reportes.render_tab_reportes(DBManager)

if tab_admin:
    with tab_admin:
        render_tab_admin(plataformas)