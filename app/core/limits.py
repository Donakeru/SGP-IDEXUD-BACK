"""Longitudes máximas de los textos que recibe la API.

Es el único lugar donde se definen: los DTO, los comentarios y el guardado del nombre
de archivo las importan. Si cambian, el front debe alinear sus campos.
"""

MAX_TITLE_LENGTH = 255  # nombre de la propuesta
MAX_DESCRIPTION_LENGTH = 5000
MAX_JUSTIFICATION_LENGTH = 5000
MAX_CONTACT_NAME_LENGTH = 255
MAX_CONTACT_ROLE_LENGTH = 255  # cargo del contacto
MAX_ORGANIZATION_NAME_LENGTH = 255
MAX_NIT_LENGTH = 50
MAX_PHONE_LENGTH = 50
MAX_EMAIL_LENGTH = 254
MAX_COMMENT_LENGTH = 5000
MAX_REASON_LENGTH = 1000  # motivo de un cambio de estado

# Valores que salen de listas o estados (tipo de postulante, tipo de propuesta, estado
# destino). No estaban en el pedido original; se acotan para no dejar textos libres.
MAX_CLASSIFICATION_LENGTH = 100

# nombre_original de un archivo: se trunca conservando la extensión.
MAX_ORIGINAL_FILENAME_LENGTH = 255
