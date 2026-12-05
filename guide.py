"""
guide.py
The in-app User Guide (/guide), rendered from USER_GUIDE.md so the app and GitHub
show the same text.

Each "## N. Title" section in USER_GUIDE.md is followed by a comment naming the roles
it is for, e.g. <!-- roles: traveller restaurant hotel -->. The app shows a role only
its own sections: a traveller never sees the owner chapters and an owner sees just
their dashboard chapter plus the WhatsApp / email one.
"""

import os
import re

import markdown

GUIDE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "USER_GUIDE.md")
SCREENSHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "screenshots")
ROLES = ("traveller", "restaurant", "hotel")
ROLE_TITLES = {"traveller": "Traveller", "restaurant": "Restaurant owner", "hotel": "Hotel owner"}

_SECTION = re.compile(r"^## (\d+)\. (.+?)\s*\n<!-- roles: ([a-z ]+) -->\s*\n(.*?)(?=^## |\Z)", re.M | re.S)
_cache = {"mtime": None, "sections": []}


def slug(number, title):
    """GitHub's heading id, so links like (#5-cancel-a-booking) work in both places."""
    text = f"{number}. {title}".lower()
    return re.sub(r"\s+", "-", re.sub(r"[^\w\s-]", "", text)).strip("-")


def _render(body):
    body = re.sub(r"^---\s*$", "", body, flags=re.M)                          # section dividers
    body = re.sub(r"\[([^\]]+)\]\(README\.md[^)]*\)", r"\1", body)            # README links: GitHub only
    html = markdown.markdown(body, extensions=["tables"], output_format="html")
    html = html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    return html


def sections(image_url):
    """Every section: {number, title, id, roles, html}. Re-read when USER_GUIDE.md changes.
    image_url(name) gives the address of docs/screenshots/<name> (added per call, not cached)."""
    mtime = os.path.getmtime(GUIDE_PATH)
    if _cache["mtime"] != mtime:
        with open(GUIDE_PATH, encoding="utf-8") as f:
            text = f.read()
        _cache["sections"] = [
            {"number": int(n), "title": title, "id": slug(n, title), "roles": set(roles.split()),
             "html": _render(body)}
            for n, title, roles, body in _SECTION.findall(text)]
        _cache["mtime"] = mtime
    fix_images = lambda html: re.sub(r'src="docs/screenshots/([\w.-]+)"', lambda m: f'src="{image_url(m.group(1))}"', html)
    return [{**s, "html": fix_images(s["html"])} for s in _cache["sections"]]


def for_role(role, image_url):
    """The sections one role sees. Owners get their own chapter first."""
    mine = [s for s in sections(image_url) if role in s["roles"]]
    if role != "traveller":
        mine.sort(key=lambda s: (s["roles"] != {role}, s["number"]))
    return mine
