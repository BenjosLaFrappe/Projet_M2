import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import sys
import threading
from kortex_api.autogen.client_stubs.BaseClientRpc import BaseClient
from kortex_api.autogen.client_stubs.BaseCyclicClientRpc import BaseCyclicClient
from kortex_api.autogen.messages import Base_pb2

# --- Réglages de sécurité ---
MAX_MM = 100   # déplacement maximal accepté par commande (en mm)
TIMEOUT = 20   # temps maximal d'attente du mouvement (en secondes)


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


def deplacer(base, cyclic, axe, delta_mm):
    """Déplace la pince de delta_mm sur l'axe donné ('x', 'y' ou 'z')."""
    if abs(delta_mm) > MAX_MM:
        print("Refusé : {} mm dépasse la limite de {} mm".format(delta_mm, MAX_MM))
        return

    # 1) On lit la pose actuelle (comme dans ton programme de départ)
    b = cyclic.RefreshFeedback().base
    pose = {
        "x": b.tool_pose_x,
        "y": b.tool_pose_y,
        "z": b.tool_pose_z,
    }
    # On garde l'orientation actuelle telle quelle : la pince ne tournera pas
    theta_x = b.tool_pose_theta_x
    theta_y = b.tool_pose_theta_y
    theta_z = b.tool_pose_theta_z

    # 2) On ajoute le déplacement sur l'axe choisi (mm -> m, car le robot travaille en mètres)
    pose[axe] += delta_mm / 1000.0

    # 3) On construit la commande : nouvelle position + même orientation
    action = Base_pb2.Action()
    action.name = "deplacement_relatif"
    cible = action.reach_pose.target_pose
    cible.x = pose["x"]
    cible.y = pose["y"]
    cible.z = pose["z"]
    cible.theta_x = theta_x
    cible.theta_y = theta_y
    cible.theta_z = theta_z

    # 4) On envoie et on attend la fin du mouvement
    attendre_fin_mouvement(base, action)


def main():
    sys.path.insert(0, os.path.dirname(__file__))
    import utilities

    args = utilities.parseConnectionArguments()

    with utilities.DeviceConnection.createTcpConnection(args) as router:
        base = BaseClient(router)          # sert à envoyer les commandes
        cyclic = BaseCyclicClient(router)  # sert à lire la pose (comme avant)

        while True:
            # Exemples : "12 x", "-14 y", "5 z", "q" pour quitter
            texte = input("Commande (ex: 12 x, -14 y, q pour quitter) : ").strip().lower()
            if texte == "q":
                break
            try:
                valeur, axe = texte.split()
                if axe not in ("x", "y", "z"):
                    raise ValueError
                deplacer(base, cyclic, axe, float(valeur))  # valeur en mm
            except ValueError:
                print("Format invalide. Exemple : 12 x")

            # On réaffiche la pose après le mouvement
            b = cyclic.RefreshFeedback().base
            print("x={:.3f} y={:.3f} z={:.3f}".format(b.tool_pose_x, b.tool_pose_y, b.tool_pose_z))


if __name__ == "__main__":
    main()
