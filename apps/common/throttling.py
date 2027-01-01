from rest_framework.throttling import SimpleRateThrottle


class AccessKeyRateThrottle(SimpleRateThrottle):
    scope = "access_key"

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class UploadRateThrottle(SimpleRateThrottle):
    scope = "upload"

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}
