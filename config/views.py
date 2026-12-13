from django.http import JsonResponse


def api_root(_request):
    return JsonResponse(
        {
            "message": "Saar Boilerplate API",
            "endpoints": {
                "register": "/api/auth/register/",
                "login": "/api/auth/login/",
                "refresh": "/api/auth/refresh/",
                "organizations": "/api/organizations/",
                "projects": "/api/projects/",
            },
        }
    )
