import streamlit as st
import datetime
import json
import logging
from jinja2 import Template
from db import DBManager, Error
from utils import mostrar_vista_previa, formatear_fecha_es, calcular_tiempo_transcurrido
from email_service import enviar_correo, TEXTOS_MANTENIMIENTO, TEXTOS_CIERRE
from queries import cargar_terceros_por_servicio, cargar_correos_segmentados, obtener_siguiente_consecutivo_preview

def render_tab_mantenimiento(analistas, plataformas, tipos, servicios, plantillas, mant_abiertos, USUARIO_ACTUAL, ES_ADMIN):
    if 'success_msg_mt' in st.session_state:
        st.success(st.session_state['success_msg_mt'])
        del st.session_state['success_msg_mt']
        
    st.subheader("⚙️ Gestión de Ventanas de Mantenimiento")
    st.write("Administra aquí los mantenimientos programados para no mezclarlos con las Novedades no planeadas.")
    
    modo_mant = st.radio("¿Qué acción deseas realizar?", ["📅 Programar Nueva Ventana", "✅ Finalizar Ventana Existente"], horizontal=True)
    st.divider()
    
    if modo_mant == "📅 Programar Nueva Ventana":
        if 'preview_mt_p' in st.session_state:
            st.markdown("""
                <div style='background-color: rgba(255, 193, 7, 0.15); padding: 12px; border-radius: 8px; border-left: 5px solid #ffc107; margin-bottom: 20px; color: var(--cetacean-blue);'>
                    <strong style='color: #b38600; font-size: 1.1rem;'>🟡 Estado: Pendiente de Aprobación</strong><br>
                    Verifica la vista previa de la programación. Si todo es correcto, haz clic en <b>'Aprobar y Enviar'</b>.
                </div>
            """, unsafe_allow_html=True)
            
            mostrar_vista_previa(st.session_state['preview_mt_p']['html_draft'], height=550)
            
            c1, c2 = st.columns(2)
            if c1.button("✅ Aprobar y Programar Ventana", type="primary", use_container_width=True):
                preview = st.session_state['preview_mt_p']
                db_data = preview['db_data']
                t_args = preview['template_args']
                
                conn_mt = DBManager.get_conn()
                if conn_mt:
                    cursor_mt = conn_mt.cursor(dictionary=True)
                    try:
                        cursor_mt.execute("SELECT c.siguiente_valor, s.codigo FROM consecutivo_serie c JOIN serie s ON c.serie_id = s.id WHERE c.serie_id = %s FOR UPDATE", (db_data['serie_id'],))
                        row = cursor_mt.fetchone()
                        nuevo_num_mt_real = row['siguiente_valor']
                        codigo_serie_mt_real = row['codigo']
                        
                        cursor_mt.execute("UPDATE consecutivo_serie SET siguiente_valor = siguiente_valor + 1 WHERE serie_id = %s", (db_data['serie_id'],))
                        
                        consecutivo_real_mt = f"{codigo_serie_mt_real}-{nuevo_num_mt_real}"
                        asunto_final_real_mt = db_data['asunto_ui'].replace(db_data['consecutivo_preview'], consecutivo_real_mt)
                        
                        template_mt = Template(preview['template_html'])
                        html_final = template_mt.render(consecutivo=consecutivo_real_mt, **t_args)
                        
                        sql_comunicado_mt = """
                            INSERT INTO comunicado 
                            (plataforma_id, tipo_comunicado_id, serie_id, consecutivo_num, asunto_final, html_final, 
                            descripcion, afectacion, analista_id, servicio_id, estado, fecha_creacion)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        valores_comunicado_mt = (
                            db_data['plataforma_id'], db_data['tipo_comunicado_id'], db_data['serie_id'], consecutivo_real_mt,
                            asunto_final_real_mt, html_final, db_data['desc_bd_mt'], db_data['afectacion_mt'], 
                            db_data['analista_id'], db_data['servicio_id'], 'Abierto', db_data['inicio_dt']
                        )
                        cursor_mt.execute(sql_comunicado_mt, valores_comunicado_mt)
                        id_nuevo_comunicado_mt = cursor_mt.lastrowid
                        
                        lista_emails_mt = [e.strip() for e in db_data['correos_input'].split(",") if e.strip()]
                        emails_json_mt = json.dumps(lista_emails_mt)
                        
                        sql_dest_mt = "INSERT INTO comunicado_destinatario (comunicado_id, tercero_id, email, estado, detalle) VALUES (%s, %s, %s, %s, %s)"
                        cursor_mt.execute(sql_dest_mt, (id_nuevo_comunicado_mt, db_data['tercero_id'], emails_json_mt, 'Enviado', "Mantenimiento Programado"))
                        
                        conn_mt.commit()

                        msg_correo = ""
                        if db_data['correos_input'].strip() != "":
                            exito_correo_mt, desc_correo_mt = enviar_correo(db_data['correos_input'], asunto_final_real_mt, html_final)
                            if exito_correo_mt: msg_correo = "📧 Correo de ventana enviado."
                            else: msg_correo = f"⚠️ Fallo enviando correo: {desc_correo_mt}"
                        
                        st.session_state['success_msg_mt'] = f"✅ Ventana {consecutivo_real_mt} guardada exitosamente. {msg_correo}"
                        del st.session_state['preview_mt_p']
                        st.rerun()
                        
                    except Error as e:
                        conn_mt.rollback()
                        logging.error(f"Error atómico en Mantenimiento: {e}")
                        st.error(f"Error de base de datos.")
                    finally:
                        cursor_mt.close()
                        conn_mt.close()
                        
            if c2.button("❌ Editar / Cancelar", use_container_width=True):
                if 'backup' in st.session_state['preview_mt_p']:
                    for k, v in st.session_state['preview_mt_p']['backup'].items():
                        st.session_state[k] = v
                del st.session_state['preview_mt_p']
                st.rerun()

        else:
            col_m1, col_m2, col_m3 = st.columns(3)
            with col_m1:
                analista_nombres = [f"{a['nombre']} {a['apellido']}" for a in analistas]
                nombre_actual_mt = f"{USUARIO_ACTUAL['nombre']} {USUARIO_ACTUAL['apellido']}"
                try: idx_actual_mt = analista_nombres.index(nombre_actual_mt)
                except ValueError: idx_actual_mt = 0
                
                analista_nom_mt = st.selectbox("Analista (Auto-asignado)", analista_nombres, index=idx_actual_mt, disabled=not ES_ADMIN, key="sel_analista_mt")
                analista_sel_mt = next(a for a in analistas if f"{a['nombre']} {a['apellido']}" == analista_nom_mt)
                
                plat_nombres_mt = [p['nombre'] for p in plataformas]
                plat_nom_mt = st.selectbox("Plataforma", plat_nombres_mt, key="sel_plat_mt")
                plataforma_sel_mt = next(p for p in plataformas if p['nombre'] == plat_nom_mt)
                
                afectacion_mt = st.selectbox("Afectación", ["Afecta Disponibilidad", "Afectación Parcial", "No Afecta"], key="sel_afect_mt")
                
            with col_m2:
                serv_nombres_mt = [s['nombre'] for s in servicios]
                serv_nom_mt = st.selectbox("Servicio en Mantenimiento", serv_nombres_mt, key="sel_serv_mt")
                servicio_sel_mt = next(s for s in servicios if s['nombre'] == serv_nom_mt)
                
                terceros_asociados_mt = cargar_terceros_por_servicio(servicio_sel_mt['id'])
                if terceros_asociados_mt:
                    ter_nombres_mt = [t['nombre'] for t in terceros_asociados_mt]
                    ter_nom_mt = st.selectbox("Tercero / Aliado", ter_nombres_mt, key="sel_terc_mt")
                    tercero_sel_mt = next(t for t in terceros_asociados_mt if t['nombre'] == ter_nom_mt)
                else:
                    st.selectbox("Tercero / Aliado", ["N/A"], disabled=True, key="sel_terc_na_mt")
                    tercero_sel_mt = {'id': None, 'nombre': 'N/A'}
                    
            with col_m3:
                tipo_nombres = [t['nombre'] for t in tipos]
                idx_tipo_mt = 0
                mantenimiento_existe = False
                for i, t in enumerate(tipos):
                    if "mantenimiento" in t['nombre'].lower():
                        idx_tipo_mt = i
                        mantenimiento_existe = True
                        break
                
                if not mantenimiento_existe: st.warning("⚠️ Falta crear el tipo 'Mantenimiento' en tu base de datos.")
                        
                tipo_nom_mt = st.selectbox("Tipo Comunicado", tipo_nombres, index=idx_tipo_mt, key="sel_tipo_mt")
                tipo_sel_mt = next(t for t in tipos if t['nombre'] == tipo_nom_mt)
                
                if plantillas:
                    plantillas_filtradas_mt = [p for p in plantillas if p.get('tipo_comunicado_id') == tipo_sel_mt['id']]
                    
                    if plataforma_sel_mt: 
                        plantillas_filtradas_mt = [p for p in plantillas_filtradas_mt if p.get('plataforma_id') == plataforma_sel_mt['id'] or p.get('plataforma_id') is None]
                        
                    if plantillas_filtradas_mt:
                        kw_ini = ["inicio", "programad", "preventiv"]
                        
                        plantillas_usar_ini = [p for p in plantillas_filtradas_mt if any(kw in p['asunto'].lower() for kw in kw_ini)]
                        if not plantillas_usar_ini:
                            plantillas_usar_ini = plantillas_filtradas_mt

                        idx_plant_mt = 0
                        plant_opciones_mt = [f"Plantilla {p['id']} - {p['asunto']}" for p in plantillas_usar_ini]
                        plant_nom_mt = st.selectbox("Plantilla BD", plant_opciones_mt, index=idx_plant_mt, key="sel_plant_mt")
                        plantilla_sel_mt = next(p for p in plantillas_usar_ini if f"Plantilla {p['id']} - {p['asunto']}" == plant_nom_mt)
                    else:
                        st.warning("No hay plantilla para la plataforma y tipo seleccionados.")
                        plantilla_sel_mt = None
                else:
                    st.warning("No hay plantillas en la base de datos.")
                    plantilla_sel_mt = None

            with st.form("form_mantenimiento_prog", clear_on_submit=False):
                st.subheader("📅 Tiempos Estimados de la Ventana")
                col_f1, col_f2 = st.columns(2)
                
                with col_f1:
                    col_d1, col_h1 = st.columns(2)
                    with col_d1: fecha_inicio_mt = st.date_input("Fecha Inicio Ventana", datetime.date.today(), key="in_fecha_ini_mt")
                    with col_h1: hora_inicio_mt = st.time_input("Hora Inicio", key="in_hora_ini_mt")
                    
                    col_d2, col_h2 = st.columns(2)
                    with col_d2: fecha_fin_mt = st.date_input("Fecha Fin Ventana", datetime.date.today(), key="in_fecha_fin_mt")
                    with col_h2: hora_fin_mt = st.time_input("Hora Fin", key="in_hora_fin_mt")
                    
                    inicio_dt_mt = datetime.datetime.combine(fecha_inicio_mt, hora_inicio_mt)
                    fin_dt_mt = datetime.datetime.combine(fecha_fin_mt, hora_fin_mt)
                    tiempo_estimado_calc = calcular_tiempo_transcurrido(inicio_dt_mt, fin_dt_mt)
                    st.info(f"⏱️ **Tiempo estimado total:** {tiempo_estimado_calc}")

                with col_f2:
                    codigo_serie_mt, num_siguiente_mt = obtener_siguiente_consecutivo_preview(tipo_sel_mt['serie_id'])
                    consecutivo_gen_mt = f"{codigo_serie_mt}-{num_siguiente_mt}"
                    llave_cons_mt = f"cons_mt_{servicio_sel_mt['id']}_{tipo_sel_mt['id']}"
                    st.text_input("Consecutivo (Preview)", value=consecutivo_gen_mt, disabled=True, key=llave_cons_mt)
                    
                    es_global_mt = plataforma_sel_mt['nombre'].upper() == "GENERAL"
                    es_masiva_mt = servicio_sel_mt['nombre'].upper() == plataforma_sel_mt['nombre'].upper()
                    
                    if es_global_mt or es_masiva_mt:
                        asunto_gen_mt = f"{consecutivo_gen_mt} - Comunicado Ventana de Mantenimiento Global - {plataforma_sel_mt['nombre']}"
                        label_dest_mt = "Destinatarios (Globales/Masivo)"
                    else:
                        tercero_nom_mtt = tercero_sel_mt['nombre']
                        texto_tercero_mtt = f" {tercero_nom_mtt}" if tercero_nom_mtt != "N/A" else ""
                        asunto_gen_mt = f"{consecutivo_gen_mt} - Comunicado de Ventana de Mantenimiento con {servicio_sel_mt['nombre']}{texto_tercero_mtt}"
                        label_dest_mt = "Destinatarios"
                    
                    terc_mt_id_str = str(tercero_sel_mt.get('id', 'NA'))
                    llave_asunto_mt = f"asunto_mt_{servicio_sel_mt['id']}_{terc_mt_id_str}"
                    asunto_modificado_mt_ui = st.text_input("Asunto Final", value=asunto_gen_mt, key=llave_asunto_mt)
                    
                    lista_correos_mt = cargar_correos_segmentados(servicio_sel_mt['id'], plataforma_sel_mt['id'], servicio_sel_mt['nombre'], plataforma_sel_mt['nombre'])
                    correo_sug_mt = ", ".join(lista_correos_mt) if lista_correos_mt else "soporte@empresa.com"
                    
                    llave_correos_mt = f"txt_corr_mt_{servicio_sel_mt['id']}"
                    correos_input_mt = st.text_area(label_dest_mt, value=correo_sug_mt, height=70, key=llave_correos_mt)
                    
                texto_opcion_mt = st.selectbox("Texto Base", list(TEXTOS_MANTENIMIENTO.keys()), key="sel_textb_mt")
                
                tercero_mt_str = tercero_sel_mt['nombre'] if tercero_sel_mt['nombre'] != 'N/A' else 'el proveedor'
                if es_global_mt or es_masiva_mt: tercero_mt_str = "todos los proveedores"
                
                texto_mt_formateado = TEXTOS_MANTENIMIENTO[texto_opcion_mt].format(tercero=tercero_mt_str, servicio=servicio_sel_mt['nombre'])
                llave_desc_mt = f"desc_mt_{servicio_sel_mt['id']}_{terc_mt_id_str}_{texto_opcion_mt}"
                descripcion_final_mt = st.text_area("Descripción de Tareas a Realizar", value=texto_mt_formateado, height=80, key=llave_desc_mt)
                
                submit_prog_mt = st.form_submit_button("Generar Vista Previa", type="primary")
                
                if submit_prog_mt:
                    if not plantilla_sel_mt: st.toast("Falta configurar una plantilla en la BD", icon="⚠️")
                    elif fin_dt_mt <= inicio_dt_mt: st.toast("La fecha de fin debe ser posterior al inicio", icon="⚠️")
                    elif not plataforma_sel_mt: st.error("No se puede generar: Debe seleccionar una Plataforma.")
                    else:
                        desc_bd_mt = f"{descripcion_final_mt}\n\n[Ventana Programada: {formatear_fecha_es(fecha_inicio_mt, hora_inicio_mt)} hasta {formatear_fecha_es(fecha_fin_mt, hora_fin_mt)} - Duración: {tiempo_estimado_calc}]"
                        
                        if es_global_mt or es_masiva_mt:
                            servicio_para_plantilla = "General / Masivo"
                            cliente_para_plantilla = "Todos"
                        else:
                            servicio_para_plantilla = f"{servicio_sel_mt['nombre']}"
                            if tercero_sel_mt['nombre'] != 'N/A': servicio_para_plantilla += f" - {tercero_sel_mt['nombre']}"
                            cliente_para_plantilla = tercero_sel_mt['nombre']

                        template_args_mt = {
                            'fecha_comunicado': formatear_fecha_es(datetime.date.today(), datetime.datetime.now().time()),
                            'fecha_inicio': formatear_fecha_es(fecha_inicio_mt, hora_inicio_mt),
                            'fecha_fin': formatear_fecha_es(fecha_fin_mt, hora_fin_mt),
                            'tiempo_estimado': tiempo_estimado_calc,
                            'servicio': servicio_para_plantilla, 
                            'descripcion': descripcion_final_mt,
                            'cliente': cliente_para_plantilla 
                        }

                        template_mt = Template(plantilla_sel_mt['html'])
                        html_renderizado_draft = template_mt.render(consecutivo=consecutivo_gen_mt, **template_args_mt)
                        
                        backup = {k: st.session_state[k] for k in st.session_state.keys() if ('_mt' in k) and not k.startswith('btn_') and 'FormSubmitter' not in k}

                        st.session_state['preview_mt_p'] = {
                            'html_draft': html_renderizado_draft,
                            'template_html': plantilla_sel_mt['html'],
                            'template_args': template_args_mt,
                            'backup': backup,
                            'db_data': {
                                'plataforma_id': plataforma_sel_mt['id'],
                                'tipo_comunicado_id': tipo_sel_mt['id'],
                                'serie_id': tipo_sel_mt['serie_id'],
                                'asunto_ui': asunto_modificado_mt_ui,
                                'consecutivo_preview': consecutivo_gen_mt,
                                'desc_bd_mt': desc_bd_mt,
                                'afectacion_mt': afectacion_mt,
                                'analista_id': analista_sel_mt['id'],
                                'servicio_id': servicio_sel_mt['id'],
                                'inicio_dt': inicio_dt_mt,
                                'tercero_id': tercero_sel_mt.get('id'),
                                'correos_input': correos_input_mt
                            }
                        }
                        st.rerun()

    else: # MODO: FINALIZAR VENTANA EXISTENTE
        if 'preview_mt_f' in st.session_state:
            st.markdown("""
                <div style='background-color: rgba(255, 193, 7, 0.15); padding: 12px; border-radius: 8px; border-left: 5px solid #ffc107; margin-bottom: 20px; color: var(--cetacean-blue);'>
                    <strong style='color: #b38600; font-size: 1.1rem;'>🟡 Estado: Pendiente de Aprobación</strong><br>
                    Verifica la vista previa del cierre de la ventana. Si todo es correcto, haz clic en <b>'Aprobar y Finalizar'</b>.
                </div>
            """, unsafe_allow_html=True)
            
            mostrar_vista_previa(st.session_state['preview_mt_f']['html'], height=550)
            
            c1, c2 = st.columns(2)
            if c1.button("✅ Aprobar y Finalizar Ventana", type="primary", use_container_width=True):
                preview = st.session_state['preview_mt_f']
                conn_mf = DBManager.get_conn()
                if conn_mf:
                    cursor_mf = conn_mf.cursor()
                    try:
                        sql_update_mf = "UPDATE comunicado SET estado = 'Cerrado', solucion_aplicada = %s, fecha_envio = %s WHERE id = %s"
                        cursor_mf.execute(sql_update_mf, (preview['solucion_interna'], preview['fecha_hora_cierre'], preview['comunicado_id']))
                        
                        emails_json_ci_mf = json.dumps([e.strip() for e in preview['correos_finales_ci'].split(",") if e.strip()])
                        
                        sql_dest_ci_mf = "INSERT INTO comunicado_destinatario (comunicado_id, tercero_id, email, estado, detalle) VALUES (%s, %s, %s, %s, %s)"
                        cursor_mf.execute(sql_dest_ci_mf, (preview['comunicado_id'], preview['tercero_id_ci'], emails_json_ci_mf, 'Cierre Enviado', preview['solucion_interna']))
                        conn_mf.commit()
                        
                        msg_correo = ""
                        if preview['correos_finales_ci'].strip() != "":
                            exito_correo_mf, desc_correo_mf = enviar_correo(preview['correos_finales_ci'], preview['asunto_norm'], preview['html'])
                            if exito_correo_mf: msg_correo = "📧 Correo de fin de ventana enviado."
                            else: msg_correo = f"⚠️ Fallo enviando correo: {desc_correo_mf}"

                        st.session_state['success_msg_mt'] = f"✅ Ventana {preview['consecutivo']} finalizada exitosamente. {msg_correo}"
                        del st.session_state['preview_mt_f']
                        st.rerun()
                        
                    except Error as e:
                        conn_mf.rollback()
                        logging.error(f"Error cerrando Mantenimiento: {e}")
                        st.error(f"Error en BD.")
                    finally:
                        cursor_mf.close()
                        conn_mf.close()

            if c2.button("❌ Editar / Cancelar", use_container_width=True):
                if 'backup' in st.session_state['preview_mt_f']:
                    for k, v in st.session_state['preview_mt_f']['backup'].items():
                        st.session_state[k] = v
                del st.session_state['preview_mt_f']
                st.rerun()

        else:
            mantenimientos_abiertos = mant_abiertos
            if not mantenimientos_abiertos:
                st.info("No hay Ventanas de Mantenimiento abiertas pendientes por finalizar.")
            else:
                col_sel1_mf, col_sel2_mf = st.columns(2)
                with col_sel1_mf:
                    dic_mant = {}
                    for c in mantenimientos_abiertos:
                        asunto = c.get('asunto_final') or ''
                        cons = c.get('consecutivo_num') or ''
                        label = asunto if (cons and cons in asunto) else f"{cons} - {asunto}"
                        dic_mant[label] = c
                        
                    abiertos_opc_mf = list(dic_mant.keys())
                    abierto_nom_mf = st.selectbox("Ventana Abierta a Finalizar", abiertos_opc_mf, key="sel_abierto_mf")
                    comunicado_cierre_mf = dic_mant[abierto_nom_mf]
                    
                with col_sel2_mf:
                    if plantillas:
                        plat_id_cierre_mt = comunicado_cierre_mf.get('plataforma_id')
                        tipo_id_cierre_mt = comunicado_cierre_mf.get('tipo_comunicado_id')
                        
                        plantillas_filtradas_mf = [p for p in plantillas if p.get('tipo_comunicado_id') == tipo_id_cierre_mt]
                        
                        if plat_id_cierre_mt: 
                            plantillas_filtradas_mf = [p for p in plantillas_filtradas_mf if p.get('plataforma_id') == plat_id_cierre_mt or p.get('plataforma_id') is None]

                        if plantillas_filtradas_mf:
                            kw_fin = ["fin", "cierre", "finalizad", "completad", "terminad"]
                            
                            plantillas_usar = [p for p in plantillas_filtradas_mf if any(kw in p['asunto'].lower() for kw in kw_fin)]
                            if not plantillas_usar:
                                plantillas_usar = plantillas_filtradas_mf

                            idx_cierre_mf = 0
                            plant_opc_mf = [f"Plantilla {p['id']} - {p['asunto']}" for p in plantillas_usar]
                            plant_cierre_nom_mf = st.selectbox("Plantilla de Cierre (Fin Ventana)", plant_opc_mf, index=idx_cierre_mf, key="sel_plant_mf")
                            plantilla_cierre_sel_mf = next(p for p in plantillas_usar if f"Plantilla {p['id']} - {p['asunto']}" == plant_cierre_nom_mf)
                        else:
                            plantilla_cierre_sel_mf = None
                            st.warning("No hay plantilla para esta plataforma.")
                    else:
                        plantilla_cierre_sel_mf = None
                        st.warning("No hay plantillas configuradas.")

                with st.form("form_finalizar_mantenimiento", clear_on_submit=False):
                    col_fm1, col_fm2 = st.columns(2)
                    with col_fm1:
                        col_d3, col_h3 = st.columns(2)
                        with col_d3: fecha_cierre_mf = st.date_input("Fecha Finalización Real", datetime.date.today(), key="in_fecha_ci_mf")
                        with col_h3: hora_cierre_mf = st.time_input("Hora Finalización Real", key="in_hora_ci_mf")
                        
                        texto_fin_mt_formateado = TEXTOS_CIERRE["Fin de Mantenimiento"].format(
                            tercero=comunicado_cierre_mf.get('tercero_nom') or 'el proveedor',
                            servicio=comunicado_cierre_mf.get('servicio_nom', '')
                        )
                        
                        llave_desc_mf = f"desc_mf_{comunicado_cierre_mf['id']}"
                        descripcion_publica_mf = st.text_area("Descripción Pública de Finalización", value=texto_fin_mt_formateado, height=100, key=llave_desc_mf)
                        
                        lista_fb_mf = cargar_correos_segmentados(
                            comunicado_cierre_mf['servicio_id'], 
                            comunicado_cierre_mf['plataforma_id'], 
                            comunicado_cierre_mf['servicio_nom'], 
                            comunicado_cierre_mf.get('plataforma_nom', '')
                        )
                        
                        emails_apertura_json_mf = comunicado_cierre_mf.get('emails_apertura')
                        if emails_apertura_json_mf:
                            try:
                                lista_corr_heredados_mf = json.loads(emails_apertura_json_mf)
                                correos_input_ci_mf = ", ".join(lista_corr_heredados_mf)
                            except:
                                correos_input_ci_mf = ", ".join(lista_fb_mf) if lista_fb_mf else "soporte@empresa.com"
                        else:
                            correos_input_ci_mf = ", ".join(lista_fb_mf) if lista_fb_mf else "soporte@empresa.com"
                        
                        es_global_mf = comunicado_cierre_mf.get('plataforma_nom', '').upper() == 'GENERAL'
                        es_masiva_mf = comunicado_cierre_mf['servicio_nom'].upper() == comunicado_cierre_mf.get('plataforma_nom', '').upper()
                        
                        llave_correos_mf = f"txt_corr_mf_{comunicado_cierre_mf['id']}"
                        label_dest_fin_mt = "Destinatarios (Globales/Masivo)" if (es_global_mf or es_masiva_mf) else "Destinatarios"
                        correos_finales_ci_mf = st.text_area(label_dest_fin_mt, value=correos_input_ci_mf, height=70, key=llave_correos_mf)
                        
                    with col_fm2:
                        tercero_nom_ci_mf = comunicado_cierre_mf.get('tercero_nom')
                        texto_tercero_ci_mf = f" {tercero_nom_ci_mf}" if tercero_nom_ci_mf else ""
                        
                        if es_global_mf or es_masiva_mf:
                            asunto_norm_mf = f"Fin de Ventana de Mantenimiento Global - {comunicado_cierre_mf.get('plataforma_nom', '')}"
                        else:
                            asunto_norm_mf = f"{comunicado_cierre_mf['consecutivo_num']} - Fin de Ventana de Mantenimiento con {comunicado_cierre_mf['servicio_nom']}{texto_tercero_ci_mf}"
                        
                        llave_asunto_mf = f"asunto_mf_{comunicado_cierre_mf['id']}"
                        st.text_input("Asunto Cierre", value=asunto_norm_mf, disabled=True, key=llave_asunto_mf)
                        
                        llave_sol_mf = f"sol_mf_{comunicado_cierre_mf['id']}"
                        solucion_interna_mf = st.text_area("Comentarios / Labores realizadas (Interno)", height=100, key=llave_sol_mf)
                        
                    submit_fin_mf = st.form_submit_button("Generar Vista Previa", type="primary")
                    
                    if submit_fin_mf:
                        if not plantilla_cierre_sel_mf: st.toast("Falta configurar plantilla de fin de ventana", icon="⚠️")
                        else:
                            fecha_hora_cierre_mf = datetime.datetime.combine(fecha_cierre_mf, hora_cierre_mf)
                            tiempo_real_calc = calcular_tiempo_transcurrido(comunicado_cierre_mf['fecha_creacion'], fecha_hora_cierre_mf)
                            
                            if es_global_mf or es_masiva_mf:
                                servicio_cierre_plantilla = "General / Masivo"
                                cliente_cierre_plantilla = "Todos"
                            else:
                                servicio_cierre_plantilla = comunicado_cierre_mf['servicio_nom']
                                cliente_cierre_plantilla = tercero_nom_ci_mf if tercero_nom_ci_mf else "Cliente"

                            template_cierre_mf = Template(plantilla_cierre_sel_mf['html'])
                            html_cierre_render_mf = template_cierre_mf.render(
                                consecutivo=comunicado_cierre_mf['consecutivo_num'], 
                                fecha_comunicado=formatear_fecha_es(datetime.date.today(), datetime.datetime.now().time()),
                                servicio=servicio_cierre_plantilla, 
                                fecha_inicio=formatear_fecha_es(comunicado_cierre_mf['fecha_creacion'], comunicado_cierre_mf['fecha_creacion']),
                                fecha_cierre=formatear_fecha_es(fecha_cierre_mf, hora_cierre_mf),
                                descripcion_novedad=comunicado_cierre_mf['descripcion'],
                                tiempo_transcurrido=tiempo_real_calc,
                                descripcion_cierre=descripcion_publica_mf,
                                cliente=cliente_cierre_plantilla 
                            )
                            
                            backup = {k: st.session_state[k] for k in st.session_state.keys() if ('_mf' in k) and not k.startswith('btn_') and 'FormSubmitter' not in k}

                            st.session_state['preview_mt_f'] = {
                                'html': html_cierre_render_mf,
                                'solucion_interna': solucion_interna_mf,
                                'fecha_hora_cierre': fecha_hora_cierre_mf,
                                'comunicado_id': comunicado_cierre_mf['id'],
                                'tercero_id_ci': comunicado_cierre_mf.get('tercero_id'),
                                'correos_finales_ci': correos_finales_ci_mf,
                                'asunto_norm': asunto_norm_mf,
                                'consecutivo': comunicado_cierre_mf['consecutivo_num'],
                                'backup': backup
                            }
                            st.rerun()
