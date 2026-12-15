import os
import sys

from PySide6.QtCore import QProcess, QProcessEnvironment
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

# ---------------------------------------------------------------------------
# Chemins
# IHM      : C:\Users\demst\Documents\SOS\Projet_M2\IHM_Projet   (ce fichier)
# Scripts  : C:\Users\demst\Documents\SOS\Projet_M2
# ---------------------------------------------------------------------------
DOSSIER = os.path.dirname(os.path.abspath(__file__))
DOSSIER_SCRIPTS = os.path.dirname(DOSSIER)  # dossier parent = Projet_M2

# Noms des scripts (à adapter si besoin)
cam2D = os.path.join(DOSSIER_SCRIPTS, "camera2d_vitesse_mqtt.py")
cam3D = os.path.join(DOSSIER_SCRIPTS, "Camera3DV3.py")
kinova = os.path.join(DOSSIER_SCRIPTS, "KINOVA py32 35 V2.py")


# Fenêtre de base : affiche la sortie d'un script lancé avec QProcess
class BaseWindow(QMainWindow):
    def __init__(self, titre, script, env_extra=None):
        super().__init__()
        self.setWindowTitle(titre)
        self.setFixedSize(600, 200)
        self.script = os.path.abspath(script)

        # Zone d'affichage de la console
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.setCentralWidget(self.text)

        # Processus
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.setWorkingDirectory(os.path.dirname(self.script))

        # Environnement du script : UTF-8 + variables éventuelles
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        for cle, valeur in (env_extra or {}).items():
            env.insert(cle, valeur)
        self.process.setProcessEnvironment(env)

        self.process.readyReadStandardOutput.connect(self.lire_sortie)
        self.process.errorOccurred.connect(self.afficher_erreur)
        self.process.finished.connect(self.processus_termine)

    # --- Contrôle du processus ---
    def lancer(self):
        if not os.path.isfile(self.script):
            self.ecrire(f"Script introuvable :\n{self.script}\n")
            return
        if self.process.state() == QProcess.ProcessState.NotRunning:
            self.ecrire(f"Lancement de {os.path.basename(self.script)}...\n")
            self.process.start(sys.executable, ["-u", self.script])

    def arreter(self):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()
            self.process.waitForFinished(1000)

    # --- Slots ---
    def lire_sortie(self):
        data = bytes(self.process.readAllStandardOutput())
        self.ecrire(data.decode("utf-8", errors="replace"))

    def ecrire(self, texte):
        # insertPlainText (et non append) : un print peut arriver en plusieurs morceaux
        self.text.moveCursor(QTextCursor.MoveOperation.End)
        self.text.insertPlainText(texte)
        self.text.moveCursor(QTextCursor.MoveOperation.End)

    def afficher_erreur(self, erreur):
        self.ecrire(f"Erreur QProcess : {erreur} - {self.process.errorString()}\n")

    def processus_termine(self, code, statut):
        self.ecrire(f"Processus terminé (code {code})\n")

    # --- Fermeture : on tue le processus avec la fenêtre ---
    def closeEvent(self, event):
        self.arreter()
        super().closeEvent(event)


# Fenêtre de la caméra 2D
class Cam2DWindow(BaseWindow):
    def __init__(self):
        super().__init__("2D Camera", cam2D)


# Fenêtre de la caméra 3D
class Cam3DWindow(BaseWindow):
    def __init__(self):
        super().__init__("3D Camera", cam3D)


# Fenêtre du bras robot KINOVA
# protobuf pur Python : évite l'erreur "Descriptors cannot be created directly"
# avec kortex-api installé en --no-deps (uniquement pour ce script)
class KinovaWindow(BaseWindow):
    def __init__(self):
        super().__init__(
            "KINOVA Arm-Robot",
            kinova,
            env_extra={"PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION": "python"},
        )


# Petit lanceur : un bouton par programme
class Lanceur(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IHM Projet M2")
        self.fenetres = {}  # garde les fenêtres ouvertes (sinon elles sont détruites)

        layout = QVBoxLayout(self)
        for nom, classe in (
            ("Caméra 2D", Cam2DWindow),
            ("Caméra 3D", Cam3DWindow),
            ("Bras KINOVA", KinovaWindow),
        ):
            bouton = QPushButton(f"Lancer {nom}")
            bouton.clicked.connect(lambda _=False, n=nom, c=classe: self.ouvrir(n, c))
            layout.addWidget(bouton)

    def ouvrir(self, nom, classe):
        fenetre = self.fenetres.get(nom)
        if fenetre is None or not fenetre.isVisible():
            fenetre = classe()
            self.fenetres[nom] = fenetre
        fenetre.show()
        fenetre.raise_()
        fenetre.lancer()

    def closeEvent(self, event):
        for fenetre in self.fenetres.values():
            fenetre.close()
        super().closeEvent(event)


# Lancement : python Window.py
if __name__ == "__main__":
    app = QApplication(sys.argv)
    lanceur = Lanceur()
    lanceur.show()
    sys.exit(app.exec())