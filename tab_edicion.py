import streamlit as st
import datetime
import logging
import pandas as pd
from db import DBManager, Error
from queries import cargar_comunicados_edicion

def render_tab_edicion(ES_PUEDE_EDITAR):
    if not ES_PUEDE_EDITAR:
        st.error("🔒 **Acceso Denegado:** No tienes permisos para editar comunicados.")
    else:
        st.subheader("✏️ Modificar Textos de Comunicados Existentes")
        st.markdown("Usa esta sección para corregir la descripción o solución técnica de un comunicado que ya fue guardado. *Nota: Esto actualiza el registro en la base de datos para auditoría, pero no reenvía correos.*")
        
        comunicados_edicion = cargar_comunicados_edicion()
        
        if not comunicados_edicion:
            st.info("No hay comunicados registrados recientemente.")
        else:
            col_ed1, col_ed2 = st.columns([1, 1])
            with col_ed1:
                dic_edicion = {}
                for c in comunicados_edicion:
                    asunto = c.get('asunto_final') or ''
                    cons = c.get('consecutivo_num') or ''
                    est = c.get('estado') or ''
                    base_label = asunto if (cons and cons in asunto) else f"{cons} - {asunto}"
                    label = f"{base_label} ({est})"
                    dic_edicion[label] = c
                    
                opciones_ed = list(dic_edicion.keys())
                seleccion_ed = st.selectbox("Seleccione el comunicado a editar", opciones_ed, key="sel_comunicado_ed")
                comunicado_sel_ed = dic_edicion[seleccion_ed]
            
            with st.form("form_edicion"):
                st.markdown(f"**Editando:** {comunicado_sel_ed['consecutivo_num']}")
                
                llave_edit_desc = f"edit_desc_{comunicado_sel_ed['id']}"
                nueva_desc = st.text_area("Descripción de la Novedad (Pública)", value=comunicado_sel_ed['descripcion'] if comunicado_sel_ed['descripcion'] else "", height=150, key=llave_edit_desc)
                
                llave_edit_sol = f"edit_sol_{comunicado_sel_ed['id']}"
                nueva_sol = st.text_area("Solución Técnica Aplicada (Interna)", value=comunicado_sel_ed['solucion_aplicada'] if comunicado_sel_ed['solucion_aplicada'] else "", height=150, key=llave_edit_sol)
                
                submit_edicion = st.form_submit_button("Actualizar Textos en Base de Datos", type="primary")
                
                if submit_edicion:
                    conn_edit = DBManager.get_conn()
                    if conn_edit:
                        cursor_edit = conn_edit.cursor()
                        try:
                            cursor_edit.execute("UPDATE comunicado SET descripcion = %s, solucion_aplicada = %s WHERE id = %s", (nueva_desc, nueva_sol, comunicado_sel_ed['id']))
                            conn_edit.commit()
                            st.toast(f"Textos del comunicado {comunicado_sel_ed['consecutivo_num']} actualizados", icon="✏️")
                        except Error as e:
                            conn_edit.rollback()
                            logging.error(f"Error edición textos: {e}")
                            st.error(f"Error al actualizar el comunicado.")
                        finally:
                            cursor_edit.close()
                            conn_edit.close()
            
            # --- NUEVA SECCIÓN: Tabla Historial ---
            st.divider()
            st.subheader("📚 Historial de Comunicados")
            st.markdown("Tabla resumen detallada de los comunicados según tus permisos:")
            
            data_tabla = []
            for c in comunicados_edicion:
                fc = c.get('fecha_creacion')
                fe = c.get('fecha_envio')
                str_fc = fc.strftime('%Y-%m-%d %H:%M') if isinstance(fc, datetime.datetime) else (fc or '')
                str_fe = fe.strftime('%Y-%m-%d %H:%M') if isinstance(fe, datetime.datetime) else (fe or 'Pendiente')
                
                data_tabla.append({
                    "Consecutivo": c.get('consecutivo_num', ''),
                    "Plataforma": c.get('plataforma_nom', ''),
                    "Tipo": c.get('tipo_comunicado_nom', ''),
                    "Servicio": c.get('servicio_nom', ''),
                    "Tercero": c.get('tercero_nom', 'N/A') or 'N/A',
                    "Asunto": c.get('asunto_final', ''),
                    "Analista": f"{c.get('analista_nom', '')} {c.get('analista_ape', '')}".strip(),
                    "Creación": str_fc,
                    "Cierre": str_fe,
                    "Estado": c.get('estado', '')
                })
            
            df_comunicados = pd.DataFrame(data_tabla)
            st.dataframe(df_comunicados, use_container_width=True, hide_index=True)
