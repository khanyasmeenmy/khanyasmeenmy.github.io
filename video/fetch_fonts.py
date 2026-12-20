#!/usr/bin/env python3
"""Download the store's own web fonts (free, SIL Open Font License) from Google Fonts.

The fonts are fetched at render time instead of being committed, so the repository
stays small. IBM Plex Sans Arabic covers Arabic and Latin; Reem Kufi is the brand face.
"""
import os
import re
import sys
import urllib.request

CSS_URL = ("https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@500;700"
           "&family=Reem+Kufi:wght@700")
# An old user agent makes Google Fonts serve one complete .ttf per weight.
UA = "Mozilla/4.0"
NAMES = {
    ("IBM Plex Sans Arabic", "500"): "IBMPlexSansArabic-Medium.ttf",
    ("IBM Plex Sans Arabic", "700"): "IBMPlexSansArabic-Bold.ttf",
    ("Reem Kufi", "700"): "ReemKufi-Bold.ttf",
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main(dest):
    os.makedirs(dest, exist_ok=True)
    if all(os.path.isfile(os.path.join(dest, n)) for n in NAMES.values()):
        return
    css = fetch(CSS_URL).decode("utf-8")
    blocks = re.findall(r"@font-face\s*{(.*?)}", css, re.S)
    got = 0
    for b in blocks:
        fam = re.search(r"font-family:\s*'([^']+)'", b).group(1)
        wt = re.search(r"font-weight:\s*(\d+)", b).group(1)
        url = re.search(r"url\((https://fonts\.gstatic\.com/[^)]+\.ttf)\)", b)
        name = NAMES.get((fam, wt))
        if name and url:
            with open(os.path.join(dest, name), "wb") as f:
                f.write(fetch(url.group(1)))
            got += 1
    if got != len(NAMES):
        sys.exit("Could not download all fonts (%d of %d)." % (got, len(NAMES)))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "fonts"))
