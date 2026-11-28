from storages.backends.s3 import S3Storage


class PrivateMediaStorage(S3Storage):
    def url(self, name, *args, **kwargs):
        raise NotImplementedError("Use uma rota do Django que verifique a autorização de acesso ao arquivo.")
