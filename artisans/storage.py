import mimetypes
import os
import uuid
from functools import lru_cache

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from supabase import create_client


@lru_cache(maxsize=1)
def get_supabase_bucket():
    url = getattr(settings, "SUPABASE_URL", "")
    key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "")
    bucket_name = getattr(settings, "SUPABASE_STORAGE_BUCKET", "artisans-photos")

    if not url or not key:
        raise RuntimeError("Configuration Supabase Storage manquante.")

    client = create_client(url, key)
    return client.storage.from_(bucket_name)


class SupabaseStorage(Storage):

    def _save(self, name, content):
        extension = os.path.splitext(name)[1].lower()
        directory = os.path.dirname(name)

        filename = f"{uuid.uuid4().hex}{extension}"
        path = f"{directory}/{filename}" if directory else filename

        file_data = b"".join(content.chunks())

        content_type = (
            getattr(content, "content_type", None)
            or mimetypes.guess_type(name)[0]
            or "application/octet-stream"
        )

        get_supabase_bucket().upload(
            path,
            file_data,
            {
                "content-type": content_type,
                "upsert": "false",
            },
        )

        return path

    def _open(self, name, mode="rb"):
        data = get_supabase_bucket().download(name)
        return ContentFile(data, name=name)

    def exists(self, name):
        return False

    def url(self, name):
        return get_supabase_bucket().get_public_url(name)

    def delete(self, name):
        get_supabase_bucket().remove([name])
