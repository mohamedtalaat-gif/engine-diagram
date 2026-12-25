"""A caller whose call is left open."""
from odd.good import fine


def target():
    return 2


def dynamic(obj):
    return obj.run()
