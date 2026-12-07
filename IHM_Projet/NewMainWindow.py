import os

from PySide6.QtCore import QProcess, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
                               QToolButton, QVBoxLayout, QWidget)

from menu import creerMenu
from test import fenetreCurseur
from Window import Cam2DWindow, Cam3DWindow, KinovaWindow

from PySide6.QtCore import Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QSizePolicy
from mqtt_camera import MqttImageReceiver

DOSSIER = os.path.dirname(os.path.abspath(__file__))
ICONS_PATH = os.path.join(DOSSIER, "Icons")


class BoutonIcone(QToolButton):
    """
    Bouton avec une icône SVG et le texte placé sous l'icône.

    Si fichier_icone_on est donné, le bouton devient un interrupteur (checkable) :
    Qt affiche tout seul l'icône "off" ou l'icône "on" selon son état.
    """
    """
    Bouton avec une icône SVG et le texte placé sous l'icône.

    Si fichier_icone_on est donné, le bouton devient un interrupteur (checkable) :
    Qt affiche tout seul l'icône "off" ou l'icône "on" selon son état.
    """

    def __init__(self, texte, fichier_icone, fichier_icone_on=None, texte_on=None,
                 largeur=170, hauteur=150, taille_icone=96):
        super().__init__()
        self.setText(texte)

        icone = QIcon()
        icone.addFile(os.path.join(ICONS_PATH, fichier_icone),
                      QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        if fichier_icone_on:
            icone.addFile(os.path.join(ICONS_PATH, fichier_icone_on),
                          QSize(), QIcon.Mode.Normal, QIcon.State.On)
            self.setCheckable(True)
        self.setIcon(icone)

        # Texte différent quand le bouton est actif (facultatif)
        if texte_on:
            self.toggled.connect(lambda actif: self.setText(texte_on if actif else texte))

        self.setIconSize(QSize(taille_icone, taille_icone))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setFixedSize(largeur, hauteur)


class TestMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ma fenêtre")

        self.fenetre_cam2D = Cam2DWindow()
        self.fenetre_cam3D = Cam3DWindow()
        self.fenetre_kinova = KinovaWindow()
        self.fenetres = [self.fenetre_cam2D, self.fenetre_cam3D, self.fenetre_kinova]
        creerMenu(self)          # on donne la fenêtre au fichier menu.py

        self.conteneur = QWidget()
        self.setCentralWidget(self.conteneur)

        # Deux labels côte à côte (affichages des caméras)
        self.label_cam2D = QLabel("Caméra 2D")
        self.label_cam3D = QLabel("Caméra 3D")
        # les labels ne doivent pas changer de taille quand une image arrive
        self.label_cam2D.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.label_cam3D.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)

        # Récepteurs MQTT des flux vidéo
        self.recepteur_cam2D = MqttImageReceiver("camera2d/frame", parent=self)
        self.recepteur_cam2D.image_recue.connect(self.afficher_cam2D)
        self.recepteur_cam2D.demarrer()

        self.recepteur_cam3D = MqttImageReceiver("camera3d/frame", parent=self)
        self.recepteur_cam3D.image_recue.connect(self.afficher_cam3D)
        self.recepteur_cam3D.demarrer()

        for label in (self.label_cam2D, self.label_cam3D):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setMinimumSize(340, 260)
            label.setStyleSheet("border: 1px solid gray;")

        self.layout_labels = QHBoxLayout()       # les deux labels côte à côte
        self.layout_labels.addWidget(self.label_cam2D)
        self.layout_labels.addWidget(self.label_cam3D)

        # Grille des boutons
        self.grid = QGridLayout()

        # Layout principal : labels en haut, boutons en dessous
        self.layout_principal = QVBoxLayout(self.conteneur)
        self.layout_principal.addLayout(self.layout_labels)
        self.layout_principal.addLayout(self.grid)

        # Boutons interrupteurs : (texte, icône "off", icône "on", texte "on")
        self.button_cam2D = BoutonIcone("Caméra2D", "camera2D.svg", "arret_camera2D.svg", "Arrêt Caméra2D")
        self.button_cam3D = BoutonIcone("Caméra3D", "camera3D.svg", "arret_camera3D.svg", "Arrêt Caméra3D")
        self.button_kinova = BoutonIcone("KINOVA", "kinova.svg", "arret_kinova.svg", "Arrêt KINOVA")
        self.global_button = BoutonIcone("Lancement global", "lancement_global.svg", "arret_global.svg", "Arrêt global")

        # Bouton simple (non interrupteur)
        self.new_window_button = BoutonIcone("Réglage", "reglage.svg")

        # Placement dans la grille : (widget, ligne, colonne)
        self.grid.addWidget(self.button_cam2D,      0, 0)
        self.grid.addWidget(self.button_cam3D,      0, 1)
        self.grid.addWidget(self.button_kinova,     0, 2)
        self.grid.addWidget(self.global_button,     0, 3)
        self.grid.addWidget(self.new_window_button, 0, 4)

        self.grid.setRowStretch(1, 1)             # ligne vide qui pousse tout vers le haut
        self.grid.setColumnStretch(5, 1)          # colonne vide qui pousse tout vers la gauche

        ## Définition des actions des boutons

        # Caméra 2D, Caméra 3D, Kinova : un bouton coché = script en marche
        self.lier_bouton(self.button_cam2D, self.fenetre_cam2D)
        self.lier_bouton(self.button_cam3D, self.fenetre_cam3D)
        self.lier_bouton(self.button_kinova, self.fenetre_kinova)

        # Quand une caméra s'arrête, on remet le texte à la place de la dernière image figée
        self.button_cam2D.toggled.connect(
            lambda actif: None if actif else self.label_cam2D.setText("Caméra 2D"))
        self.button_cam3D.toggled.connect(
            lambda actif: None if actif else self.label_cam3D.setText("Caméra 3D"))

        # Global
        self.global_button.toggled.connect(self.basculer_global)

        # Réglage
        self.fenetre_curseur = fenetreCurseur()
        self.new_window_button.clicked.connect(lambda: self.fenetre_curseur.show())

    def lier_bouton(self, bouton, fenetre):
        """Bouton coché -> lancer le script ; décoché -> l'arrêter.
        Le bouton suit aussi l'état réel du processus (arrêt tout seul, échec de lancement...)."""
        bouton.toggled.connect(lambda actif: fenetre.lancer() if actif else fenetre.arreter())
        fenetre.process.stateChanged.connect(
            lambda etat: bouton.setChecked(etat != QProcess.ProcessState.NotRunning)
        )

    def basculer_global(self, actif):
        # Pendant le lancement global, les boutons individuels sont désactivés
        for bouton in (self.button_cam2D, self.button_cam3D, self.button_kinova):
            bouton.setEnabled(not actif)
        for fenetre in self.fenetres:
            if actif:
                fenetre.lancer()
            else:
                fenetre.arreter()

    def _afficher_image(self, label, image):
        pixmap = QPixmap.fromImage(image)
        label.setPixmap(
            pixmap.scaled(label.size(),
                          Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
        )

    @Slot(QImage)
    def afficher_cam2D(self, image):
        self._afficher_image(self.label_cam2D, image)

    @Slot(QImage)
    def afficher_cam3D(self, image):
        self._afficher_image(self.label_cam3D, image)

    def closeEvent(self, event):
        self.recepteur_cam2D.arreter()
        self.recepteur_cam3D.arreter()
        for f in self.fenetres:
            f.arreter()
        QApplication.quit()