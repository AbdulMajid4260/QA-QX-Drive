from django.conf import settings
from django.http import JsonResponse


class SecurityHeaders:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        length = request.META.get("CONTENT_LENGTH")
        if length and (not length.isdecimal() or int(length) > settings.UPLOAD_LIMIT + 1024 * 1024):
            return JsonResponse({"error": "This request exceeds the 64 MiB upload limit."}, status=413)
        response = self.get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; worker-src 'self'; media-src 'self'; img-src 'self' data: blob:; "
            "frame-src https://drive.google.com https://docs.google.com; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self' https://accounts.google.com"
        )
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.path == "/auth/callback":
            response["Referrer-Policy"] = "no-referrer"
        if not request.path.startswith("/static/"):
            response["Cache-Control"] = "no-store, private"
        return response
