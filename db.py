import streamlit as st
import logging
from mysql.connector import pooling, Error

@st.cache_resource
def get_connection_pool():
    try:
        return pooling.MySQLConnectionPool(
            pool_name="portal_pool",
            pool_size=10,
            pool_reset_session=True,
            host='localhost',
            port=3306,
            user='root',
            password='123456789', # ⚠️ Cambia esto por tu contraseña
            database='prueba'
        )
    except Error as e:
        logging.error(f"Fallo crítico al crear Connection Pool: {e}")
        st.error("Error crítico de Base de Datos. Contacte al administrador.")
        st.stop()

class DBManager:
    @staticmethod
    def get_conn():
        try:
            return get_connection_pool().get_connection()
        except Error as e:
            logging.error(f"Error obteniendo conexión del pool: {e}")
            return None

    @staticmethod
    def fetch_all(query, params=None):
        conn = DBManager.get_conn()
        if not conn: return []
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(query, params)
            return cursor.fetchall()
        except Error as e:
            logging.error(f"Error BD en fetch_all: {e} | Query: {query}")
            return []
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def fetch_one(query, params=None):
        conn = DBManager.get_conn()
        if not conn: return None
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(query, params)
            return cursor.fetchone()
        except Error as e:
            logging.error(f"Error BD en fetch_one: {e} | Query: {query}")
            return None
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def execute(query, params=None):
        conn = DBManager.get_conn()
        if not conn: return False
        cursor = conn.cursor()
        try:
            cursor.execute(query, params)
            conn.commit()
            return True
        except Error as e:
            conn.rollback()
            logging.error(f"Error BD en execute: {e} | Query: {query}")
            return False
        finally:
            cursor.close()
            conn.close()
