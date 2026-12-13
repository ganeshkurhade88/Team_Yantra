# Team ID: replace with your assigned ID and rename this file, e.g. T01.py
# Five members and their contributions
# 1.
# 2.
# 3.
# 4.
# 5.

SENSORS = ["front"]  # One point used. Total budget is three.
memory = {}


def decide(s):
    """The simulator calls this function once per turn on either board."""
    # Movement demo only. Build your navigation and return strategy here.
    if s["front"] > 0:
        return "F"
    return "R"
