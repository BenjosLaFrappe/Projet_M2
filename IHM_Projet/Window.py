
"""
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QTextEdit, QWidget, QSlider, QVBoxLayout
from PySide6.QtWidgets import QMainWindow, QPushButton, QTextEdit, QLineEdit, QSlider, QAbstractSlider, QWidget, QGridLayout, QApplication
import sys
from subprocess import Popen
#Répertoire des fenêtres de l'IHM

cam2D = "sum.py"
cam3D = "sum.py"
kinova = "sum.py"





#Fenêtre de base qui sert de modèle aux autres
class BaseWindow(QMainWindow):
    def __init__(self, titre):
        super().__init__()
        self.setWindowTitle(titre)
        self.setFixedSize(600, 200)


        



#Fenêtre de la caméra 2D
class Cam2DWindow(BaseWindow):
    def __init__(self):
        super().__init__("2D Camera")

        self.text = QTextEdit()
        self.setCentralWidget(self.text)
        self.text.setReadOnly(True)
        self.text.setText("Fenêtre de la caméra 2D")
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(
    lambda: self.text.append(self.process.readAllStandardOutput().data().decode())
)
        self.process.start("python", ["-u", "sum.py"])




#Fenêtre de la caméra 3D
class Cam3DWindow(BaseWindow):
    def __init__(self):
        super().__init__("3D Camera")

        self.text = QTextEdit()
        self.setCentralWidget(self.text)
        self.text.setReadOnly(True)
        self.text.setText("Fenêtre de la caméra 3D")




#Fenêtre du bras robot KINOVA
class KinovaWindow(BaseWindow):
    def __init__(self):
        super().__init__("KINOVA Arm-Robot")

        self.text = QTextEdit()
        self.setCentralWidget(self.text)
        self.text.setReadOnly(True)
        self.text.setText("Fenêtre du bras robot KINOVA")

"""

import os
import sys

from PySide6.QtCore import QProcess, QProcessEnvironment
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication, QMainWindow, QTextEdit

# Répertoire des scripts lancés par l'IHM (chemins absolus, indépendants du dossier de lancement)
DOSSIER = os.path.dirname(os.path.abspath(__file__))

#cam2D = os.path.join(DOSSIER, "..", "Camera2D.py")
cam3D = os.path.join(DOSSIER, "..", "Camera3DV2.py")
kinova = os.path.join(DOSSIER, "..", "KINOVA py32 35 V2.py")
cam2D = os.path.join("C:\\Users\\demst\\Documents\\Espace de travail\\ET", "camera2d_vitesse.py")


"""
cam2D = os.path.join(DOSSIER, "sum.py")
cam3D = os.path.join(DOSSIER, "sum.py")
kinova = os.path.join(DOSSIER, "sum.py")
"""

# Fenêtre de base : affiche la sortie d'un script lancé avec QProcess
class BaseWindow(QMainWindow):
    def __init__(self, titre, script):
        super().__init__()
        self.setWindowTitle(titre)
        self.setFixedSize(600, 200)
        self.script = script

        # Zone d'affichage de la console
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.setCentralWidget(self.text)

        # Processus
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.setWorkingDirectory(os.path.dirname(os.path.abspath(script)))

        # Force l'UTF-8 côté script (évite les problèmes d'accents)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        self.process.setProcessEnvironment(env)

        self.process.readyReadStandardOutput.connect(self.lire_sortie)
        self.process.errorOccurred.connect(self.afficher_erreur)
        self.process.finished.connect(self.processus_termine)

    # --- Contrôle du processus ---
    def lancer(self):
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
        texte = data.decode("utf-8", errors="replace")
        self.ecrire(texte)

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
class KinovaWindow(BaseWindow):
    def __init__(self):
        super().__init__("KINOVA Arm-Robot", kinova)


# Test rapide : python Window.py
if __name__ == "__main__":
    app = QApplication(sys.argv)
    fenetre = Cam2DWindow()
    fenetre.show()
    fenetre.lancer()
    sys.exit(app.exec())