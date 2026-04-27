import logging

def setup_logging():
    logging.basicConfig(
        filename='portal_ti.log', 
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )

SECRET_KEY = b"super_secreta_llave_portal_ti_2024"
