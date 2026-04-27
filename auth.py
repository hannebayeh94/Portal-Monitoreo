import streamlit as st
import hmac
import hashlib
import base64
import bcrypt
import logging
from db import DBManager
from config import SECRET_KEY

def init_session_state():
    if 'logged_in' not in st.session_state:
        st.session_state['logged_in'] = False
    if 'user_info' not in st.session_state:
        st.session_state['user_info'] = None

def generar_token_seguro(uid):
    uid_str = str(uid)
    firma = hmac.new(SECRET_KEY, uid_str.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{uid_str}:{firma}".encode()).decode()

def validar_token_seguro(token_b64):
    try:
        decodificado = base64.urlsafe_b64decode(token_b64).decode()
        uid_str, firma_recibida = decodificado.split(':')
        firma_esperada = hmac.new(SECRET_KEY, uid_str.encode(), hashlib.sha256).hexdigest()
        if hmac.compare_digest(firma_recibida, firma_esperada):
            return uid_str
    except Exception:
        pass
    return None

def verificar_password(plain_password, stored_password):
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), stored_password.encode('utf-8'))
    except ValueError:
        return plain_password == stored_password

def hash_password(plain_password):
    return bcrypt.hashpw(plain_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def attempt_login_from_token():
    token = st.query_params.get("session_token")
    if token:
        uid_seguro = validar_token_seguro(token)
        if uid_seguro:
            usuario_recuperado = DBManager.fetch_one("SELECT id, nombre, apellido, correo, rol FROM analista WHERE id = %s AND estado = TRUE", (uid_seguro,))
            if usuario_recuperado:
                st.session_state['logged_in'] = True
                st.session_state['user_info'] = usuario_recuperado

def render_login_screen():
    st.markdown("<br><br>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        col_logo1, col_logo2, col_logo3 = st.columns([1, 2, 1])
        with col_logo2: st.image("https://i.ibb.co/rG81HGky/Logo-movii-magenta.png", use_container_width=True)
            
        st.markdown("<h2 style='text-align: center; color: #10004F;'>Acceso al Portal TI</h2>", unsafe_allow_html=True)
        st.markdown("<p style='text-align: center;'>Por favor, ingresa tus credenciales.</p>", unsafe_allow_html=True)
        
        with st.form("form_login"):
            login_correo = st.text_input("Correo Electrónico")
            login_password = st.text_input("Contraseña", type="password")
            btn_login = st.form_submit_button("Iniciar Sesión", type="primary", use_container_width=True)
            
            if btn_login:
                if not login_correo or not login_password:
                    st.warning("Por favor, completa todos los campos.")
                else:
                    user_data = DBManager.fetch_one("SELECT id, nombre, apellido, correo, password, rol FROM analista WHERE correo = %s AND estado = TRUE", (login_correo,))
                    
                    if user_data and verificar_password(login_password, user_data['password']):
                        del user_data['password']
                        st.session_state['logged_in'] = True
                        st.session_state['user_info'] = user_data
                        st.query_params["session_token"] = generar_token_seguro(user_data['id'])
                        st.toast(f"¡Bienvenido {user_data['nombre']}!", icon="👋")
                        st.rerun()
                    else:
                        logging.warning(f"Intento de inicio de sesión fallido para: {login_correo}")
                        st.error("❌ Credenciales incorrectas o usuario inactivo.")
    
def get_user_roles():
    USUARIO_ACTUAL = st.session_state['user_info']
    if not USUARIO_ACTUAL: return None, False, False, False

    ES_ADMIN = USUARIO_ACTUAL['rol'].lower() == 'administrador'
    ES_CORPORATE = USUARIO_ACTUAL['rol'].lower() == 'corporate'
    ES_PUEDE_EDITAR = USUARIO_ACTUAL['rol'].lower() in ['administrador', 'lider', 'coordinador', 'corporate', 'monitoreo']
    return USUARIO_ACTUAL, ES_ADMIN, ES_CORPORATE, ES_PUEDE_EDITAR
