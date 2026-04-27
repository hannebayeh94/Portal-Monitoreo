import streamlit as st
import datetime
import json
import logging
from jinja2 import Template
from db import DBManager, Error
from utils import mostrar_vista_previa, formatear_fecha_es, calcular_tiempo_transcurrido
from email_service import enviar_correo, TEXTOS_CIERRE
from queries import cargar_correos_segmentados

def render_tab_cierre(inci_abiertos, plantillas):
    if 'success_msg_ci' in st.session_state:
        st.success(st.session_state['success_msg_ci'])
        del st.session_state['success_msg_ci']
        
    if 'preview_ci' in st.session_state:
        st.markdown("""
            <div style='background-color: rgba(255, 193, 7, 0.15); padding: 12px; border-radius: 8px; border-left: 5px solid #ffc107; margin-bottom: 20px; color: var(--cetacean-blue);'>
                <strong style='color: #b38600; font-size: 1.1rem;'>🟡 Estado: Pendiente de Aprobación</strong><br>
                Revisa el comunicado de normalidad. Si todo es correcto, haz clic en <b>'Aprobar y Enviar'</b>.
            </div>
        """, unsafe_allow_html=True)
        
        mostrar_vista_previa(st.session_state['preview_ci']['html'], height=550)
        
        c1, c2 = st.columns(2)
        if c1.button("✅ Aprobar y Cerrar Incidente", type="primary", use_container_width=True):
            preview = st.session_state['preview_ci']
            conn_close = DBManager.get_conn()
            if conn_close:
                cursor_close = conn_close.cursor()
                try:
                    sql_update = "UPDATE comunicado SET estado = 'Cerrado', solucion_aplicada = %s, fecha_envio = %s WHERE id = %s"
                    cursor_close.execute(sql_update, (preview['solucion_interna'], preview['fecha_hora_cierre'], preview['comunicado_id']))
                    
                    emails_json_ci = json.dumps([e.strip() for e in preview['correos_finales_ci'].split(",") if e.strip()])
                    
                    sql_dest_ci = "INSERT INTO comunicado_destinatario (comunicado_id, tercero_id, email, estado, detalle) VALUES (%s, %s, %s, %s, %s)"
                    cursor_close.execute(sql_dest_ci, (preview['comunicado_id'], preview['tercero_id_ci'], emails_json_ci, 'Cierre Enviado', preview['solucion_interna']))
                    conn_close.commit()
                    
                    msg_correo = ""
                    if preview['correos_finales_ci'].strip() != "":
                        exito_correo, desc_correo = enviar_correo(preview['correos_finales_ci'], preview['asunto_norm'], preview['html'])
                        if exito_correo: msg_correo = "📧 Correo de normalidad enviado."
                        else: msg_correo = f"⚠️ Fallo enviando correo: {desc_correo}"
                    
                    st.session_state['success_msg_ci'] = f"✅ Incidente cerrado exitosamente. {msg_correo}"
                    del st.session_state['preview_ci']
                    st.rerun()
                    
                except Error as e:
                    conn_close.rollback()
                    logging.error(f"Error cerrando incidente: {e}")
                    st.error(f"Error al actualizar la base de datos.")
                finally:
                    cursor_close.close()
                    conn_close.close()

        if c2.button("❌ Editar / Cancelar", use_container_width=True):
            if 'backup' in st.session_state['preview_ci']:
                for k, v in st.session_state['preview_ci']['backup'].items():
                    st.session_state[k] = v
            del st.session_state['preview_ci']
            st.rerun()

    else:
        incidentes_abiertos = inci_abiertos
        
        if not incidentes_abiertos:
            st.info("No hay incidentes (Novedades) en estado 'Abierto' pendientes por solucionar.")
        else:
            st.subheader("Selección de la Novedad")
            
            col_sel1, col_sel2 = st.columns(2)
            with col_sel1:
                dic_abiertos = {}
                for c in incidentes_abiertos:
                    asunto = c.get('asunto_final') or ''
                    cons = c.get('consecutivo_num') or ''
                    label = asunto if (cons and cons in asunto) else f"{cons} - {asunto}"
                    dic_abiertos[label] = c
                    
                abiertos_opciones = list(dic_abiertos.keys())
                abierto_nom = st.selectbox("Novedad Abierta a Cerrar", abiertos_opciones, key="sel_abierto_ci")
                comunicado_cierre = dic_abiertos[abierto_nom]
                
            with col_sel2:
                if plantillas:
                    plat_id_cierre = comunicado_cierre.get('plataforma_id')
                    tipo_id_cierre = comunicado_cierre.get('tipo_comunicado_id')
                    
                    plantillas_filtradas_ci = [p for p in plantillas if p.get('tipo_comunicado_id') == tipo_id_cierre]
                    
                    if plat_id_cierre: 
                        plantillas_filtradas_ci = [p for p in plantillas_filtradas_ci if p.get('plataforma_id') == plat_id_cierre or p.get('plataforma_id') is None]

                    if plantillas_filtradas_ci:
                        kw_cierre = ["cierre", "normalidad", "consaldo", "fin", "restablecimiento", "solucion"]
                        
                        plantillas_ci = [p for p in plantillas_filtradas_ci if any(kw in p['asunto'].lower().replace(" ", "") for kw in kw_cierre)]
                        if not plantillas_ci: 
                            plantillas_ci = plantillas_filtradas_ci
                        
                        idx_cierre_default = 0
                        tipo_com_ci = comunicado_cierre.get('tipo_comunicado_nom') or ''
                        servicio_com_ci = comunicado_cierre.get('servicio_nom') or ''
                        
                        if tipo_com_ci.upper() == 'SALDO' or servicio_com_ci.upper() == 'SALDO':
                            for i, p in enumerate(plantillas_ci):
                                if "consaldo" in p['asunto'].lower().replace(" ", ""):
                                    idx_cierre_default = i
                                    break
                                    
                        plant_cierre_opciones = [f"Plantilla {p['id']} - {p['asunto']}" for p in plantillas_ci]
                        llave_plant_ci = f"sel_plant_ci_{comunicado_cierre['id']}"
                        plant_cierre_nom = st.selectbox("Plantilla de Cierre", plant_cierre_opciones, index=idx_cierre_default, key=llave_plant_ci)
                        plantilla_cierre_sel = next(p for p in plantillas_ci if f"Plantilla {p['id']} - {p['asunto']}" == plant_cierre_nom)
                    else:
                        plantilla_cierre_sel = None
                        st.warning("No hay plantillas de Cierre para la plataforma y tipo de este incidente.")
                else:
                    plantilla_cierre_sel = None
                    st.warning("No hay plantillas configuradas.")

            st.divider()

            with st.form("form_cierre_seguro", clear_on_submit=False):
                st.subheader("Cierre y Registro de Solución")
                col_f1, col_f2 = st.columns(2)
                
                with col_f1:
                    col_fc, col_hc = st.columns(2)
                    with col_fc: fecha_cierre = st.date_input("Fecha Cierre", datetime.date.today(), key="in_fecha_ci")
                    with col_hc: hora_cierre = st.time_input("Hora Cierre", key="in_hora_ci")
                        
                    texto_cierre_opcion = st.selectbox("Texto Base de Cierre", list(TEXTOS_CIERRE.keys()), key="sel_texto_ci")
                    
                    tercero_ci_str = comunicado_cierre.get('tercero_nom') or 'el proveedor'
                    texto_ci_formateado = TEXTOS_CIERRE[texto_cierre_opcion].format(tercero=tercero_ci_str, servicio=comunicado_cierre.get('servicio_nom', ''))
                    
                    llave_desc_ci = f"desc_ci_{comunicado_cierre['id']}_{texto_cierre_opcion}"
                    descripcion_publica = st.text_area("Descripción de Normalidad (Público)", value=texto_ci_formateado, key=llave_desc_ci)
                    
                    lista_fallback = cargar_correos_segmentados(
                        comunicado_cierre['servicio_id'], 
                        comunicado_cierre['plataforma_id'], 
                        comunicado_cierre['servicio_nom'], 
                        comunicado_cierre.get('plataforma_nom', '')
                    )
                    
                    emails_apertura_json = comunicado_cierre.get('emails_apertura')
                    if emails_apertura_json:
                        try:
                            lista_correos_heredados = json.loads(emails_apertura_json)
                            correos_input_ci = ", ".join(lista_correos_heredados)
                        except:
                            correos_input_ci = ", ".join(lista_fallback) if lista_fallback else "soporte@empresa.com"
                    else:
                        correos_input_ci = ", ".join(lista_fallback) if lista_fallback else "soporte@empresa.com"
                    
                    llave_correos_ci = f"txt_corr_ci_{comunicado_cierre['id']}"
                    correos_finales_ci = st.text_area("Destinatarios (Heredados - Editables)", value=correos_input_ci, height=100, key=llave_correos_ci)
                    
                with col_f2:
                    tercero_nom_ci = comunicado_cierre.get('tercero_nom')
                    texto_tercero_ci = f" {tercero_nom_ci}" if tercero_nom_ci else ""
                    tipo_com_ci = comunicado_cierre.get('tipo_comunicado_nom') or ''
                    servicio_com_ci = comunicado_cierre.get('servicio_nom') or ''
                    
                    es_global_ci = comunicado_cierre.get('plataforma_nom', '').upper() == 'GENERAL'
                    es_masiva_ci = servicio_com_ci.upper() == comunicado_cierre.get('plataforma_nom', '').upper()

                    if es_global_ci or es_masiva_ci:
                        asunto_norm = f"{comunicado_cierre['consecutivo_num']} - Comunicado de Normalidad Global - {comunicado_cierre.get('plataforma_nom', '')}"
                    elif tipo_com_ci.upper() == 'SALDO' or servicio_com_ci.upper() == 'SALDO':
                        asunto_norm = f"{comunicado_cierre['consecutivo_num']} - Comunicado de normalidad con el cliente - {tercero_nom_ci}"
                    else:
                        asunto_norm = f"{comunicado_cierre['consecutivo_num']} Comunicado de Normalidad con {comunicado_cierre['servicio_nom']}{texto_tercero_ci}"
                    
                    llave_asunto_ci = f"asunto_ci_{comunicado_cierre['id']}"
                    st.text_input("Asunto Normalidad", value=asunto_norm, disabled=True, key=llave_asunto_ci)
                    
                    llave_sol_ci = f"sol_ci_{comunicado_cierre['id']}"
                    solucion_interna = st.text_area("Solución Técnica Aplicada (INTERNO)", height=130, key=llave_sol_ci)
                    
                submit_cierre = st.form_submit_button("Generar Vista Previa", type="primary")
                
                if submit_cierre:
                    if not plantilla_cierre_sel: st.toast("Falta configurar la plantilla de cierre", icon="⚠️")
                    else:
                        fecha_hora_cierre = datetime.datetime.combine(fecha_cierre, hora_cierre)
                        tiempo_calculado = calcular_tiempo_transcurrido(comunicado_cierre['fecha_creacion'], fecha_hora_cierre)

                        cliente_templ = "Todos" if (es_global_ci or es_masiva_ci) else (tercero_nom_ci if tercero_nom_ci else "Cliente")
                        serv_templ = "General/Masivo" if (es_global_ci or es_masiva_ci) else comunicado_cierre['servicio_nom']

                        template = Template(plantilla_cierre_sel['html'])
                        html_cierre_render = template.render(
                            consecutivo=comunicado_cierre['consecutivo_num'], 
                            fecha_comunicado=formatear_fecha_es(datetime.date.today(), datetime.datetime.now().time()),
                            servicio=serv_templ,
                            fecha_inicio=formatear_fecha_es(comunicado_cierre['fecha_creacion'], comunicado_cierre['fecha_creacion']),
                            fecha_cierre=formatear_fecha_es(fecha_cierre, hora_cierre),
                            descripcion_novedad=comunicado_cierre['descripcion'],
                            tiempo_transcurrido=tiempo_calculado,
                            descripcion_cierre=descripcion_publica,
                            cliente=cliente_templ
                        )
                        
                        backup = {k: st.session_state[k] for k in st.session_state.keys() if ('_ci' in k) and not k.startswith('btn_') and 'FormSubmitter' not in k}

                        st.session_state['preview_ci'] = {
                            'html': html_cierre_render,
                            'solucion_interna': solucion_interna,
                            'fecha_hora_cierre': fecha_hora_cierre,
                            'comunicado_id': comunicado_cierre['id'],
                            'tercero_id_ci': comunicado_cierre.get('tercero_id'),
                            'correos_finales_ci': correos_finales_ci,
                            'asunto_norm': asunto_norm,
                            'backup': backup
                        }
                        st.rerun()
