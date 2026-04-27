import smtplib
from email.message import EmailMessage
import logging
from queries import obtener_correos_cc

def enviar_correo(destinatarios_str, asunto, cuerpo_html):
    SMTP_SERVER = "smtp.gmail.com"
    SMTP_PORT = 587
    SMTP_USER = "tu_correo@gmail.com" 
    SMTP_PASSWORD = "tu_contraseña_o_app_password" 
    
    if not destinatarios_str: return False, "No se especificaron destinatarios."

    try:
        lista_destinatarios = [email.strip() for email in destinatarios_str.split(",") if email.strip()]
        lista_internos = obtener_correos_cc()
        
        msg = EmailMessage()
        msg['Subject'] = asunto
        msg['From'] = SMTP_USER
        
        if lista_internos: msg['To'] = ", ".join(lista_internos)
        else: msg['To'] = SMTP_USER
            
        msg.set_content(cuerpo_html, subtype='html')
        
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        
        destinatarios_totales = list(set(lista_destinatarios + lista_internos))
        if not destinatarios_totales: destinatarios_totales = [SMTP_USER]
        
        server.send_message(msg, from_addr=SMTP_USER, to_addrs=destinatarios_totales)
        server.quit()
        return True, f"Correo enviado (BCC: {len(lista_destinatarios)} clientes, Para: {len(lista_internos)} internos)."
    except Exception as e:
        logging.error(f"Fallo SMTP al enviar correo: {e}")
        return False, str(e)

TEXTOS_APERTURA = {
    "Indisponibilidad General": "Se informa que la entidad {tercero} presenta novedad en el servicio de {servicio}. La incidencia ya ha sido escalada. Una vez presente normalidad les informaremos. Agradecemos su comprensión.",
    "Intermitencia": "Se presenta intermitencia en el servicio de {servicio}. Estaremos monitoreando."
}
TEXTOS_CIERRE = {
    "Restablecimiento General": "El servicio de {servicio} ha sido restablecido y opera con normalidad.",
    "Fin de Mantenimiento": "La ventana de mantenimiento ha finalizado con éxito."
}
TEXTOS_MANTENIMIENTO = {
    "Actualización de Core": "Se realizará una actualización en el core del sistema para mejorar el rendimiento y la seguridad.",
    "Mantenimiento Preventivo": "Estaremos ejecutando labores de mantenimiento preventivo en la infraestructura del servicio de {servicio}."
}
