import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import sys
import time
import threading
import ast

import paho.mqtt.client as paho

from kortex_api.autogen.client_stubs.BaseClientRpc import BaseClient
from kortex_api.autogen.client_stubs.BaseCyclicClientRpc import BaseCyclicClient
from kortex_api.autogen.messages import Base_pb2
from kortex_api.Exceptions.KServerException import KServerException


# ============================================================
# PARAMETRES
# ============================================================
TIMEOUT_DURATION = 40          # temps max (s) pour un mouvement du bras

# La camera envoie la position en pixels. Le robot ne part chercher le cube
# que lorsque y (pixels) depasse ce seuil (cube assez avance sur le convoyeur).
# Mettre 0 pour partir des la reception de la premiere position.
PICKUP_Y_THRESHOLD = 0

# Decalages de calibration (identiques a l'ancien programme)
Y_OFFSET_M = 0.15
Z_OFFSET_M = -0.055


# ============================================================
# MQTT : reception de la position du cube
# ============================================================
# Le broker MQTT tourne sur le PC (127.0.0.1). Camera2D.py PUBLIE sur le topic
# "camera/object", et ce programme s'y ABONNE (subscribe) pour recevoir.
MQTT_BROKER_IP = "127.0.0.1"
MQTT_PORT = 1883
MQTT_OBJECT_TOPIC = "camera/object"

_last_object_xy = None            # derniere position recue (x, y) en pixels
_mqtt_lock = threading.Lock()     # protege _last_object_xy (acces depuis 2 threads)
_mqtt_client = None


def _on_connect(client, userdata, flags, rc, properties=None):
    """Appelee automatiquement quand la connexion au broker est etablie."""
    if rc == 0:
        print("[MQTT] Connecte. Abonnement au topic:", MQTT_OBJECT_TOPIC)
        client.subscribe(MQTT_OBJECT_TOPIC)
    else:
        print("[MQTT] Echec connexion (rc={})".format(rc))


def _on_message(client, userdata, msg):
    """
    Appelee automatiquement a CHAQUE message recu sur un topic abonne.
    La camera envoie trois types de messages sur camera/object :
      - "ready"      : au demarrage de la camera -> on ignore
      - "no_object"  : plus de cube visible      -> on oublie la position
      - "{'center_x': 123, 'center_y': 456}" : position du cube (pixels)
    """
    global _last_object_xy

    payload_str = msg.payload.decode(errors="replace").strip()
    payload_lower = payload_str.lower()

    if payload_lower == "ready":
        return

    if payload_lower == "no_object":
        with _mqtt_lock:
            _last_object_xy = None
        return

    try:
        data = ast.literal_eval(payload_str)   # transforme le texte en dictionnaire
    except (ValueError, SyntaxError):
        return

    if isinstance(data, dict) and ("center_x" in data) and ("center_y" in data):
        try:
            x = float(data["center_x"])
            y = float(data["center_y"])
        except (TypeError, ValueError):
            return
        with _mqtt_lock:
            _last_object_xy = (x, y)


def start_mqtt_receiver():
    """Cree le client MQTT, se connecte, et lance l'ecoute dans un thread."""
    global _mqtt_client

    try:
        _mqtt_client = paho.Client(paho.CallbackAPIVersion.VERSION2)
    except Exception:
        _mqtt_client = paho.Client()     # anciennes versions de paho

    _mqtt_client.on_connect = _on_connect
    _mqtt_client.on_message = _on_message

    print("[MQTT] Connexion a {}:{} ...".format(MQTT_BROKER_IP, MQTT_PORT))
    _mqtt_client.connect(MQTT_BROKER_IP, MQTT_PORT, 60)
    _mqtt_client.loop_start()            # thread en arriere-plan qui recoit les messages


def stop_mqtt_receiver():
    global _mqtt_client
    if _mqtt_client is None:
        return
    try:
        _mqtt_client.loop_stop()
        _mqtt_client.disconnect()
    except Exception:
        pass
    _mqtt_client = None


def get_object_coord():
    """Retourne [x, y] en pixels, ou [0.0, 0.0] si aucun cube n'est connu."""
    with _mqtt_lock:
        if _last_object_xy is None:
            return [0.0, 0.0]
        return [float(_last_object_xy[0]), float(_last_object_xy[1])]


def clear_object_coord():
    """Oublie la derniere position (pour ne pas reutiliser une vieille valeur)."""
    global _last_object_xy
    with _mqtt_lock:
        _last_object_xy = None


# ============================================================
# TRANSFORMATION CAMERA 2D (pixels) -> BASE KINOVA (metres)
# ============================================================
# Calibration : x_cm = a*px + b*py + c   et   y_cm = d*px + e*py + f
_AFF_PIX_TO_KIN_CM = (
    (0.125271031,  0.00488696529, -21.9635179),
    (-0.00656357677, 0.124287755, -91.0020926),
)


def camera_pixels_to_kinova_xy_m(cx, cy):
    px = float(cx)
    py = float(cy)
    x_cm = (_AFF_PIX_TO_KIN_CM[0][0] * px) + (_AFF_PIX_TO_KIN_CM[0][1] * py) + _AFF_PIX_TO_KIN_CM[0][2]
    y_cm = (_AFF_PIX_TO_KIN_CM[1][0] * px) + (_AFF_PIX_TO_KIN_CM[1][1] * py) + _AFF_PIX_TO_KIN_CM[1][2]
    return (x_cm / 100.0, y_cm / 100.0)


def correction_parabolique(x):
    """Compense la distorsion de la camera selon la position dans l'image."""
    return ((x - 300) ** 2) / 300000


# ============================================================
# KINOVA : fonctions de base
# ============================================================
def check_for_end_or_abort(e):
    """Retourne une fonction qui leve l'evenement 'e' quand l'action est finie."""
    def check(notification, e=e):
        print("EVENT : " + Base_pb2.ActionEvent.Name(notification.action_event))
        if notification.action_event == Base_pb2.ACTION_END or notification.action_event == Base_pb2.ACTION_ABORT:
            e.set()
    return check


def ensure_single_level_servoing(base):
    servo_mode = Base_pb2.ServoingModeInformation()
    servo_mode.servoing_mode = Base_pb2.SINGLE_LEVEL_SERVOING
    base.SetServoingMode(servo_mode)


def move_to_known_position(base, known_pose):
    """Va a une pose enregistree dans le Kinova (ex: 'transition', 'attaque')."""
    ensure_single_level_servoing(base)

    action_type = Base_pb2.RequestedActionType()
    action_type.action_type = Base_pb2.REACH_JOINT_ANGLES
    action_list = base.ReadAllActions(action_type)

    action_handle = None
    for action in action_list.action_list:
        if action.name == known_pose:
            action_handle = action.handle

    if action_handle is None:
        print("Action '{}' introuvable".format(known_pose))
        return False

    print("Deplacement vers :", known_pose)
    e = threading.Event()
    notif_handle = base.OnNotificationActionTopic(check_for_end_or_abort(e), Base_pb2.NotificationOptions())

    base.ExecuteActionFromReference(action_handle)

    finished = e.wait(TIMEOUT_DURATION)
    base.Unsubscribe(notif_handle)

    if not finished:
        print("Timeout sur le mouvement")
    return finished


class GripperCommand:
    def __init__(self, base):
        self.base = base

    def Send_Gripper_Command_Close(self):
        gripper_command = Base_pb2.GripperCommand()
        finger = gripper_command.gripper.finger.add()
        print("Fermeture de la pince...")
        gripper_command.mode = Base_pb2.GRIPPER_SPEED
        finger.value = -1
        self.base.SendGripperCommand(gripper_command)
        time.sleep(0.5)

        gripper_request = Base_pb2.GripperRequest()
        gripper_request.mode = Base_pb2.GRIPPER_SPEED
        while True:
            gripper_measure = self.base.GetMeasuredGripperMovement(gripper_request)
            if len(gripper_measure.finger):
                if abs(gripper_measure.finger[0].value) < 0.04:
                    print("pince fermee")
                    break
            else:
                break

    def Send_Gripper_Command_Open(self):
        gripper_command = Base_pb2.GripperCommand()
        finger = gripper_command.gripper.finger.add()
        print("Ouverture de la pince...")
        gripper_command.mode = Base_pb2.GRIPPER_SPEED
        finger.value = 1
        self.base.SendGripperCommand(gripper_command)

        gripper_request = Base_pb2.GripperRequest()
        gripper_request.mode = Base_pb2.GRIPPER_POSITION
        while True:
            gripper_measure = self.base.GetMeasuredGripperMovement(gripper_request)
            if len(gripper_measure.finger):
                if abs(gripper_measure.finger[0].value) < 0.01:
                    print("pince ouverte")
                    break
            else:
                break


def inverse_kinematics(base, desired_pose):
    """Pose cartesienne [x,y,z,thx,thy,thz] -> angles des articulations."""
    try:
        measured = base.GetMeasuredJointAngles()
    except KServerException as ex:
        print("Impossible de lire les angles:", ex)
        return False

    ik = Base_pb2.IKData()
    ik.cartesian_pose.x = float(desired_pose[0])
    ik.cartesian_pose.y = float(desired_pose[1])
    ik.cartesian_pose.z = float(desired_pose[2])
    ik.cartesian_pose.theta_x = float(desired_pose[3])
    ik.cartesian_pose.theta_y = float(desired_pose[4])
    ik.cartesian_pose.theta_z = float(desired_pose[5])

    for joint_angle in measured.joint_angles:
        j = ik.guess.joint_angles.add()
        j.value = joint_angle.value

    try:
        computed = base.ComputeInverseKinematics(ik)
    except KServerException as ex:
        print("Cinematique inverse impossible (pose hors de portee ?)")
        print("Error_code:{} , Sub_error_code:{}".format(ex.get_error_code(), ex.get_error_sub_code()))
        return False

    actuator_count = base.GetActuatorCount()
    out = [0.0] * actuator_count.count
    idx = 0
    for joint_angle in computed.joint_angles:
        if idx >= actuator_count.count:
            break
        out[idx] = joint_angle.value
        idx += 1

    if idx < actuator_count.count:
        print("[IK] Liste d'angles trop courte")
        return False

    return out


def move_to_pose(base, target_pose):
    """Va a une pose cartesienne (via cinematique inverse puis mouvement articulaire)."""
    joints = inverse_kinematics(base, target_pose)
    if joints is False:
        return False

    actuator_count = base.GetActuatorCount()
    ensure_single_level_servoing(base)

    action = Base_pb2.Action()
    action.name = "Mouvement vers le cube"
    for joint_id in range(actuator_count.count):
        ja = action.reach_joint_angles.joint_angles.joint_angles.add()
        ja.joint_identifier = joint_id
        ja.value = float(joints[joint_id])

    e = threading.Event()
    notif_handle = base.OnNotificationActionTopic(check_for_end_or_abort(e), Base_pb2.NotificationOptions())

    base.ExecuteAction(action)

    finished = e.wait(TIMEOUT_DURATION)
    base.Unsubscribe(notif_handle)

    if not finished:
        print("Timeout sur le mouvement")
    return finished


# ============================================================
# SEQUENCE : aller chercher le cube
# ============================================================
def take_object_sequence(base, base_cyclic):
    # 1) Position d'observation, et memorisation de la pose de la pince
    if not move_to_known_position(base, "transition"):
        return False
    if not move_to_known_position(base, "attaque"):
        return False

    fb = base_cyclic.RefreshFeedback()
    pose_attaque = [
        fb.base.tool_pose_x, fb.base.tool_pose_y, fb.base.tool_pose_z,
        fb.base.tool_pose_theta_x, fb.base.tool_pose_theta_y, fb.base.tool_pose_theta_z,
    ]

    # 2) Attente d'une position de cube envoyee par la camera (via MQTT)
    print("En attente d'un cube (y >= {} px)...".format(PICKUP_Y_THRESHOLD))
    object_xy = [0.0, 0.0]
    while object_xy[1] < PICKUP_Y_THRESHOLD or object_xy == [0.0, 0.0]:
        object_xy = get_object_coord()
        time.sleep(0.02)
    print("Cube recu : x={} y={} (pixels)".format(object_xy[0], object_xy[1]))

    # 3) Pixels -> metres dans le repere du robot, plus les corrections
    x_obj_m, y_obj_m = camera_pixels_to_kinova_xy_m(object_xy[0], object_xy[1])

    take_object_pose = pose_attaque[:]                 # on garde l'orientation de la pince
    take_object_pose[0] = x_obj_m
    take_object_pose[1] = y_obj_m + Y_OFFSET_M + correction_parabolique(object_xy[0])
    take_object_pose[2] = pose_attaque[2] + Z_OFFSET_M

    # 4) Aller au cube
    if not move_to_pose(base, take_object_pose):
        print("Impossible d'atteindre le cube, on ne ferme pas la pince.")
        return False

    # 5) Saisir
    GripperCommand(base).Send_Gripper_Command_Close()
    print("Cube saisi")

    # 6) Retour
    ok = move_to_known_position(base, "attaque")
    ok = move_to_known_position(base, "transition") and ok
    return ok


# ============================================================
# MAIN
# ============================================================
def main():
    import argparse
    sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
    import utilities

    parser = argparse.ArgumentParser()
    parser.add_argument("--loops", type=int, default=1, help="Nombre de cubes a prendre")
    args = utilities.parseConnectionArguments(parser)

    with utilities.DeviceConnection.createTcpConnection(args) as router:
        base = BaseClient(router)
        base_cyclic = BaseCyclicClient(router)

        start_mqtt_receiver()
        try:
            GripperCommand(base).Send_Gripper_Command_Open()

            success = True
            for i in range(max(1, args.loops)):
                print("\n========== CYCLE {} / {} ==========".format(i + 1, args.loops))
                clear_object_coord()          # on repart d'une position "propre"
                success = take_object_sequence(base, base_cyclic)
                if not success:
                    break
                GripperCommand(base).Send_Gripper_Command_Open()   # on relache le cube

            return 0 if success else 1

        finally:
            base.Stop()
            stop_mqtt_receiver()


if __name__ == "__main__":
    exit(main())