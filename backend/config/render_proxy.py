from ipaddress import ip_address


def render_client_address(get_response):
    """Use the visitor address supplied by Render's public HTTPS ingress."""
    def middleware(request):
        connection = request.headers.get("CF-Connecting-IP")
        forwarded = request.headers.get("True-Client-IP")
        if request.is_secure() and connection and forwarded:
            try:
                visitor = ip_address(connection)
                if visitor == ip_address(forwarded):
                    request.META["REMOTE_ADDR"] = str(visitor)
            except ValueError:
                pass
        return get_response(request)

    return middleware
