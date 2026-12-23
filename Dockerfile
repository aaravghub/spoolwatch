# Standalone image (no Home Assistant): talks to the printer directly. See docs.
# Two images: "watch" is the detector alone; "dashboard" adds the web page's slicer (Bambu Studio, about 1 GB).
FROM python:3.12-slim AS watch
RUN pip install --no-cache-dir numpy opencv-python-headless "paho-mqtt>=2"
WORKDIR /app
COPY spoolwatch/*.py /app/
COPY spoolwatch/model/ /app/model/
COPY spoolwatch/ui/ /app/ui/
VOLUME /data
ENTRYPOINT ["python", "-u", "/app/monitor.py", "--source", "direct", "--calib", "/data/calib.json", "--evidence", "/data/evidence"]

FROM python:3.12-slim AS slicer
ADD --checksum=sha256:7a94fed5e851157dd6ec18877a7657dd6d6407284c592736d3144555ed5bc04c https://github.com/bambulab/BambuStudio/releases/download/v02.09.02.65/BambuStudio_ubuntu24.04-v02.09.02.65-20261208142859.AppImage /tmp/bs
RUN chmod +x /tmp/bs && cd /opt && /tmp/bs --appimage-extract >/dev/null && mv squashfs-root bambu && chmod -R a+rX bambu

FROM python:3.12-slim AS dashboard
RUN apt-get update && apt-get install -y --no-install-recommends libgtk-3-0t64 libwebkit2gtk-4.1-0 libgl1 libegl1 libglu1-mesa libosmesa6 \
    libgstreamer1.0-0 libgstreamer-plugins-base1.0-0 libsecret-1-0 libdbus-1-3 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy opencv-python-headless "paho-mqtt>=2" trimesh cascadio lxml networkx
COPY --from=slicer /opt/bambu /opt/bambu
COPY --from=watch /app /app
WORKDIR /app
VOLUME /data
ENTRYPOINT ["python", "-u", "/app/dashboard.py", "--data", "/data"]

# last, so a plain "docker build ." still gives the detector
FROM watch
