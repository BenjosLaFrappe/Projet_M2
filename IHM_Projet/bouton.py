import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QToolButton

DOSSIER = os.path.dirname(os.path.abspath(__file__))
ICONS_PATH = os.path.join(DOSSIER, "Icons")


def display_values(data):
    print("Le slider est à ", data)


class BoutonIcone(QToolButton):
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