import streamlit as st
from db import DBManager

@st.cache_data(ttl=10)
def cargar_catalogos():
    analistas = DBManager.fetch_all("SELECT id, nombre, apellido FROM analista WHERE estado = TRUE")
    plataformas = DBManager.fetch_all("SELECT id, nombre FROM plataforma WHERE estado = TRUE")
    tipos = DBManager.fetch_all("SELECT id, nombre, serie_id FROM tipo_comunicado WHERE estado = TRUE")
    servicios = DBManager.fetch_all("SELECT id, nombre FROM servicio WHERE estado = TRUE ORDER BY nombre ASC")
    return analistas, plataformas, tipos, servicios

def obtener_todos_servicios():
    return DBManager.fetch_all("SELECT id, nombre, estado FROM servicio ORDER BY nombre ASC")

def obtener_todos_terceros():
    return DBManager.fetch_all("SELECT id, nombre, estado FROM tercero ORDER BY nombre ASC")

def cargar_terceros_por_servicio(servicio_id):
    query = """
        SELECT t.id, t.nombre FROM servicio_tercero st
        JOIN tercero t ON st.tercero_id = t.id
        WHERE st.servicio_id = %s AND t.estado = TRUE
    """
    return DBManager.fetch_all(query, (servicio_id,))

def cargar_correos_segmentados(servicio_id, plataforma_id, nombre_servicio="", nombre_plataforma=""):
    if nombre_plataforma.upper() == "GENERAL":
        query_global = "SELECT DISTINCT email FROM servicio_correo WHERE estado = TRUE"
        res = DBManager.fetch_all(query_global)
        return [fila['email'].strip() for fila in res] if res else []
    elif nombre_servicio.upper() == nombre_plataforma.upper():
        query_masivo = "SELECT DISTINCT email FROM servicio_correo WHERE plataforma_id = %s AND estado = TRUE"
        res = DBManager.fetch_all(query_masivo, (plataforma_id,))
        return [fila['email'].strip() for fila in res] if res else []
    else:
        query_normal = """
            SELECT DISTINCT email FROM servicio_correo 
            WHERE servicio_id = %s 
            AND estado = TRUE
        """
        res = DBManager.fetch_all(query_normal, (servicio_id,))
        return [fila['email'].strip() for fila in res] if res else []

def obtener_siguiente_consecutivo_preview(serie_id):
    query = """
        SELECT s.codigo, c.siguiente_valor 
        FROM consecutivo_serie c
        JOIN serie s ON c.serie_id = s.id
        WHERE s.id = %s
    """
    res = DBManager.fetch_one(query, (serie_id,))
    if res: return res['codigo'], res['siguiente_valor']
    return "N/A", 0

def cargar_plantillas():
    return DBManager.fetch_all("SELECT id, plataforma_id, tipo_comunicado_id, asunto, html FROM plantilla WHERE estado = TRUE")

def get_filtro_corporate():
    usuario_info = st.session_state.get('user_info') or {}
    es_corporate = usuario_info.get('rol', '').lower() == 'corporate'
    return " AND c.analista_id IN (SELECT id FROM analista WHERE rol = 'Corporate') " if es_corporate else ""

def cargar_comunicados_abiertos():
    filtro = get_filtro_corporate()
    query = f"""
        SELECT c.id, c.consecutivo_num, c.asunto_final, c.plataforma_id, p.nombre AS plataforma_nom,
               s.id AS servicio_id, s.nombre AS servicio_nom,
               MAX(t.id) AS tercero_id, MAX(t.nombre) AS tercero_nom,
               MAX(cd.email) AS emails_apertura,
               c.fecha_creacion, c.descripcion,
               MAX(tc.id) AS tipo_comunicado_id, MAX(tc.nombre) AS tipo_comunicado_nom
        FROM comunicado c
        JOIN servicio s ON c.servicio_id = s.id
        LEFT JOIN plataforma p ON c.plataforma_id = p.id
        LEFT JOIN tipo_comunicado tc ON c.tipo_comunicado_id = tc.id
        LEFT JOIN comunicado_destinatario cd ON cd.comunicado_id = c.id AND cd.estado = 'Enviado'
        LEFT JOIN tercero t ON cd.tercero_id = t.id
        WHERE c.estado = 'Abierto' {filtro}
        GROUP BY c.id, c.consecutivo_num, c.asunto_final, c.plataforma_id, p.nombre, s.id, s.nombre, c.fecha_creacion, c.descripcion
    """
    return DBManager.fetch_all(query)

def cargar_comunicados_edicion():
    filtro = get_filtro_corporate()
    query = f"""
        SELECT c.id, c.consecutivo_num, c.estado, c.descripcion, c.solucion_aplicada, 
               s.nombre as servicio_nom, c.asunto_final, c.fecha_creacion, c.fecha_envio,
               MAX(t.nombre) AS tercero_nom,
               p.nombre AS plataforma_nom,
               tc.nombre AS tipo_comunicado_nom,
               a.nombre AS analista_nom, a.apellido AS analista_ape
        FROM comunicado c
        JOIN servicio s ON c.servicio_id = s.id
        LEFT JOIN plataforma p ON c.plataforma_id = p.id
        LEFT JOIN tipo_comunicado tc ON c.tipo_comunicado_id = tc.id
        LEFT JOIN comunicado_destinatario cd ON cd.comunicado_id = c.id
        LEFT JOIN tercero t ON cd.tercero_id = t.id
        LEFT JOIN analista a ON c.analista_id = a.id
        WHERE 1=1 {filtro}
        GROUP BY c.id, c.consecutivo_num, c.estado, c.descripcion, c.solucion_aplicada, s.nombre, c.asunto_final, c.fecha_creacion, c.fecha_envio, p.nombre, tc.nombre, a.nombre, a.apellido
        ORDER BY c.id DESC LIMIT 150
    """
    return DBManager.fetch_all(query)

def cargar_casos_recientes():
    filtro = get_filtro_corporate()
    query = f"""
        SELECT c.consecutivo_num, s.nombre AS servicio_nom, c.asunto_final
        FROM comunicado c
        JOIN servicio s ON c.servicio_id = s.id
        WHERE c.estado = 'Cerrado' {filtro}
        ORDER BY c.id DESC LIMIT 4
    """
    return DBManager.fetch_all(query)

def cargar_estadisticas_sidebar():
    filtro = get_filtro_corporate()
    row_tot = DBManager.fetch_one(f"SELECT COUNT(*) as total FROM comunicado c WHERE 1=1 {filtro}")
    row_cer = DBManager.fetch_one(f"SELECT COUNT(*) as cerrados FROM comunicado c WHERE c.estado = 'Cerrado' {filtro}")
    row_time = DBManager.fetch_one(f"SELECT AVG(TIMESTAMPDIFF(MINUTE, fecha_creacion, fecha_envio)) as avg_min FROM comunicado c WHERE c.estado = 'Cerrado' AND c.fecha_envio IS NOT NULL AND c.fecha_creacion IS NOT NULL {filtro}")
    
    total = row_tot['total'] if row_tot else 0
    cerrados = row_cer['cerrados'] if row_cer else 0
    porcentaje = (cerrados / total * 100) if total > 0 else 0
    tiempo_prom_min = float(row_time['avg_min']) if (row_time and row_time['avg_min'] is not None) else 0.0
    
    return round(float(porcentaje), 1), round(float(tiempo_prom_min))

def obtener_correos_cc():
    res = DBManager.fetch_all("SELECT email FROM correo_interno_cc WHERE estado = TRUE")
    return [fila['email'].strip() for fila in res if fila['email']] if res else []
