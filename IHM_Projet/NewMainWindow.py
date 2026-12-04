import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QGridLayout, QHBoxLayout, QLabel, QMainWindow,
                               QToolButton, QVBoxLayout, QWidget)

from menu import creerMenu
from test import fenetreCurseur
from Window import Cam2DWindow, Cam3DWindow, KinovaWindow

DOSSIER = os.path.dirname(os.path.abspath(__file__))
ICONS_PATH = os.path.join(DOSSIER, "Icons")


class BoutonIcone(QToolButton):
    """Bouton avec une icône SVG et le texte placé sous l'icône."""

    def __init__(self, texte, fichier_icone, largeur=170, hauteur=150, taille_icone=96):
        super().__init__()
        self.setText(texte)
        self.setIcon(QIcon(os.path.join(ICONS_PATH, fichier_icone)))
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

        # Deux labels côte à côte (futurs affichages des caméras)
        self.label_cam2D = QLabel("Caméra 2D")
        self.label_cam3D = QLabel("Caméra 3D")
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

        # Définition des boutons : (texte, fichier d'icône)
        self.button_cam2D = BoutonIcone("Caméra2D", "camera2D.svg")
        self.button_cam3D = BoutonIcone("Caméra3D", "camera3D.svg")
        self.button_kinova = BoutonIcone("KINOVA", "kinova.svg")

        self.button_cam2D_stop = BoutonIcone("Arrêt Caméra2D", "arret_camera2D.svg")
        self.button_cam3D_stop = BoutonIcone("Arrêt Caméra3D", "arret_camera3D.svg")
        self.button_kinova_stop = BoutonIcone("Arrêt KINOVA", "arret_kinova.svg")

        self.global_button = BoutonIcone("Lancement global", "lancement_global.svg")
        self.global_button_stop = BoutonIcone("Arrêt global", "arret_global.svg")

        self.new_window_button = BoutonIcone("Réglage", "reglage.svg")

        # Placement dans la grille : (widget, ligne, colonne)
        # Ligne 0 : lancements
        self.grid.addWidget(self.button_cam2D,   0, 0)
        self.grid.addWidget(self.button_cam3D,   0, 1)
        self.grid.addWidget(self.button_kinova,  0, 2)
        self.grid.addWidget(self.global_button,  0, 3)
        self.grid.addWidget(self.new_window_button, 0, 4)

        # Ligne 1 : arrêts
        self.grid.addWidget(self.button_cam2D_stop,  1, 0)
        self.grid.addWidget(self.button_cam3D_stop,  1, 1)
        self.grid.addWidget(self.button_kinova_stop, 1, 2)
        self.grid.addWidget(self.global_button_stop, 1, 3)

        self.grid.setRowStretch(3, 1)             # ligne vide qui pousse tout vers le haut
        self.grid.setColumnStretch(5, 1)          # colonne vide qui pousse tout vers la gauche

        ## Définition des actions des boutons

        # Caméra 2D
        self.button_cam2D.clicked.connect(self.fenetre_cam2D.lancer)
        self.button_cam2D.clicked.connect(lambda: self.button_cam2D.setEnabled(False))
        self.button_cam2D_stop.clicked.connect(self.fenetre_cam2D.arreter)
        self.button_cam2D_stop.clicked.connect(lambda: self.button_cam2D.setEnabled(True))

        # Caméra 3D
        self.button_cam3D.clicked.connect(self.fenetre_cam3D.lancer)
        self.button_cam3D.clicked.connect(lambda: self.button_cam3D.setEnabled(False))
        self.button_cam3D_stop.clicked.connect(self.fenetre_cam3D.arreter)
        self.button_cam3D_stop.clicked.connect(lambda: self.button_cam3D.setEnabled(True))

        # Kinova
        self.button_kinova.clicked.connect(self.fenetre_kinova.lancer)
        self.button_kinova.clicked.connect(lambda: self.button_kinova.setEnabled(False))
        self.button_kinova_stop.clicked.connect(self.fenetre_kinova.arreter)
        self.button_kinova_stop.clicked.connect(lambda: self.button_kinova.setEnabled(True))

        # Réglage
        self.fenetre_curseur = fenetreCurseur()
        self.new_window_button.clicked.connect(lambda: self.fenetre_curseur.show())

        # Global
        def disbled_buttons():
            self.button_cam2D.setEnabled(False)
            self.button_cam3D.setEnabled(False)
            self.button_kinova.setEnabled(False)
            self.global_button.setEnabled(False)

        def enabled_buttons():
            self.button_cam2D.setEnabled(True)
            self.button_cam3D.setEnabled(True)
            self.button_kinova.setEnabled(True)
            self.global_button.setEnabled(True)

        self.global_button.clicked.connect(disbled_buttons)
        self.global_button.clicked.connect(lambda: [f.lancer() for f in self.fenetres])
        self.global_button_stop.clicked.connect(enabled_buttons)
        self.global_button_stop.clicked.connect(lambda: [f.arreter() for f in self.fenetres])

    def closeEvent(self, event):
        for f in self.fenetres:
            f.arreter()
        QApplication.quit()