FROM python:3.12-slim
RUN pip install --no-cache-dir google-auth==2.* requests==2.*
COPY server.py /app/server.py
USER 65534:65534
CMD ["python", "-u", "/app/server.py"]
