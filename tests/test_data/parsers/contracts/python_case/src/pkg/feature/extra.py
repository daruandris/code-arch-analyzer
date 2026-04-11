EXTRA_VALUE = 10


def audit(fn):
    return fn


@audit
def extra_func():
    return EXTRA_VALUE
