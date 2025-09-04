import os
def getenv(name: str, default=None, secret: bool=False):
    val = os.getenv(name, default)
    return val