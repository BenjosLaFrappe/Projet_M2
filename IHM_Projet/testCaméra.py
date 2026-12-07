import time

import cv2
import paho.mqtt.client as paho

# --- Caméra ---
CAMERA_INDEX = 0          # 0 = caméra par défaut ; essaie 1 pour une caméra externe

# --- MQTT ---
MQTT_BROKER_IP = "127.0.0.1"
MQTT_PORT = 1883
MQTT_FRAME_TOPIC = "camera2d/frame"   # topic des images (surtout pas camera/object, utilisé par Kinova)

# --- Envoi des images ---
FPS_MAX = 15              # images envoyées par seconde au maximum
JPEG_QUALITY = 70         # 0-100 : plus bas = images plus légères

# --- Connexion au broker ---
client = paho.Client(paho.CallbackAPIVersion.VERSION2)
client.connect(MQTT_BROKER_IP, MQTT_PORT, 60)
client.loop_start()

cap = cv2.VideoCapture(CAMERA_INDEX)
if not cap.isOpened():
    client.loop_stop()
    client.disconnect()
    raise IOError(f"Impossible d'ouvrir la caméra {CAMERA_INDEX}")

print(f"Caméra ouverte - envoi des images sur '{MQTT_FRAME_TOPIC}' (Ctrl+C pour quitter)")

intervalle = 1.0 / FPS_MAX
dernier_envoi = 0.0

try:
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Impossible de lire l'image de la caméra")
            break

        maintenant = time.time()
        if maintenant - dernier_envoi >= intervalle:
            ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            if ok:
                client.publish(MQTT_FRAME_TOPIC, jpeg.tobytes(), qos=0)
                dernier_envoi = maintenant
except KeyboardInterrupt:
    pass
finally:
    cap.release()
    client.loop_stop()
    client.disconnect()
