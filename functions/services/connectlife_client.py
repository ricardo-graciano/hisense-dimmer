import logging
from functools import cache

from connectlife.api import ConnectLifeApi

from config import EMAIL, PASSWORD

# Upstream exceptions and debug logs may contain device and account details.
sdk_log = logging.getLogger("connectlife")
sdk_log.addHandler(logging.NullHandler())
sdk_log.propagate = False


class ConfigurationUnavailable(Exception):
    pass


@cache
def client() -> ConnectLifeApi:
    if not EMAIL.value or not PASSWORD.value:
        raise ConfigurationUnavailable
    return ConnectLifeApi(EMAIL.value, PASSWORD.value)
