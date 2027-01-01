import json
import os
import re
from xml.etree import ElementTree as ET
from base64 import b64decode
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

from activity import grey, label, red, white

ET.register_namespace("", "http://www.w3.org/2000/svg")

ASSETS = Path(__file__).with_name("assets")
PROJECTS = {
    "NetGuard": ("NetGuard", "Monitor network traffic and audit local security settings.",
                 "netguard.svg", "#30deba"),
    "Link-Graph": ("Link Graph", "Map connections between people, events and documents.",
                   "link-graph.svg", "#a398ff"),
}


def api(repo, path=""):
    url = f"https://api.github.com/repos/Liubomyr2006/{repo}{path}"
    request = Request(url, headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]})
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def version(repo):
    path = "package.json" if repo == "Link-Graph" else "netguard/__init__.py"
    source = b64decode(api(repo, "/contents/" + path)["content"]).decode()
    if repo == "Link-Graph":
        return json.loads(source)["version"]
    match = re.search(r"""^__version__\s*=\s*['"]([^'"]+)['"]""", source, re.M)
    return match.group(1) if match else None


def stats(repo):
    meta = api(repo)
    total = 0
    page = 1
    while True:
        releases = api(repo, f"/releases?per_page=100&page={page}")
        for release in releases:
            if release["draft"] or release["prerelease"]:
                continue
            for asset in release["assets"]:
                if asset["name"].lower().endswith((".zip", ".exe", ".msi", ".dmg", ".deb",
                                                   ".appimage", ".tar.gz", ".rpm", ".pkg")):
                    total += asset["download_count"]
        if len(releases) < 100:
            break
        page += 1
    latest = api(repo, "/releases/latest")["tag_name"].lstrip("v")
    return meta["language"] or "Mixed", meta["stargazers_count"], total, latest, version(repo)


def card(repo, language, stars, downloads, release, source):
    name, description, logo, accent = PROJECTS[repo]
    version_text = f"Release v{release}"
    if source and source.lstrip("v") != release:
        version_text = f"Source v{source.lstrip('v')} / {version_text}"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 960 182" width="960" height="182" font-family="DejaVu Sans Mono,monospace">
        <title>{escape(name)} • {escape(version_text)} • {stars} stars • {downloads} downloads</title>
        <rect width="960" height="182" rx="14" fill="#101116"/>
        <path d="M170 28V154" stroke="#30313c"/>
        <path d="M905 50l20 -20m-17 0h17v17" stroke="{red}" stroke-width="2.5" fill="none"/>"""
    path = ASSETS / "logos" / logo
    icon = ET.parse(path).getroot()
    icon.attrib.update(x="29", y="35", width="112", height="112")
    svg += ET.tostring(icon, encoding="unicode")
    svg += label(200,58,name,32,white,700)
    svg += f'<text x="876" y="54" text-anchor="end" font-size="17" fill="{accent}">{escape(version_text)}</text>'
    svg += label(200,96,description,19,"#d1d2dc")
    svg += f"""<circle cx="207" cy="139" r="6" fill="{accent}"/>
        <g fill="none" stroke="{grey}" stroke-width="1.8" stroke-linejoin="round">
        <path transform="translate(408 128)" d="m11 1 3.2 6.6 7.3 1-5.3 5.2 1.3 7.2-6.5-3.4L4.5 21l1.3-7.2L.5 8.6l7.3-1Z"/>
        <path transform="translate(613 128)" d="M11 1v14m-6-6 6 6 6-6M2 15v5h18v-5"/></g>"""
    svg += label(225,145,language,18)
    svg += label(442,145,f"{stars:,} {'star' if stars == 1 else 'stars'}",18)
    svg += label(648,145,f"{downloads:,} {'download' if downloads == 1 else 'downloads'}",18)
    return svg + "</svg>"


if __name__ == "__main__":
    for repo in PROJECTS:
        svg = card(repo, *stats(repo))
        (ASSETS / (repo.lower()+".svg")).write_text(svg, encoding="utf-8")
