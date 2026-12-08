import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import sys
import threading

from kortex_api.autogen.client_stubs.BaseClientRpc import BaseClient
from kortex_api.autogen.messages import Base_pb2

TIMEOUT_DURATION = 40
POSES = ["transition", "Home", "attaque"]   # ordre des déplacements


def check_for_end_or_abort(e):
    def check(notification, e=e):
        print("EVENT : " + Base_pb2.ActionEvent.Name(notification.action_event))
        if notification.action_event in (Base_pb2.ACTION_END, Base_pb2.ACTION_ABORT):
            e.set()
    return check


def list_pose_names(base):
    action_type = Base_pb2.RequestedActionType()
    action_type.action_type = Base_pb2.REACH_JOINT_ANGLES
    return base.ReadAllActions(action_type).action_list


def move_to_known_position(base, known_pose):
    servo = Base_pb2.ServoingModeInformation()
    servo.servoing_mode = Base_pb2.SINGLE_LEVEL_SERVOING
    base.SetServoingMode(servo)

    handle = None
    for action in list_pose_names(base):
        if action.name == known_pose:
            handle = action.handle

    if handle is None:
        print("Pose '{}' introuvable".format(known_pose))
        return False

    e = threading.Event()
    notif = base.OnNotificationActionTopic(check_for_end_or_abort(e), Base_pb2.NotificationOptions())

    print("Déplacement vers :", known_pose)
    base.ExecuteActionFromReference(handle)
    finished = e.wait(TIMEOUT_DURATION)
    base.Unsubscribe(notif)

    print("OK" if finished else "Timeout")
    return finished


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
    import utilities
    import argparse

    parser = argparse.ArgumentParser()
    args = utilities.parseConnectionArguments(parser)

    with utilities.DeviceConnection.createTcpConnection(args) as router:
        base = BaseClient(router)

        # Vérification : toutes les poses existent ?
        known = [a.name for a in list_pose_names(base)]
        print("Poses connues du robot :", [repr(n) for n in known])
        missing = [p for p in POSES if p not in known]
        if missing:
            print("Poses manquantes :", missing, "-> rien n'est exécuté.")
            return 1

        for pose in POSES:
            if not move_to_known_position(base, pose):
                print("Échec sur", pose, "-> arrêt.")
                return 1
    return 0


if __name__ == "__main__":
    exit(main())
