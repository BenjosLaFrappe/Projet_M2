import paho.mqtt.client as paho
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage


class MqttImageReceiver(QObject):
    """Reçoit des images JPEG publiées sur un topic MQTT et les émet sous forme de QImage."""

    image_recue = Signal(QImage)

    def __init__(self, topic, broker="127.0.0.1", port=1883, parent=None):
        super().__init__(parent)
        self.topic = topic
        self.broker = broker
        self.port = port

        self.client = paho.Client(paho.CallbackAPIVersion.VERSION2)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def demarrer(self):
        # connect_async : ne bloque pas l'IHM et réessaie tout seul si le broker n'est pas encore là
        self.client.connect_async(self.broker, self.port, 60)
        self.client.loop_start()

    def arreter(self):
        self.client.loop_stop()
        self.client.disconnect()

    # --- Callbacks MQTT : ils tournent dans le thread de paho, pas dans celui de l'IHM ---
    def _on_connect(self, client, userdata, flags, rc, properties=None):
        client.subscribe(self.topic, qos=0)    # ici pour se réabonner après une reconnexion

    def _on_message(self, client, userdata, msg):
        image = QImage.fromData(msg.payload)   # décode le JPEG (QImage est utilisable hors thread GUI)
        if not image.isNull():
            self.image_recue.emit(image)       # le signal fait passer l'image au thread de l'IHM
