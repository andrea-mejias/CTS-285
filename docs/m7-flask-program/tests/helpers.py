"""Test helpers."""
import re


class Browser:
    """Thin wrapper around the Flask test client that handles CSRF like a real browser."""

    def __init__(self, client):
        self.c = client

    def token(self):
        html = self.c.get("/").get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html) or self._no_token(html)

    def _no_token(self, html):
        # Home has no forms; fetch a page that does.
        html = self.c.get("/checker").get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html)

    def get(self, path, **kw):
        return self.c.get(path, **kw)

    def post(self, path, data=None, follow=True, csrf=True, **kw):
        data = dict(data or {})
        if csrf:
            data["csrf_token"] = self.token().group(1)
        return self.c.post(path, data=data, follow_redirects=follow, **kw)

    def page(self, path):
        return self.c.get(path).get_data(as_text=True)

    def step(self, path):
        """Current hidden 'step' value from a page, as the browser would submit it."""
        m = re.search(r'name="step" value="([^"]*)"', self.page(path))
        return m.group(1) if m else None
