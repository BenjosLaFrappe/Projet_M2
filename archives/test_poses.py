import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import sys
import threading

from kortex_api.autogen.client_stubs.BaseClientRpc import BaseClient
from kortex_api.autogen.messages import Base_pb2

TIMEOUT_DURATION = 40


def check_for_end_or_abort(e, result):
    def check(notification):
        print("EVENT : " + Base_pb2.ActionEvent.Name(notification.action_event))
        if notification.action_event in (Base_pb2.ACTION_END, Base_pb2.ACTION_ABORT):
            result["event"] = notification.action_event
            e.set()
    return check


def list_poses(base):
    action_type = Base_pb2.RequestedActionType()
    action_type.action_type = Base_pb2.REACH_JOINT_ANGLES
    return list(base.ReadAllActions(action_type).action_list)


def show_poses(poses):
    print("\nPoses disponibles :")
    for pose in poses:
        print("  -", pose.name)


def find_pose(poses, name):
    # Nom exact en priorité
    for pose in poses:
        if pose.name == name:
            return pose
    # Sinon, on ignore les majuscules et les espaces autour
    wanted = name.strip().casefold()
    matches = [p for p in poses if p.name.strip().casefold() == wanted]
    return matches[0] if len(matches) == 1 else None


def move_to_pose(base, pose):
    servo = Base_pb2.ServoingModeInformation()
    servo.servoing_mode = Base_pb2.SINGLE_LEVEL_SERVOING
    base.SetServoingMode(servo)

    e = threading.Event()
    result = {}
    notif = base.OnNotificationActionTopic(
        check_for_end_or_abort(e, result), Base_pb2.NotificationOptions()
    )

    try:
        print("Déplacement vers :", pose.name)
        base.ExecuteActionFromReference(pose.handle)
        if not e.wait(TIMEOUT_DURATION):
            print("Timeout -> arrêt du robot.")
            base.Stop()
        elif result["event"] == Base_pb2.ACTION_ABORT:
            print("Mouvement interrompu (ACTION_ABORT).")
        else:
            print("OK")
    except KeyboardInterrupt:
        base.Stop()
        print("\nMouvement arrêté.")
    finally:
        base.Unsubscribe(notif)


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
    import utilities
    import argparse

    parser = argparse.ArgumentParser()
    args = utilities.parseConnectionArguments(parser)

    with utilities.DeviceConnection.createTcpConnection(args) as router:
        base = BaseClient(router)
        show_poses(list_poses(base))

        while True:
            try:
                name = input("\nNom de la pose ('l' = liste, 'q' = quitter) : ").strip()
            except (KeyboardInterrupt, EOFError):
                print()
                break

            if not name:
                continue

            # Relu à chaque fois pour voir les poses ajoutées entre-temps
            poses = list_poses(base)
            pose = find_pose(poses, name)

            if pose is not None:
                move_to_pose(base, pose)
            elif name.lower() == "q":
                break
            elif name.lower() == "l":
                show_poses(poses)
            else:
                print("Pose '{}' introuvable ('l' pour voir la liste).".format(name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
