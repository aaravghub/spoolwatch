# Standalone image (no Home Assistant): talks to the printer directly. See docs.
FROM python:3.12-slim
RUN pip install --no-cache-dir numpy opencv-python-headless "paho-mqtt>=2"
WORKDIR /app
COPY spoolwatch/*.py /app/
COPY spoolwatch/model/ /app/model/
COPY spoolwatch/ui/ /app/ui/
VOLUME /data
ENTRYPOINT ["python", "-u", "/app/monitor.py", "--source", "direct", "--calib", "/data/calib.json", "--evidence", "/data/evidence"]
