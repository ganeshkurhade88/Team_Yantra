import json
import runpy
import sys

channel = sys.stdout
sys.stdout = sys.stderr
bot = runpy.run_path(sys.argv[1])


def reply(request):
    if request is None:
        return bot["SENSORS"]
    return bot["decide"](request)


if len(sys.argv) == 2:
    for line in sys.stdin:
        print(json.dumps(reply(json.loads(line))), file=channel, flush=True)
else:
    import rclpy
    from std_msgs.msg import String
    rclpy.init(args=[])
    prefix = sys.argv[2]
    node = rclpy.create_node("bot_" + prefix)
    output = node.create_publisher(String, "/" + prefix + "/action", 10)
    last = None
    response = None

    def receive(msg):
        global last, response
        index, request = json.loads(msg.data)
        if index != last:
            response = String(data=json.dumps([index, reply(request)]))
            last = index
        output.publish(response)

    node.create_subscription(String, "/" + prefix + "/sense", receive, 10)
    rclpy.spin(node)
