import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import sys
import time
import threading
from kortex_api.autogen.client_stubs.BaseClientRpc import BaseClient
from kortex_api.autogen.client_stubs.BaseCyclicClientRpc import BaseCyclicClient
from kortex_api.autogen.messages import Base_pb2

# --- Réglages de sécurité ---
MAX_DEPLACEMENT_M = 0.30   # distance maximale acceptée entre la position actuelle et la cible (en m)
TIMEOUT = 30               # temps maximal d'attente du mouvement (en secondes)

# [AJOUT] Limites d'espace de travail : mêmes valeurs que KINOVA py32 35.py (lignes 34-36)
MIN_X, MAX_X = -0.10, 0.90
MIN_Y, MAX_Y = -0.90, 0.90
MIN_Z, MAX_Z = 0.02, 1.10

POSE_DEPART = "give"       # [AJOUT] pose enregistrée sur le robot, orientation de référence pour la calibration

AIDE = """Commandes (valider avec Entrée) :
  o              ouvrir la pince
  f              fermer la pince
  p              afficher la position actuelle (à noter dans le tableau)
  g              aller à la pose enregistrée 'give' (orientation de référence), avec confirmation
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


def lire_pose(cyclic, n=5):
    """[MODIFIÉ] Moyenne de n lectures (bras immobile) pour la position ; orientation = dernière lecture."""
    xs, ys, zs = [], [], []
    b = None
    for _ in range(n):
        b = cyclic.RefreshFeedback().base
        xs.append(b.tool_pose_x)
        ys.append(b.tool_pose_y)
        zs.append(b.tool_pose_z)
        time.sleep(0.04)
    return (sum(xs) / n, sum(ys) / n, sum(zs) / n,
            b.tool_pose_theta_x, b.tool_pose_theta_y, b.tool_pose_theta_z)


def afficher_position(cyclic):
    """Affiche la pose actuelle de l'outil (position en m, orientation en degrés)."""
    x, y, z, tx, ty, tz = lire_pose(cyclic)
    print("Position : x={:.4f} y={:.4f} z={:.4f} | Orientation : tx={:.1f} ty={:.1f} tz={:.1f}".format(
        x, y, z, tx, ty, tz))
    # [AJOUT] ligne prête à recopier dans le tableau (3 premières colonnes de POINTS)
    print("A NOTER (robot) : {:.4f}, {:.4f}, {:.4f}".format(x, y, z))


def ensure_single_level_servoing(base):
    """[AJOUT] Comme dans KINOVA py32 35.py : nécessaire avant ExecuteAction."""
    mode = Base_pb2.ServoingModeInformation()
    mode.servoing_mode = Base_pb2.SINGLE_LEVEL_SERVOING
    base.SetServoingMode(mode)


def attendre_fin_mouvement(base, action=None, handle=None):
    """Envoie l'action (ou la référence d'action) au robot et attend qu'elle soit terminée."""
    fini = threading.Event()

    def callback(notification):
        if notification.action_event in (Base_pb2.ACTION_END, Base_pb2.ACTION_ABORT):
            fini.set()

    notif = base.OnNotificationActionTopic(callback, Base_pb2.NotificationOptions())
    if handle is not None:
        base.ExecuteActionFromReference(handle)
    else:
        base.ExecuteAction(action)
    if not fini.wait(TIMEOUT):
        print("Timeout : le mouvement n'a pas fini à temps")
        try:
            base.Stop()
        except Exception:
            pass
    base.Unsubscribe(notif)


def aller_a(base, cyclic, x, y, z):
    """Amène la pince à la position (x, y, z) en mètres, sans changer son orientation."""
    b = cyclic.RefreshFeedback().base

    # [AJOUT] Sécurité : on refuse les cibles hors de l'espace de travail
    if not (MIN_X <= x <= MAX_X and MIN_Y <= y <= MAX_Y and MIN_Z <= z <= MAX_Z):
        print("Refusé : cible hors limites (x {}..{}, y {}..{}, z {}..{})".format(
            MIN_X, MAX_X, MIN_Y, MAX_Y, MIN_Z, MAX_Z))
        return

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

    ensure_single_level_servoing(base)      # [AJOUT]
    attendre_fin_mouvement(base, action=action)


def aller_pose_depart(base):
    """[AJOUT] Rejoint la pose enregistrée POSE_DEPART (même méthode que move_to_known_position)."""
    ensure_single_level_servoing(base)
    type_action = Base_pb2.RequestedActionType()
    type_action.action_type = Base_pb2.REACH_JOINT_ANGLES
    liste = base.ReadAllActions(type_action)
    handle = None
    for a in liste.action_list:
        if a.name == POSE_DEPART:
            handle = a.handle
    if handle is None:
        print("Action '{}' introuvable sur le robot".format(POSE_DEPART))
        return
    attendre_fin_mouvement(base, handle=handle)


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
            elif texte == "g":
                if input("Aller en pose '{}' (mouvement articulaire, zone dégagée ?) o/n > ".format(POSE_DEPART)).strip().lower() == "o":
                    aller_pose_depart(base)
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
