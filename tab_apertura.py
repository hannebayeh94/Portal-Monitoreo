import streamlit as st
import datetime
import json
import logging
from jinja2 import Template
from db import DBManager, Error
from utils import mostrar_vista_previa, formatear_fecha_es, calcular_tiempo_transcurrido
from email_service import enviar_correo, TEXTOS_APERTURA
from queries import cargar_terceros_por_servicio, cargar_correos_segmentados, obtener_siguiente_consecutivo_preview

def render_tab_apertura(analistas, plataformas, tipos, servicios, plantillas, USUARIO_ACTUAL, ES_ADMIN, ES_CORPORATE):
    if 'success_msg_ap' in st.session_state:
        st.success(st.session_state['success_msg_ap'])
        del st.session_state['success_msg_ap']
            
    # LÓGICA DE RENDERIZADO CONDICIONAL DE VISTA PREVIA
    if 'preview_ap' in st.session_state:
        st.markdown("""
            <div style='background-color: rgba(255, 193, 7, 0.15); padding: 12px; border-radius: 8px; border-left: 5px solid #ffc107; margin-bottom: 20px; color: var(--cetacean-blue);'>
                <strong style='color: #b38600; font-size: 1.1rem;'>🟡 Estado: Pendiente de Aprobación</strong><br>
                Verifica la vista previa del comunicado. Si todo es correcto, haz clic en <b>'Aprobar y Enviar'</b>. Si necesitas ajustar algo, haz clic en <b>'Editar / Cancelar'</b>.
            </div>
        """, unsafe_allow_html=True)
        
        mostrar_vista_previa(st.session_state['preview_ap']['html_draft'], height=550)
        
        c1, c2 = st.columns(2)
        if c1.button("✅ Aprobar y Enviar Novedad", type="primary", use_container_width=True):
            preview = st.session_state['preview_ap']
            db_data = preview['db_data']
            t_args = preview['template_args']
            
            conn_save = DBManager.get_conn()
            if conn_save:
                cursor_save = conn_save.cursor(dictionary=True)
                try:
                    cursor_save.execute("SELECT c.siguiente_valor, s.codigo FROM consecutivo_serie c JOIN serie s ON c.serie_id = s.id WHERE c.serie_id = %s FOR UPDATE", (db_data['serie_id'],))
                    row = cursor_save.fetchone()
                    nuevo_num_real = row['siguiente_valor']
                    codigo_serie_real = row['codigo']
                    
                    cursor_save.execute("UPDATE consecutivo_serie SET siguiente_valor = siguiente_valor + 1 WHERE serie_id = %s", (db_data['serie_id'],))
                    
                    consecutivo_real = f"{codigo_serie_real}-{nuevo_num_real}"
                    asunto_final_real = db_data['asunto_ui'].replace(db_data['consecutivo_preview'], consecutivo_real)
                    
                    template = Template(preview['template_html'])
                    html_final = template.render(consecutivo=consecutivo_real, **t_args)
                    
                    sql_comunicado = """
                        INSERT INTO comunicado 
                        (plataforma_id, tipo_comunicado_id, serie_id, consecutivo_num, asunto_final, html_final, 
                        descripcion, afectacion, analista_id, servicio_id, estado, fecha_creacion)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    valores_comunicado = (
                        db_data['plataforma_id'], db_data['tipo_comunicado_id'], db_data['serie_id'], consecutivo_real,
                        asunto_final_real, html_final, db_data['descripcion'], db_data['afectacion'], 
                        db_data['analista_id'], db_data['servicio_id'], db_data['estado'], db_data['fecha_creacion']
                    )
                    cursor_save.execute(sql_comunicado, valores_comunicado)
                    id_nuevo_comunicado = cursor_save.lastrowid
                    
                    lista_emails = [e.strip() for e in db_data['correos_input'].split(",") if e.strip()]
                    emails_json = json.dumps(lista_emails)
                    
                    sql_dest = "INSERT INTO comunicado_destinatario (comunicado_id, tercero_id, email, estado, detalle) VALUES (%s, %s, %s, %s, %s)"
                    cursor_save.execute(sql_dest, (id_nuevo_comunicado, db_data['tercero_id'], emails_json, 'Enviado', db_data['diagnostico_falla']))
                    
                    conn_save.commit()

                    msg_correo = ""
                    if db_data['es_externa'] and db_data['correos_input'].strip() != "":
                        exito_correo, desc_correo = enviar_correo(db_data['correos_input'], asunto_final_real, html_final)
                        if exito_correo: msg_correo = "📧 Correo enviado."
                        else: msg_correo = f"⚠️ Fallo al enviar correo: {desc_correo}"
                        
                    st.session_state['success_msg_ap'] = f"✅ Novedad {consecutivo_real} registrada. {msg_correo}"
                    del st.session_state['preview_ap']
                    st.rerun()
                    
                except Error as e:
                    conn_save.rollback()
                    logging.error(f"Error guardando apertura atómica: {e}")
                    st.error("Ocurrió un error en la base de datos al intentar guardar.")
                finally:
                    cursor_save.close()
                    conn_save.close()
                    
        if c2.button("❌ Editar / Cancelar", use_container_width=True):
            if 'backup' in st.session_state['preview_ap']:
                for k, v in st.session_state['preview_ap']['backup'].items():
                    st.session_state[k] = v
            del st.session_state['preview_ap']
            st.rerun()
            
    else: # MODO FORMULARIO NORMAL
        st.subheader("🛠️ 1. Registro del Evento Técnico y Clasificación")
        
        col1, col2, col3 = st.columns(3)
        with col1:
            analista_nombres = [f"{a['nombre']} {a['apellido']}" for a in analistas]
            nombre_actual = f"{USUARIO_ACTUAL['nombre']} {USUARIO_ACTUAL['apellido']}"
            try: idx_actual = analista_nombres.index(nombre_actual)
            except ValueError: idx_actual = 0
                
            analista_nom = st.selectbox("Analista (Auto-asignado)", analista_nombres, index=idx_actual, disabled=not ES_ADMIN, key="sel_analista_ap")
            analista_sel = next(a for a in analistas if f"{a['nombre']} {a['apellido']}" == analista_nom)
            
            plat_nombres = [p['nombre'] for p in plataformas]
            plat_nom = st.selectbox("Plataforma", plat_nombres, key="sel_plat_ap")
            plataforma_sel = next(p for p in plataformas if p['nombre'] == plat_nom)
            
            afectacion = st.selectbox("Afectación", ["Afecta Disponibilidad", "Afectación Parcial", "No Afecta"], key="sel_afect_ap")
            
        with col2:
            if ES_CORPORATE:
                servicios_permitidos = [s for s in servicios if s['nombre'].upper() == 'ACQUIRING']
                if not servicios_permitidos: st.error("No existen servicios con el nombre 'ACQUIRING' en BD.")
                serv_nombres = [s['nombre'] for s in servicios_permitidos]
            else:
                serv_nombres = [s['nombre'] for s in servicios]
                
            if not serv_nombres: st.stop()
                
            serv_nom = st.selectbox("Servicio Afectado", serv_nombres, key="sel_serv_ap")
            servicio_sel = next(s for s in servicios if s['nombre'] == serv_nom)

            terceros_asociados = cargar_terceros_por_servicio(servicio_sel['id'])
            if terceros_asociados:
                ter_nombres = [t['nombre'] for t in terceros_asociados]
                ter_nom = st.selectbox("Tercero / Aliado", ter_nombres, key="sel_terc_ap")
                tercero_sel = next(t for t in terceros_asociados if t['nombre'] == ter_nom)
            else:
                st.selectbox("Tercero / Aliado", ["N/A"], disabled=True, key="sel_terc_na_ap")
                tercero_sel = {'id': None, 'nombre': 'N/A'}
                
        with col3:
            tipo_nombres = [t['nombre'] for t in tipos if t['nombre'].lower() != 'mantenimiento']
            idx_tipo_default = 0
            if servicio_sel['nombre'].upper() == 'SALDO':
                for i, nombre in enumerate(tipo_nombres):
                    if nombre.upper() == 'SALDO':
                        idx_tipo_default = i
                        break
            
            llave_tipo = f"sel_tipo_ap_{servicio_sel['id']}"
            tipo_nom = st.selectbox("Tipo Comunicado", tipo_nombres, index=idx_tipo_default, key=llave_tipo)
            tipo_sel = next(t for t in tipos if t['nombre'] == tipo_nom)
            
            if plantillas:
                plantillas_filtradas = [p for p in plantillas if p.get('tipo_comunicado_id') == tipo_sel['id']]
                
                if plataforma_sel: 
                    plantillas_filtradas = [p for p in plantillas_filtradas if p.get('plataforma_id') == plataforma_sel['id'] or p.get('plataforma_id') is None]
                    
                if plantillas_filtradas:
                    kw_apertura = ["base", "novedad", "sinsaldo", "apertura", "falla", "incidente", "caida"]
                    
                    plantillas_ap = [p for p in plantillas_filtradas if any(kw in p['asunto'].lower().replace(" ", "") for kw in kw_apertura)]
                    if not plantillas_ap: 
                        plantillas_ap = plantillas_filtradas
                    
                    idx_apertura_default = 0
                    if tipo_sel['nombre'].upper() == 'SALDO' or servicio_sel['nombre'].upper() == 'SALDO':
                        for i, p in enumerate(plantillas_ap):
                            if "sinsaldo" in p['asunto'].lower().replace(" ", ""):
                                idx_apertura_default = i
                                break
                                
                    plant_opciones = [f"Plantilla {p['id']} - {p['asunto']}" for p in plantillas_ap]
                    llave_plantilla = f"sel_plant_ap_{servicio_sel['id']}_{tipo_sel['id']}"
                    plant_nom = st.selectbox("Plantilla BD", plant_opciones, index=idx_apertura_default, key=llave_plantilla)
                    plantilla_sel = next(p for p in plantillas_ap if f"Plantilla {p['id']} - {p['asunto']}" == plant_nom)
                else:
                    st.warning("No hay plantillas de Apertura para la plataforma y tipo seleccionados.")
                    plantilla_sel = None
            else:
                st.warning("No hay plantillas en la base de datos.")
                plantilla_sel = None

        st.divider()
        
        with st.form("form_apertura_seguro", clear_on_submit=False):
            st.subheader("📢 2. Detalle de Falla y Textos del Comunicado")
            
            col_f1, col_f2 = st.columns(2)
            with col_f1:
                fecha_inicio = st.date_input("Fecha Inicio", datetime.date.today(), key="in_fecha_ap")
                hora_inicio = st.time_input("Hora Inicio", key="in_hora_ap")
                diagnostico_falla = st.text_area("Diagnóstico Falla (Interno)", height=100, key="txt_diag_ap")
                
            with col_f2:
                codigo_serie_pv, num_sig_pv = obtener_siguiente_consecutivo_preview(tipo_sel['serie_id'])
                consecutivo_preview = f"{codigo_serie_pv}-{num_sig_pv}"
                st.text_input("Consecutivo (Previsualización)", value=consecutivo_preview, disabled=True, help="El número real se asignará al momento de guardar.")
                
                tercero_nom = tercero_sel['nombre']
                
                es_global_ap = plataforma_sel['nombre'].upper() == "GENERAL"
                es_masiva_ap = servicio_sel['nombre'].upper() == plataforma_sel['nombre'].upper()
                
                if es_global_ap or es_masiva_ap:
                    asunto_gen = f"{consecutivo_preview} - Comunicado Novedad Global - {plataforma_sel['nombre']}"
                elif tipo_sel['nombre'].upper() == 'SALDO' or servicio_sel['nombre'].upper() == 'SALDO':
                    asunto_gen = f"{consecutivo_preview} - Comunicado de novedad con el cliente - {tercero_nom} sin saldo disponible"
                else:
                    texto_tercero = f" {tercero_nom}" if tercero_nom != "N/A" else ""
                    asunto_gen = f"{consecutivo_preview} Comunicado de Novedad con {servicio_sel['nombre']}{texto_tercero}"
                
                terc_id_str = str(tercero_sel.get('id', 'NA'))
                llave_asunto_ap = f"asunto_ap_{servicio_sel['id']}_{terc_id_str}_{tipo_sel['id']}"
                asunto_modificado_en_ui = st.text_input("Asunto Final", value=asunto_gen, key=llave_asunto_ap)
                
                lista_correos_bd = cargar_correos_segmentados(servicio_sel['id'], plataforma_sel['id'], servicio_sel['nombre'], plataforma_sel['nombre'])
                correo_sugerido = ", ".join(lista_correos_bd) if lista_correos_bd else "soporte@empresa.com"
                llave_correos_ap = f"txt_corr_ap_{servicio_sel['id']}"
                
                lbl_dest = "Destinatarios (Globales/Masivo)" if (es_global_ap or es_masiva_ap) else "Destinatarios (Desde BD)"
                correos_input = st.text_area(lbl_dest, value=correo_sugerido, height=100, key=llave_correos_ap)
                es_externa = st.checkbox("Comunicación Externa", value=True, key="chk_externa_ap")
                
            texto_opcion = st.selectbox("Texto Base de Apertura", list(TEXTOS_APERTURA.keys()), key="sel_texto_ap")
            
            tercero_str = tercero_sel['nombre'] if tercero_sel['nombre'] != 'N/A' else 'el proveedor'
            if es_global_ap or es_masiva_ap: tercero_str = "todos los proveedores"
            
            texto_base_formateado = TEXTOS_APERTURA[texto_opcion].format(tercero=tercero_str, servicio=servicio_sel['nombre'])
            llave_desc_ap = f"desc_ap_{servicio_sel['id']}_{terc_id_str}_{texto_opcion}"
            descripcion_final = st.text_area("Descripción Pública", value=texto_base_formateado, height=100, key=llave_desc_ap)
            
            submit_apertura = st.form_submit_button("Generar Vista Previa", type="primary")
            
            if submit_apertura:
                if not plantilla_sel: st.toast("Falta configurar una plantilla en la BD", icon="⚠️")
                elif not plataforma_sel: st.error("No se puede generar: Debe seleccionar una Plataforma.")
                else:
                    if es_global_ap or es_masiva_ap:
                        servicio_completo = "General / Masivo"
                        tercero_nom_template = "Todos"
                    else:
                        servicio_completo = f"{servicio_sel['nombre']}"
                        if tercero_sel['nombre'] != 'N/A': servicio_completo += f" - {tercero_sel['nombre']}"
                        tercero_nom_template = tercero_nom

                    template_args = {
                        'fecha_comunicado': formatear_fecha_es(datetime.date.today(), datetime.datetime.now().time()),
                        'fecha_inicio': formatear_fecha_es(fecha_inicio, hora_inicio),
                        'servicio': servicio_completo,
                        'descripcion': descripcion_final,
                        'cliente': tercero_nom_template,
                        'tiempo_novedad': calcular_tiempo_transcurrido(datetime.datetime.combine(fecha_inicio, hora_inicio), datetime.datetime.now())
                    }
                    
                    template = Template(plantilla_sel['html'])
                    html_renderizado_draft = template.render(consecutivo=consecutivo_preview, **template_args)
                    
                    backup = {k: st.session_state[k] for k in st.session_state.keys() if ('_ap' in k) and not k.startswith('btn_') and 'FormSubmitter' not in k}
                    
                    st.session_state['preview_ap'] = {
                        'html_draft': html_renderizado_draft,
                        'template_html': plantilla_sel['html'],
                        'template_args': template_args,
                        'backup': backup,
                        'db_data': {
                            'plataforma_id': plataforma_sel['id'],
                            'tipo_comunicado_id': tipo_sel['id'],
                            'serie_id': tipo_sel['serie_id'],
                            'asunto_ui': asunto_modificado_en_ui,
                            'consecutivo_preview': consecutivo_preview,
                            'descripcion': descripcion_final,
                            'afectacion': afectacion,
                            'analista_id': analista_sel['id'],
                            'servicio_id': servicio_sel['id'],
                            'estado': 'Abierto' if tipo_sel['nombre'] in ['Incidente', 'Saldo'] else 'Cerrado',
                            'fecha_creacion': datetime.datetime.combine(fecha_inicio, hora_inicio),
                            'tercero_id': tercero_sel.get('id'),
                            'diagnostico_falla': diagnostico_falla,
                            'correos_input': correos_input,
                            'es_externa': es_externa
                        }
                    }
                    st.rerun()
