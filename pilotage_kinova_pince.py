import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import sys
import threading
from kortex_api.autogen.client_stubs.BaseClientRpc import BaseClient
from kortex_api.autogen.client_stubs.BaseCyclicClientRpc import BaseCyclicClient
from kortex_api.autogen.messages import Base_pb2

# --- Réglages de sécurité ---
MAX_DEPLACEMENT_M = 0.30   # distance maximale acceptée entre la position actuelle et la cible (en m)
TIMEOUT = 30               # temps maximal d'attente du mouvement (en secondes)

AIDE = """Commandes (valider avec Entrée) :
  o              ouvrir la pince
  f              fermer la pince
  p              afficher la position actuelle
  x, y, z        aller à la position (en mètres), ex : 0.071, -0.538, 0.065
  q              quitter"""


def commande_pince(base, valeur):
    """Commande la pince en position : 0.0 = ouverte, 1.0 = fermée."""
    commande = Base_pb2.GripperCommand()
    commande.mode = Base_pb2.GRIPPER_POSITION
    doigt = commande.gripper.finger.add()
    doigt.finger_identifier = 1
    doigt.value = valeur
    base.SendGripperCommand(commande)


def afficher_position(cyclic):
    """Affiche la pose actuelle de l'outil (position en m, orientation en degrés)."""
    b = cyclic.RefreshFeedback().base
    print("Position : x={:.3f} y={:.3f} z={:.3f} | Orientation : tx={:.1f} ty={:.1f} tz={:.1f}".format(
        b.tool_pose_x, b.tool_pose_y, b.tool_pose_z,
        b.tool_pose_theta_x, b.tool_pose_theta_y, b.tool_pose_theta_z))


def attendre_fin_mouvement(base, action):
    """Envoie l'action au robot et attend qu'elle soit terminée."""
    fini = threading.Event()

    def callback(notification):
        if notification.action_event in (Base_pb2.ACTION_END, Base_pb2.ACTION_ABORT):
            fini.set()

    handle = base.OnNotificationActionTopic(callback, Base_pb2.NotificationOptions())
    base.ExecuteAction(action)
    if not fini.wait(TIMEOUT):
        print("Timeout : le mouvement n'a pas fini à temps")
    base.Unsubscribe(handle)


def aller_a(base, cyclic, x, y, z):
    """Amène la pince à la position (x, y, z) en mètres, sans changer son orientation."""
    b = cyclic.RefreshFeedback().base

    # Sécurité : on refuse les déplacements trop grands
    distance = ((x - b.tool_pose_x) ** 2 +
                (y - b.tool_pose_y) ** 2 +
                (z - b.tool_pose_z) ** 2) ** 0.5
    if distance > MAX_DEPLACEMENT_M:
        print("Refusé : la cible est à {:.3f} m, la limite est {:.2f} m".format(
            distance, MAX_DEPLACEMENT_M))
        return

    action = Base_pb2.Action()
    action.name = "aller_a_position"
    cible = action.reach_pose.target_pose
    cible.x = x
    cible.y = y
    cible.z = z
    cible.theta_x = b.tool_pose_theta_x
    cible.theta_y = b.tool_pose_theta_y
    cible.theta_z = b.tool_pose_theta_z

    attendre_fin_mouvement(base, action)


def lire_position(texte):
    """Transforme '(0.071,-0.538,0.065)' en trois nombres (x, y, z)."""
    texte = texte.replace("(", " ").replace(")", " ").replace(",", " ")
    valeurs = texte.split()
    if len(valeurs) != 3:
        raise ValueError
    return float(valeurs[0]), float(valeurs[1]), float(valeurs[2])


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import utilities

    args = utilities.parseConnectionArguments()

    with utilities.DeviceConnection.createTcpConnection(args) as router:
        base = BaseClient(router)
        cyclic = BaseCyclicClient(router)

        print(AIDE)
        afficher_position(cyclic)

        while True:
            texte = input("> ").strip().lower()

            if texte == "q":
                break
            elif texte == "o":
                commande_pince(base, 0.0)
                print("Pince : ouverture")
            elif texte == "f":
                commande_pince(base, 1.0)
                print("Pince : fermeture")
            elif texte == "p":
                afficher_position(cyclic)
            else:
                try:
                    x, y, z = lire_position(texte)
                    aller_a(base, cyclic, x, y, z)
                    afficher_position(cyclic)
                except ValueError:
                    print("Commande inconnue.")
                    print(AIDE)


if __name__ == "__main__":
    main()
