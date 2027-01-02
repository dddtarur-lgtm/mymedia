from drf_spectacular.extensions import OpenApiAuthenticationExtension


class AccessKeyScheme(OpenApiAuthenticationExtension):
    target_class = "apps.common.authentication.AccessKeyAuthentication"
    name = "AccessKeyAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "X-Access-Key",
            "description": "Access key passed in the X-Access-Key header (or Authorization: Bearer <key>).",
        }


def tag_endpoints_by_feature(result, generator, request, public):
    """Group OpenAPI endpoints cleanly by feature instead of one flat list."""
    paths = result.get("paths", {})
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        tag = _resolve_feature_tag(path)
        for method, operation in path_item.items():
            if isinstance(operation, dict) and method.lower() in {
                "get",
                "post",
                "put",
                "patch",
                "delete",
                "options",
                "head",
            }:
                operation["tags"] = [tag]
    return result


def _resolve_feature_tag(path: str) -> str:
    if path.startswith("/api/v1/open/"):
        return "Open APIs (AI Tool)"
    if any(
        path.startswith(p)
        for p in (
            "/api/v1/videos",
            "/api/v1/tags",
            "/api/v1/bookmarks",
            "/api/v1/dashboard",
            "/api/v1/search",
        )
    ):
        return "Videos"
    if any(path.startswith(p) for p in ("/api/v1/scripts", "/api/v1/script-rows")):
        return "Scripts"
    if any(path.startswith(p) for p in ("/api/v1/parts", "/api/v1/prompts")):
        return "Parts & Prompts"
    if any(path.startswith(p) for p in ("/api/v1/files", "/api/v1/links")):
        return "Files & Links"
    if any(path.startswith(p) for p in ("/api/v1/insights", "/api/v1/retention-points")):
        return "Insights"
    if any(
        path.startswith(p)
        for p in ("/api/v1/hooks", "/api/v1/templates", "/api/v1/lessons")
    ):
        return "Library"
    if path.startswith("/api/v1/planned-posts"):
        return "Calendar"
    if any(path.startswith(p) for p in ("/api/v1/instagram", "/api/v1/publications")):
        return "Publishing"
    if path.startswith("/api/v1/account"):
        return "Profile & Account"
    return "System & Trash"
