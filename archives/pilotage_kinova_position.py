import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import sys
import threading
from kortex_api.autogen.client_stubs.BaseClientRpc import BaseClient
from kortex_api.autogen.client_stubs.BaseCyclicClientRpc import BaseCyclicClient
from kortex_api.autogen.messages import Base_pb2

# --- Réglages de sécurité ---
MAX_DEPLACEMENT_M = 0.80   # distance maximale acceptée entre la position actuelle et la cible (en m)
TIMEOUT = 30               # temps maximal d'attente du mouvement (en secondes)


def attendre_fin_mouvement(base, action):
    """Envoie l'action au robot et attend qu'elle soit terminée."""
    fini = threading.Event()

    # Cette fonction est appelée par le robot quand le mouvement se termine ou échoue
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

    # 1) On lit la pose actuelle
    b = cyclic.RefreshFeedback().base

    # 2) Sécurité : on calcule la distance entre la position actuelle et la cible
    distance = ((x - b.tool_pose_x) ** 2 +
                (y - b.tool_pose_y) ** 2 +
                (z - b.tool_pose_z) ** 2) ** 0.5
    if distance > MAX_DEPLACEMENT_M:
        print("Refusé : la cible est à {:.3f} m, la limite est {:.2f} m".format(
            distance, MAX_DEPLACEMENT_M))
        return

    # 3) On construit la commande : position demandée + orientation actuelle (la pince ne tourne pas)
    action = Base_pb2.Action()
    action.name = "aller_a_position"
    cible = action.reach_pose.target_pose
    cible.x = x
    cible.y = y
    cible.z = z
    cible.theta_x = b.tool_pose_theta_x
    cible.theta_y = b.tool_pose_theta_y
    cible.theta_z = b.tool_pose_theta_z

    # 4) On envoie et on attend la fin du mouvement
    attendre_fin_mouvement(base, action)


def lire_position(texte):
    """Transforme '(0.071,-0.538,0.065)' en trois nombres (x, y, z)."""
    # On enlève les parenthèses et on accepte virgules ou espaces comme séparateurs
    texte = texte.replace("(", " ").replace(")", " ").replace(",", " ")
    valeurs = texte.split()
    if len(valeurs) != 3:
        raise ValueError
    return float(valeurs[0]), float(valeurs[1]), float(valeurs[2])


def main():
    sys.path.insert(0, os.path.dirname(__file__))
    import utilities

    args = utilities.parseConnectionArguments()

    with utilities.DeviceConnection.createTcpConnection(args) as router:
        base = BaseClient(router)          # sert à envoyer les commandes
        cyclic = BaseCyclicClient(router)  # sert à lire la pose (comme avant)

        # On affiche la position de départ pour savoir où on est
        b = cyclic.RefreshFeedback().base
        print("Position actuelle : x={:.3f} y={:.3f} z={:.3f}".format(
            b.tool_pose_x, b.tool_pose_y, b.tool_pose_z))

        while True:
            # Exemple : "0.071, -0.538, 0.065" ou "(0.071,-0.538,0.065)", "q" pour quitter
            texte = input("Position cible en mètres (x, y, z) ou q pour quitter : ").strip().lower()
            if texte == "q":
                break
            try:
                x, y, z = lire_position(texte)
                aller_a(base, cyclic, x, y, z)
            except ValueError:
                print("Format invalide. Exemple : 0.071, -0.538, 0.065")

            # On réaffiche la pose après le mouvement
            b = cyclic.RefreshFeedback().base
            print("Position actuelle : x={:.3f} y={:.3f} z={:.3f}".format(
                b.tool_pose_x, b.tool_pose_y, b.tool_pose_z))


if __name__ == "__main__":
    main()
