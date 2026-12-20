FROM python:3.12-slim
WORKDIR /proyecto/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY frontend /proyecto/frontend
# La aplicación corre con un usuario sin privilegios.
RUN useradd --create-home antesala && mkdir -p /proyecto/datos && chown antesala /proyecto/datos
USER antesala
EXPOSE 8000
# Un solo proceso: el programador de alertas vive dentro de la aplicación.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
