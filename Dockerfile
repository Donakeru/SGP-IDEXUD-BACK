# TODO: fijar la imagen base por digest (python:3.12.3-slim@sha256:<digest>) y
# actualizarla a una versión con parches de seguridad recientes. El digest se obtiene
# al construir la imagen (docker buildx imagetools inspect python:<version>-slim).
FROM python:3.12.3-slim


# preguntar si se va a utilizar un entorno virtual dentro del docker
#
# ENV VIRTUAL_ENV=/venv
# RUN python -m venv "$VIRUTAL_ENV" 
# ENV PATH="$VIRTUAL_ENV/bin:$PATH"


# directorio donde se almacenará el proyecto dentro del contenedor
WORKDIR /sgp-app

# usuario sin privilegios para ejecutar la aplicación
RUN groupadd --system app && useradd --system --gid app --no-create-home app

COPY requirements.txt .

# instalar dependencias
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=app:app . .

# Directorios de datos con permisos solo para el usuario de la aplicación.
# logs/ guarda la auditoría (correos de usuario, ids, IP): lo más restrictivo posible.
# Si se montan volúmenes en estas rutas, deben pertenecer al usuario "app".
RUN mkdir -p storages logs \
    && chown app:app storages logs \
    && chmod 750 storages \
    && chmod 700 logs

USER app

EXPOSE 8080

# Producción: desplegar SIEMPRE detrás de un proxy inverso que termine TLS (HTTPS) y
# envíe HSTS (Strict-Transport-Security). El proxy también debe aplicar la limitación
# de tasa y el tope de tamaño de cuerpo de las peticiones. Con el proxy delante, iniciar
# uvicorn con --proxy-headers y --forwarded-allow-ips=<IP del proxy> para que la IP del
# cliente (auditoría) y el esquema salgan de sus cabeceras. El comando de abajo no los
# incluye para no cambiar el arranque actual.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
