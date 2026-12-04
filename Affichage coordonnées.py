import os
import sys
import time
from kortex_api.autogen.client_stubs.BaseClientRpc import BaseClient
from kortex_api.autogen.client_stubs.BaseCyclicClientRpc import BaseCyclicClient
from kortex_api.autogen.messages import Base_pb2


def main():
    sys.path.insert(0, os.path.dirname(__file__))
    import utilities
    args = utilities.parseConnectionArguments()

    with utilities.DeviceConnection.createTcpConnection(args) as router:
        base = BaseClient(router)
        pose = BaseCyclicClient(router)

        # Mode haut niveau + effacer les défauts
        m = Base_pb2.ServoingModeInformation()
        m.servoing_mode = Base_pb2.SINGLE_LEVEL_SERVOING
        base.SetServoingMode(m)
        base.ClearFaults()

        # Activer l'admittance cartésienne (déplacement libre à la main)
        adm = Base_pb2.Admittance()
        adm.admittance_mode = Base_pb2.AdmittanceMode.Value("CARTESIAN")
        base.SetAdmittance(adm)
        print("Admittance activée : tu peux bouger le bras (Ctrl+C pour quitter)")

        try:
            while True:
                b = pose.RefreshFeedback().base
                print("x={:.3f} y={:.3f} z={:.3f}".format(
                    b.tool_pose_x, b.tool_pose_y, b.tool_pose_z))
                time.sleep(0.2)


if __name__ == "__main__":
    main()