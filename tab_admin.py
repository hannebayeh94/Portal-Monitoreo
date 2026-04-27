import streamlit as st
import logging
from db import DBManager, Error
from queries import obtener_todos_servicios, obtener_todos_terceros, cargar_terceros_por_servicio
from utils import es_correo_valido
from auth import hash_password

def render_tab_admin(plataformas):
    st.subheader("🛠️ Panel de Administración")
    
    if 'admin_msg' in st.session_state:
        st.success(st.session_state['admin_msg'])
        del st.session_state['admin_msg']

    st.markdown("Gestiona los catálogos del sistema: Servicios, Terceros, Relaciones y Correos.")

    admin_menu = st.selectbox("¿Qué deseas administrar?", [
        "Servicios", "Terceros (Aliados)", "Relacionar Servicio - Tercero", 
        "Correos de Servicios (Externos)", "Correos Internos (CC)", "Usuarios (Analistas)"
    ])
    st.divider()

    if admin_menu == "Servicios":
        todos_servicios = obtener_todos_servicios()
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            with st.form("form_nuevo_servicio", clear_on_submit=True):
                st.markdown("**Crear Nuevo Servicio**")
                nuevo_nom_serv = st.text_input("Nombre del Servicio")
                
                if st.form_submit_button("Crear Servicio", type="primary"):
                    if not nuevo_nom_serv.strip(): st.warning("El nombre no puede estar vacío.")
                    else:
                        DBManager.execute("INSERT INTO servicio (nombre, estado) VALUES (%s, TRUE)", (nuevo_nom_serv.upper().strip(),))
                        st.session_state['admin_msg'] = "Servicio creado con éxito."
                        st.cache_data.clear()
                        st.rerun()
        with col_s2:
            if todos_servicios:
                st.markdown("**Editar Servicio Existente**")
                dic_servicios = {s['nombre']: s for s in todos_servicios}
                serv_sel_nom = st.selectbox("Seleccionar Servicio", list(dic_servicios.keys()))
                serv_sel_data = dic_servicios[serv_sel_nom]
                
                with st.form("form_editar_servicio"):
                    nuevo_nom_edit = st.text_input("Editar Nombre", value=serv_sel_data['nombre'])
                    nuevo_estado_edit = st.checkbox("Servicio Activo", value=bool(serv_sel_data['estado']))
                    
                    if st.form_submit_button("Actualizar Servicio"):
                        conn_s = DBManager.get_conn()
                        if conn_s:
                            cursor_s = conn_s.cursor()
                            try:
                                cursor_s.execute("UPDATE servicio SET nombre=%s, estado=%s WHERE id=%s", (nuevo_nom_edit.upper().strip(), nuevo_estado_edit, serv_sel_data['id']))
                                conn_s.commit()
                                st.session_state['admin_msg'] = "Servicio actualizado exitosamente."
                                st.cache_data.clear()
                                st.rerun()
                            finally:
                                cursor_s.close()
                                conn_s.close()
            else: st.info("No hay servicios.")

    elif admin_menu == "Terceros (Aliados)":
        todos_terceros = obtener_todos_terceros()
        servs_activos = [s for s in obtener_todos_servicios() if s['estado']]
        
        col_t1, col_t2 = st.columns(2)
        with col_t1:
            with st.form("form_nuevo_tercero", clear_on_submit=True):
                st.markdown("**Crear Nuevo Tercero / Aliado**")
                nuevo_nom_terc = st.text_input("Nombre del Tercero")
                nombres_servicios = [s['nombre'] for s in servs_activos]
                servicios_seleccionados = st.multiselect("Asociar a Servicios (Opcional)", nombres_servicios)
                correos_tercero = st.text_area("Correos asociados (separados por coma o salto de línea)")
                
                if st.form_submit_button("Crear Tercero y Matricular", type="primary"):
                    if not nuevo_nom_terc.strip(): st.warning("El nombre no puede estar vacío.")
                    else:
                        conn_t = DBManager.get_conn()
                        if conn_t:
                            cursor_t = conn_t.cursor()
                            try:
                                cursor_t.execute("INSERT INTO tercero (nombre, estado) VALUES (%s, TRUE)", (nuevo_nom_terc.upper().strip(),))
                                nuevo_tercero_id = cursor_t.lastrowid

                                if servicios_seleccionados:
                                    lista_correos_limpios = [c.strip().lower() for c in correos_tercero.replace('\n', ',').split(',') if c.strip() and es_correo_valido(c.strip())]
                                    for nom_serv in servicios_seleccionados:
                                        serv_id = next(s['id'] for s in servs_activos if s['nombre'] == nom_serv)
                                        cursor_t.execute("INSERT INTO servicio_tercero (servicio_id, tercero_id) VALUES (%s, %s)", (serv_id, nuevo_tercero_id))
                                        
                                        for email in lista_correos_limpios:
                                            cursor_t.execute("SELECT id FROM servicio_correo WHERE servicio_id=%s AND email=%s AND plataforma_id IS NULL AND (tercero_id=%s OR tercero_id IS NULL)", (serv_id, email, nuevo_tercero_id))
                                            if not cursor_t.fetchone():
                                                cursor_t.execute("INSERT INTO servicio_correo (servicio_id, nombre, email, estado, plataforma_id, tercero_id) VALUES (%s, %s, %s, TRUE, NULL, %s)", 
                                                                 (serv_id, nuevo_nom_terc.strip(), email, nuevo_tercero_id))
                                                    
                                conn_t.commit()
                                if servicios_seleccionados and correos_tercero: st.session_state['admin_msg'] = "Tercero creado, asociado a servicios y correos matriculados con éxito."
                                elif servicios_seleccionados: st.session_state['admin_msg'] = "Tercero creado y asociado a servicios con éxito (sin correos)."
                                else: st.session_state['admin_msg'] = "Tercero creado con éxito."
                                    
                                st.cache_data.clear()
                                st.rerun()
                            except Error as e:
                                conn_t.rollback()
                                logging.error(f"Error creando tercero: {e}")
                            finally:
                                cursor_t.close()
                                conn_t.close()

        with col_t2:
            if todos_terceros:
                st.markdown("**Editar Tercero Existente**")
                dic_terceros = {t['nombre']: t for t in todos_terceros}
                terc_sel_nom = st.selectbox("Seleccionar Tercero", list(dic_terceros.keys()))
                terc_sel_data = dic_terceros[terc_sel_nom]
                
                with st.form("form_editar_tercero"):
                    nuevo_nom_edit_t = st.text_input("Editar Nombre", value=terc_sel_data['nombre'])
                    nuevo_estado_edit_t = st.checkbox("Tercero Activo", value=bool(terc_sel_data['estado']))
                    
                    if st.form_submit_button("Actualizar Tercero"):
                        conn_te = DBManager.get_conn()
                        if conn_te:
                            cursor_te = conn_te.cursor()
                            try:
                                cursor_te.execute("UPDATE tercero SET nombre=%s, estado=%s WHERE id=%s", (nuevo_nom_edit_t.upper().strip(), nuevo_estado_edit_t, terc_sel_data['id']))
                                conn_te.commit()
                                st.session_state['admin_msg'] = "Tercero actualizado exitosamente."
                                st.cache_data.clear()
                                st.rerun()
                            finally:
                                cursor_te.close()
                                conn_te.close()
            else: st.info("No hay terceros.")

    elif admin_menu == "Relacionar Servicio - Tercero":
        servs_activos = [s for s in obtener_todos_servicios() if s['estado']]
        tercs_activos = [t for t in obtener_todos_terceros() if t['estado']]
        col_r1, col_r2 = st.columns(2)
        with col_r1:
            with st.form("form_relacion_crear", clear_on_submit=True):
                st.markdown("**Vincular Nuevo Tercero a un Servicio**")
                serv_sel_rel = st.selectbox("Servicio", [s['nombre'] for s in servs_activos])
                terc_sel_rel = st.selectbox("Tercero / Aliado", [t['nombre'] for t in tercs_activos])
                if st.form_submit_button("Crear Vinculación", type="primary"):
                    id_s = next(s['id'] for s in servs_activos if s['nombre'] == serv_sel_rel)
                    id_t = next(t['id'] for t in tercs_activos if t['nombre'] == terc_sel_rel)
                    conn_r = DBManager.get_conn()
                    if conn_r:
                        cursor_r = conn_r.cursor()
                        try:
                            cursor_r.execute("SELECT id FROM servicio_tercero WHERE servicio_id=%s AND tercero_id=%s", (id_s, id_t))
                            if cursor_r.fetchone(): st.warning("Ya existe esta relación.")
                            else:
                                cursor_r.execute("INSERT INTO servicio_tercero (servicio_id, tercero_id) VALUES (%s, %s)", (id_s, id_t))
                                conn_r.commit()
                                st.session_state['admin_msg'] = "Vinculación creada exitosamente."
                                st.cache_data.clear()
                                st.rerun()
                        finally:
                            cursor_r.close()
                            conn_r.close()
        with col_r2:
            st.markdown("**Ver / Eliminar Relación Existente**")
            serv_sel_ver = st.selectbox("Ver relaciones del Servicio", [s['nombre'] for s in servs_activos], key="sel_s_ver")
            id_s_ver = next(s['id'] for s in servs_activos if s['nombre'] == serv_sel_ver)
            relaciones = DBManager.fetch_all("SELECT st.id, t.nombre FROM servicio_tercero st JOIN tercero t ON st.tercero_id = t.id WHERE st.servicio_id = %s", (id_s_ver,))
            
            if relaciones:
                dic_rels = {r['nombre']: r['id'] for r in relaciones}
                rel_sel_eliminar = st.selectbox("Seleccionar Tercero asociado para Desvincular", list(dic_rels.keys()))
                
                with st.form("form_relacion_eliminar"):
                    if st.form_submit_button("Eliminar Vinculación"):
                        conn_re = DBManager.get_conn()
                        if conn_re:
                            cursor_re = conn_re.cursor()
                            try:
                                cursor_re.execute("DELETE FROM servicio_tercero WHERE id = %s", (dic_rels[rel_sel_eliminar],))
                                conn_re.commit()
                                st.session_state['admin_msg'] = "Relación eliminada exitosamente."
                                st.cache_data.clear()
                                st.rerun()
                            finally:
                                cursor_re.close()
                                conn_re.close()
            else: st.info("No hay terceros asociados.")

    elif admin_menu == "Correos de Servicios (Externos)":
        servs_activos = [s for s in obtener_todos_servicios() if s['estado']]
        serv_sel_corr = st.selectbox("Buscar por Servicio", [s['nombre'] for s in servs_activos])
        id_s_corr = next(s['id'] for s in servs_activos if s['nombre'] == serv_sel_corr)
        
        query_correos = """
            SELECT sc.id, sc.email, sc.nombre as contacto_nom, sc.estado, sc.plataforma_id, p.nombre as plataforma_nom,
                   sc.tercero_id, t.nombre as tercero_nom
            FROM servicio_correo sc 
            LEFT JOIN plataforma p ON sc.plataforma_id = p.id 
            LEFT JOIN tercero t ON sc.tercero_id = t.id
            WHERE sc.servicio_id=%s
        """
        correos_existentes = DBManager.fetch_all(query_correos, (id_s_corr,))

        plataformas_nombres = [p['nombre'] for p in plataformas]
        opciones_plataforma = ["Global (Aplica a todas las Plataformas)"] + plataformas_nombres

        col_c1, col_c2 = st.columns(2)
        with col_c1:
            with st.form("form_nuevo_correo", clear_on_submit=True):
                st.markdown(f"**Agregar Nuevo(s) Correo(s) a {serv_sel_corr}**")
                nuevo_nombre_contacto = st.text_input("Nombre del Contacto / Grupo (Opcional)")
                st.caption("Puedes ingresar varios correos separados por comas o saltos de línea.")
                nuevo_email_str = st.text_area("Dirección(es) de Correo")
                
                plat_sel_corr_nom = st.selectbox("Segmentar por Plataforma", opciones_plataforma)
                
                terceros_del_servicio = cargar_terceros_por_servicio(id_s_corr)
                opciones_tercero = ["Ninguno (Correo General del Servicio)"] + [t['nombre'] for t in terceros_del_servicio]
                terc_sel_corr_nom = st.selectbox("Asociar a un Tercero específico", opciones_tercero)
                
                if st.form_submit_button("Guardar Correo(s)", type="primary"):
                    correos_brutos = nuevo_email_str.replace('\n', ',').split(',')
                    correos_lista = [c.strip().lower() for c in correos_brutos if c.strip()]

                    if not correos_lista: 
                        st.warning("Por favor ingrese al menos un correo.")
                    else:
                        invalidos = [c for c in correos_lista if not es_correo_valido(c)]
                        if invalidos:
                            st.warning(f"Se encontraron correos inválidos: {', '.join(invalidos)}. Corríjalos para continuar.")
                        else:
                            plat_id_insert = None
                            if plat_sel_corr_nom != "Global (Aplica a todas las Plataformas)":
                                plat_id_insert = next(p['id'] for p in plataformas if p['nombre'] == plat_sel_corr_nom)
                                
                            id_t_insert = None
                            if terc_sel_corr_nom != "Ninguno (Correo General del Servicio)":
                                id_t_insert = next(t['id'] for t in terceros_del_servicio if t['nombre'] == terc_sel_corr_nom)

                            conn_ce = DBManager.get_conn()
                            if conn_ce:
                                cursor_ce = conn_ce.cursor()
                                try:
                                    agregados = 0
                                    duplicados = 0
                                    
                                    for email in correos_lista:
                                        cursor_ce.execute("SELECT id FROM servicio_correo WHERE servicio_id=%s AND email=%s AND (plataforma_id=%s OR (plataforma_id IS NULL AND %s IS NULL)) AND (tercero_id=%s OR (tercero_id IS NULL AND %s IS NULL))", 
                                                        (id_s_corr, email, plat_id_insert, plat_id_insert, id_t_insert, id_t_insert))
                                        if cursor_ce.fetchone(): 
                                            duplicados += 1
                                        else:
                                            cursor_ce.execute("INSERT INTO servicio_correo (servicio_id, nombre, email, estado, plataforma_id, tercero_id) VALUES (%s, %s, %s, TRUE, %s, %s)", 
                                                            (id_s_corr, nuevo_nombre_contacto.strip(), email, plat_id_insert, id_t_insert))
                                            agregados += 1
                                            
                                    conn_ce.commit()
                                    
                                    if agregados > 0 and duplicados == 0:
                                        st.session_state['admin_msg'] = f"Se agregaron {agregados} correo(s) exitosamente."
                                    elif agregados > 0 and duplicados > 0:
                                        st.session_state['admin_msg'] = f"Se agregaron {agregados} correo(s). {duplicados} correo(s) ya existían y fueron omitidos."
                                    else:
                                        st.session_state['admin_msg'] = "Todos los correos ingresados ya estaban registrados."
                                        
                                    st.rerun()
                                finally:
                                    cursor_ce.close()
                                    conn_ce.close()
        with col_c2:
            if correos_existentes:
                st.markdown("**Editar o Desactivar Correo**")
                dic_correos = {}
                for c in correos_existentes:
                    plat_str = c['plataforma_nom'] if c['plataforma_nom'] else "Global"
                    tercero_str = c['tercero_nom'] if c['tercero_nom'] else "Sin Tercero"
                    nombre_str = c['contacto_nom'] if c['contacto_nom'] else "Sin Nombre"
                    label_correo = f"{nombre_str} - {c['email']} [{plat_str}] ({tercero_str})"
                    dic_correos[label_correo] = c
                    
                correo_sel_edit = st.selectbox("Seleccionar Correo a Modificar", list(dic_correos.keys()))
                correo_data = dic_correos[correo_sel_edit]
                
                with st.form("form_editar_correo"):
                    nombre_edit_val = st.text_input("Editar Nombre de Contacto", value=correo_data['contacto_nom'] if correo_data['contacto_nom'] else "")
                    email_edit_val = st.text_input("Editar Dirección", value=correo_data['email'])
                    
                    terceros_ed = cargar_terceros_por_servicio(id_s_corr)
                    opc_terc_ed = ["Ninguno"] + [t['nombre'] for t in terceros_ed]
                    
                    idx_t_actual = 0
                    if correo_data['tercero_nom'] in opc_terc_ed:
                        idx_t_actual = opc_terc_ed.index(correo_data['tercero_nom'])
                        
                    terc_edit_nom = st.selectbox("Cambiar Tercero Asociado", opc_terc_ed, index=idx_t_actual)
                    estado_corr_edit = st.checkbox("Correo Activo", value=bool(correo_data['estado']))
                    
                    if st.form_submit_button("Actualizar Correo"):
                        if not es_correo_valido(email_edit_val): st.warning("Formato de correo inválido.")
                        else:
                            id_t_update = None
                            if terc_edit_nom != "Ninguno":
                                id_t_update = next(t['id'] for t in terceros_ed if t['nombre'] == terc_edit_nom)
                                
                            conn_cee = DBManager.get_conn()
                            if conn_cee:
                                cursor_cee = conn_cee.cursor()
                                try:
                                    cursor_cee.execute("UPDATE servicio_correo SET nombre=%s, email=%s, estado=%s, tercero_id=%s WHERE id=%s", (nombre_edit_val.strip(), email_edit_val.strip().lower(), estado_corr_edit, id_t_update, correo_data['id']))
                                    conn_cee.commit()
                                    st.session_state['admin_msg'] = "Información de correo actualizada."
                                    st.rerun()
                                finally:
                                    cursor_cee.close()
                                    conn_cee.close()
            else: st.info("No hay correos registrados.")

    elif admin_menu == "Correos Internos (CC)":
        internos_existentes = DBManager.fetch_all("SELECT id, email, estado FROM correo_interno_cc")
        col_ci1, col_ci2 = st.columns(2)
        with col_ci1:
            with st.form("form_nuevo_interno", clear_on_submit=True):
                st.markdown("**Agregar Nuevo(s) Correo(s) Interno(s)**")
                st.caption("Puedes ingresar varios correos separados por comas o saltos de línea.")
                nuevo_interno_str = st.text_area("Dirección(es) de Correo Interno")
                
                if st.form_submit_button("Guardar Interno(s)", type="primary"):
                    correos_brutos = nuevo_interno_str.replace('\n', ',').split(',')
                    correos_lista = [c.strip().lower() for c in correos_brutos if c.strip()]
                    
                    if not correos_lista:
                        st.warning("Por favor ingrese al menos un correo.")
                    else:
                        invalidos = [c for c in correos_lista if not es_correo_valido(c)]
                        if invalidos:
                            st.warning(f"Formato inválido en: {', '.join(invalidos)}. Corríjalos para continuar.")
                        else:
                            conn_ci = DBManager.get_conn()
                            if conn_ci:
                                cursor_ci = conn_ci.cursor()
                                try:
                                    agregados = 0
                                    duplicados = 0
                                    
                                    for email in correos_lista:
                                        cursor_ci.execute("SELECT id FROM correo_interno_cc WHERE email=%s", (email,))
                                        if cursor_ci.fetchone():
                                            duplicados += 1
                                        else:
                                            cursor_ci.execute("INSERT INTO correo_interno_cc (email, estado) VALUES (%s, TRUE)", (email,))
                                            agregados += 1
                                            
                                    conn_ci.commit()
                                    
                                    if agregados > 0 and duplicados == 0:
                                        st.session_state['admin_msg'] = f"Se agregaron {agregados} correo(s) interno(s) exitosamente."
                                    elif agregados > 0 and duplicados > 0:
                                        st.session_state['admin_msg'] = f"Se agregaron {agregados} correo(s). {duplicados} correo(s) ya existían y fueron omitidos."
                                    else:
                                        st.session_state['admin_msg'] = "Todos los correos ingresados ya estaban registrados."
                                        
                                    st.rerun()
                                finally:
                                    cursor_ci.close()
                                    conn_ci.close()
        with col_ci2:
            if internos_existentes:
                st.markdown("**Editar Correo Interno**")
                dic_int = {c['email']: c for c in internos_existentes}
                int_sel_edit = st.selectbox("Seleccionar Correo", list(dic_int.keys()))
                int_data = dic_int[int_sel_edit]
                
                with st.form("form_editar_interno"):
                    int_edit_val = st.text_input("Editar Dirección", value=int_data['email'])
                    estado_int_edit = st.checkbox("Activo", value=bool(int_data['estado']))
                    
                    if st.form_submit_button("Actualizar Interno"):
                        if not es_correo_valido(int_edit_val): st.warning("Formato inválido.")
                        else:
                            conn_cie = DBManager.get_conn()
                            if conn_cie:
                                cursor_cie = conn_cie.cursor()
                                try:
                                    cursor_cie.execute("UPDATE correo_interno_cc SET email=%s, estado=%s WHERE id=%s", (int_edit_val.strip().lower(), estado_int_edit, int_data['id']))
                                    conn_cie.commit()
                                    st.session_state['admin_msg'] = "Correo interno actualizado."
                                    st.rerun()
                                finally:
                                    cursor_cie.close()
                                    conn_cie.close()
            else: st.info("No hay correos internos.")

    elif admin_menu == "Usuarios (Analistas)":
        todos_analistas = DBManager.fetch_all("SELECT id, nombre, apellido, correo, rol, estado, password FROM analista")
        roles_disponibles = ["Monitoreo", "Corporate", "Lider", "Administrador"]

        col_u1, col_u2 = st.columns(2)
        with col_u1:
            with st.form("form_nuevo_usuario", clear_on_submit=True):
                st.markdown("**Crear Nuevo Usuario**")
                nuevo_nom = st.text_input("Nombre")
                nuevo_ape = st.text_input("Apellido")
                nuevo_correo = st.text_input("Correo Electrónico")
                nuevo_pass = st.text_input("Contraseña", type="password")
                nuevo_rol = st.selectbox("Rol", roles_disponibles)
                
                if st.form_submit_button("Crear Usuario", type="primary"):
                    if not nuevo_nom or not nuevo_ape or not nuevo_correo or not nuevo_pass: st.warning("Completa todos los campos.")
                    elif not es_correo_valido(nuevo_correo): st.warning("Correo inválido.")
                    else:
                        conn_u = DBManager.get_conn()
                        if conn_u:
                            cursor_u = conn_u.cursor()
                            try:
                                cursor_u.execute("SELECT id FROM analista WHERE correo = %s", (nuevo_correo.strip().lower(),))
                                if cursor_u.fetchone(): st.warning("El correo ya está registrado.")
                                else:
                                    hashed_pass = hash_password(nuevo_pass)
                                    cursor_u.execute("INSERT INTO analista (nombre, apellido, correo, password, rol, estado) VALUES (%s, %s, %s, %s, %s, TRUE)", 
                                                    (nuevo_nom.strip(), nuevo_ape.strip(), nuevo_correo.strip().lower(), hashed_pass, nuevo_rol))
                                    conn_u.commit()
                                    st.session_state['admin_msg'] = "Usuario creado exitosamente."
                                    st.cache_data.clear()
                                    st.rerun()
                            finally:
                                cursor_u.close()
                                conn_u.close()

        with col_u2:
            if todos_analistas:
                st.markdown("**Editar Usuario**")
                dic_analistas = {f"{u['nombre']} {u['apellido']} ({u['correo']})": u for u in todos_analistas}
                usr_sel_key = st.selectbox("Seleccionar Usuario", list(dic_analistas.keys()))
                usr_data = dic_analistas[usr_sel_key]

                with st.form("form_editar_usuario"):
                    edit_nom = st.text_input("Nombre", value=usr_data['nombre'])
                    edit_ape = st.text_input("Apellido", value=usr_data['apellido'])
                    edit_correo = st.text_input("Correo", value=usr_data['correo'])
                    
                    st.caption("Si dejas la contraseña en blanco, conservará la actual.")
                    edit_pass = st.text_input("Nueva Contraseña", type="password")
                    
                    try: idx_rol = roles_disponibles.index(usr_data['rol'])
                    except ValueError:
                        idx_rol = 0
                        roles_disponibles.append(usr_data['rol'])
                    
                    edit_rol = st.selectbox("Rol", roles_disponibles, index=idx_rol)
                    edit_estado = st.checkbox("Activo", value=bool(usr_data['estado']))

                    if st.form_submit_button("Actualizar Usuario"):
                        if not edit_nom or not edit_ape or not edit_correo: st.warning("Los campos de texto no pueden quedar vacíos.")
                        elif not es_correo_valido(edit_correo): st.warning("Correo inválido.")
                        else:
                            conn_ue = DBManager.get_conn()
                            if conn_ue:
                                cursor_ue = conn_ue.cursor()
                                try:
                                    cursor_ue.execute("SELECT id FROM analista WHERE correo = %s AND id != %s", (edit_correo.strip().lower(), usr_data['id']))
                                    if cursor_ue.fetchone(): st.warning("Ese correo ya está siendo usado por otro usuario.")
                                    else:
                                        pass_a_guardar = hash_password(edit_pass) if edit_pass else usr_data['password']
                                        
                                        cursor_ue.execute("UPDATE analista SET nombre=%s, apellido=%s, correo=%s, password=%s, rol=%s, estado=%s WHERE id=%s", 
                                                        (edit_nom.strip(), edit_ape.strip(), edit_correo.strip().lower(), pass_a_guardar, edit_rol, edit_estado, usr_data['id']))
                                        conn_ue.commit()
                                        st.session_state['admin_msg'] = "Usuario actualizado exitosamente."
                                        st.cache_data.clear()
                                        st.rerun()
                                finally:
                                    cursor_ue.close()
                                    conn_ue.close()
            else: st.info("No hay usuarios registrados.")
