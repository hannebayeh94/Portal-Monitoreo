import streamlit as st
import pandas as pd
import plotly.express as px
import datetime

def render_tab_reportes(db_manager):
    st.header("📊 Centro de Analítica y Métricas Operativas")
    
    # --- PALETA DE COLORES CORPORATIVA ---
    COLOR_ROJO = "#d51b5d"
    COLOR_PICTON = "#2bbcee"
    COLOR_CETACEAN = "#10004F"
    COLOR_BG_LIGHT = "#F2F3F7" # Anti-Flash White
    
    # 1. Extracción de Datos
    query = """
        SELECT 
            c.id, 
            c.consecutivo_num, 
            c.estado, 
            c.afectacion,
            c.fecha_creacion, 
            c.fecha_envio,
            p.nombre AS plataforma,
            tc.nombre AS tipo_comunicado,
            s.nombre AS servicio,
            (SELECT t.nombre FROM comunicado_destinatario cd 
             JOIN tercero t ON cd.tercero_id = t.id 
             WHERE cd.comunicado_id = c.id LIMIT 1) AS tercero_nombre
        FROM comunicado c
        LEFT JOIN plataforma p ON c.plataforma_id = p.id
        LEFT JOIN tipo_comunicado tc ON c.tipo_comunicado_id = tc.id
        LEFT JOIN servicio s ON c.servicio_id = s.id
    """
    
    conn = db_manager.get_conn()
    try:
        df = pd.read_sql(query, conn)
    finally:
        conn.close()

    if df.empty:
        st.info("No hay datos disponibles para generar el informe.")
        return

    # 2. Procesamiento de Tiempos
    df['fecha_creacion'] = pd.to_datetime(df['fecha_creacion'])
    df['fecha_envio'] = pd.to_datetime(df['fecha_envio'])
    df['minutos_caida'] = (df['fecha_envio'] - df['fecha_creacion']).dt.total_seconds() / 60.0
    df['minutos_caida'] = df['minutos_caida'].fillna(0).apply(lambda x: max(x, 0))

    # 3. Filtros
    with st.expander("🔍 Filtros Avanzados", expanded=False):
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            rango = st.date_input("Periodo", [df['fecha_creacion'].min().date(), datetime.date.today()])
        with col_f2:
            plats = st.multiselect("Plataformas", df['plataforma'].unique(), default=df['plataforma'].unique())
        with col_f3:
            servs = st.multiselect("Servicios", df['servicio'].unique(), default=df['servicio'].unique())

    mask = (df['plataforma'].isin(plats)) & (df['servicio'].isin(servs))
    if len(rango) == 2:
        mask = mask & (df['fecha_creacion'].dt.date >= rango[0]) & (df['fecha_creacion'].dt.date <= rango[1])
    df_filtrado = df[mask]

    # 4. KPIs
    st.subheader("📈 Indicadores Clave de Desempeño (KPIs)")
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    
    total_minutos = df_filtrado['minutos_caida'].sum()
    mttr = df_filtrado[df_filtrado['minutos_caida'] > 0]['minutos_caida'].mean()
    
    kpi1.metric("Eventos Totales", len(df_filtrado))
    kpi2.metric("Total Minutos Caídos", f"{total_minutos:,.0f} min")
    kpi3.metric("MTTR (Tiempo Promedio)", f"{mttr:.1f} min" if not pd.isna(mttr) else "0 min")
    incidentes = df_filtrado[df_filtrado['tipo_comunicado'] == 'Incidente']
    kpi4.metric("Incidentes Críticos", len(incidentes))

    st.divider()

    # 5. GRÁFICOS CON PALETA CORPORATIVA
    col_g1, col_g2 = st.columns(2)

    with col_g1:
        st.markdown(f"<h3 style='color: {COLOR_CETACEAN};'>📉 Minutos Caídos por Servicio</h3>", unsafe_allow_html=True)
        serv_time = df_filtrado.groupby('servicio')['minutos_caida'].sum().sort_values(ascending=True).tail(10).reset_index()
        
        # Aplicamos el Cetacean Blue al gráfico de barras
        fig_serv_time = px.bar(serv_time, x='minutos_caida', y='servicio', orientation='h', 
                               color_discrete_sequence=[COLOR_CETACEAN],
                               labels={'minutos_caida': 'Minutos Totales', 'servicio': 'Servicio'})
        # Fondo transparente para que se integre con Streamlit
        fig_serv_time.update_layout(plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig_serv_time, use_container_width=True)

    with col_g2:
        st.markdown(f"<h3 style='color: {COLOR_CETACEAN};'>🤝 Minutos Caídos por Tercero/Aliado</h3>", unsafe_allow_html=True)
        terc_time = df_filtrado.groupby('tercero_nombre')['minutos_caida'].sum().sort_values(ascending=True).tail(10).reset_index()
        
        # Aplicamos el Picton Blue al gráfico de barras de terceros
        fig_terc_time = px.bar(terc_time, x='minutos_caida', y='tercero_nombre', orientation='h', 
                               color_discrete_sequence=[COLOR_PICTON],
                               labels={'minutos_caida': 'Minutos Totales', 'tercero_nombre': 'Aliado'})
        fig_terc_time.update_layout(plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig_terc_time, use_container_width=True)

    st.divider()
    col_g3, col_g4 = st.columns(2)

    with col_g3:
        st.markdown(f"<h3 style='color: {COLOR_CETACEAN};'>🚦 Distribución por Afectación</h3>", unsafe_allow_html=True)
        
        # Mapeo exacto de la paleta a las gravedades del incidente
        mapa_colores = {
            'Afecta Disponibilidad': COLOR_ROJO,     # Rojo Purpúreo para lo crítico
            'Afectación Parcial': COLOR_PICTON,      # Picton Blue para lo parcial
            'No Afecta': COLOR_CETACEAN              # Cetacean Blue para lo normal/informativo
        }
        
        fig_afect = px.pie(df_filtrado, names='afectacion', color='afectacion', color_discrete_map=mapa_colores)
        fig_afect.update_layout(plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig_afect, use_container_width=True)

    with col_g4:
        st.markdown(f"<h3 style='color: {COLOR_CETACEAN};'>📅 Tendencia de Caídas (Minutos)</h3>", unsafe_allow_html=True)
        df_filtrado['dia'] = df_filtrado['fecha_creacion'].dt.date
        tendencia = df_filtrado.groupby('dia')['minutos_caida'].sum().reset_index()
        
        if tendencia.empty or tendencia['minutos_caida'].sum() == 0:
            st.info("ℹ️ No hay incidentes cerrados con tiempo de caída en este periodo para graficar la tendencia.")
        else:
            # Aplicamos el Rojo Purpúreo a la gráfica de área (tendencia)
            fig_line = px.area(tendencia, x='dia', y='minutos_caida', line_shape='spline', 
                               color_discrete_sequence=[COLOR_ROJO])
            
            fig_line.update_yaxes(rangemode="tozero")
            fig_line.update_layout(plot_bgcolor=COLOR_BG_LIGHT, paper_bgcolor='rgba(0,0,0,0)') # Usamos el Anti-Flash White de fondo del gráfico
            
            if len(tendencia) == 1:
                fig_line.update_traces(mode='markers+lines')
                
            st.plotly_chart(fig_line, use_container_width=True)

    # 6. Tabla Maestra
    st.subheader("📋 Detalle General de Tiempos")
    st.dataframe(
        df_filtrado[['consecutivo_num', 'servicio', 'tercero_nombre', 'plataforma', 'estado', 'minutos_caida', 'fecha_creacion']],
        column_config={
            "minutos_caida": st.column_config.NumberColumn("Downtime (min)", format="%.1f ⏱️"),
            "fecha_creacion": "Inicio del Evento"
        },
        use_container_width=True,
        hide_index=True
    )
    
    csv = df_filtrado.to_csv(index=False).encode('utf-8')
    st.download_button("📥 Descargar Reporte Completo (CSV)", csv, f"reporte_ti_{datetime.date.today()}.csv", "text/csv")