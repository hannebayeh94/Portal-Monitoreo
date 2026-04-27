import base64
import re
import datetime
import streamlit as st

def formatear_fecha_es(fecha_obj, hora_obj=None):
    meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    fecha_str = f"{fecha_obj.day:02d} {meses[fecha_obj.month - 1]} {fecha_obj.year}"
    if hora_obj:
        hora_str = hora_obj.strftime("%I:%M %p")
        return f"{fecha_str} - {hora_str} (COT)"
    return fecha_str

def calcular_tiempo_transcurrido(inicio, fin):
    diff = fin - inicio
    total_segundos = int(diff.total_seconds())
    if total_segundos < 0: return "Error en fechas"
    if total_segundos < 60: return "Menos de 1 minuto"
    horas = total_segundos // 3600
    minutos = (total_segundos % 3600) // 60
    texto = []
    if horas > 0: texto.append(f"{horas} hora{'s' if horas != 1 else ''}")
    if minutos > 0: texto.append(f"{minutos} minuto{'s' if minutos != 1 else ''}")
    return ", ".join(texto)

def mostrar_vista_previa(html_str, height=650):
    b64_html = base64.b64encode(html_str.encode('utf-8')).decode('utf-8')
    st.markdown(f'<iframe src="data:text/html;base64,{b64_html}" width="100%" height="{height}" style="border:none; border-radius:8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);"></iframe>', unsafe_allow_html=True)

def es_correo_valido(correo):
    return re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", correo) is not None
