"""Private FileSystemStorage that isolates uploaded documents outside public media."""

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateDocumentStorage(FileSystemStorage):
    """Store uploaded personal documents in PRIVATE_MEDIA_ROOT, honoring dynamic settings."""

    def __init__(self):
        super().__init__(location=settings.PRIVATE_MEDIA_ROOT)

    @property
    def base_location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)

    @base_location.setter
    def base_location(self, value):
        self._base_location = value

    @property
    def location(self):
        return str(settings.PRIVATE_MEDIA_ROOT)
