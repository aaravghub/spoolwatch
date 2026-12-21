ARG BUILD_FROM
FROM $BUILD_FROM
RUN apk add --no-cache python3 py3-numpy py3-opencv py3-paho-mqtt
WORKDIR /app
COPY *.py /app/
COPY model/ /app/model/
CMD ["python3", "-u", "/app/addon_main.py"]
