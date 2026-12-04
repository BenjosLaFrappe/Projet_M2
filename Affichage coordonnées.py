import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import sys
import time
from kortex_api.autogen.client_stubs.BaseCyclicClientRpc import BaseCyclicClient


def main():
    sys.path.insert(0, os.path.dirname(__file__))
    import utilities

    args = utilities.parseConnectionArguments()

    with utilities.DeviceConnection.createTcpConnection(args) as router:
        pose = BaseCyclicClient(router)
        while True:
            b = pose.RefreshFeedback().base
            print("x={:.3f} y={:.3f} z={:.3f}".format(b.tool_pose_x, b.tool_pose_y, b.tool_pose_z))
            time.sleep(0.2)


if __name__ == "__main__":
    main()
