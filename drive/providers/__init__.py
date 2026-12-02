from contextlib import contextmanager
from .google import GoogleDrive


@contextmanager
def provider(account):
    service = GoogleDrive(account)
    try:
        yield service
    finally:
        service.close()
