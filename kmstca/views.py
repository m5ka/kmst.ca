from django.shortcuts import render


def csrf_failure(request, reason=""):
    """Render the CSRF failure page inside the site layout.

    Django's default view renders without the request, which the site's base
    template needs. The failure reason is deliberately not shown to visitors.
    """
    return render(request, "403_csrf.html", status=403)
