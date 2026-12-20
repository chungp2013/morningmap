"""Fill the brief template with one day's data and notes.
Usage: py build_page.py DATA.json NOTES.json OUT.html

Adds a short sector group (g) to every stock row (and to the favourites search list), embeds the cached logos from
data/logos/ as data URIs, and marks US tickers EDGAR cannot resolve.
build_ux.py reuses enrich() for the UX candidate pages.
"""
import sys, json, pathlib
from stock_meta import group, logo_uri, NO_SEC, BAD_LOGO, SHORT, KO

root = pathlib.Path(__file__).parent.parent
SUF = {"KOSPI": ".KS", "KOSDAQ": ".KQ", "NASDAQ": ""}


def enrich(data):
    """Add g / sn / nosec to stock rows in place; return the logo map."""
    logos = {}
    for m, suf in SUF.items():
        for lst in ("top", "up", "dn"):
            for s in data[m][lst]:
                key = s.get("code") or s["n"]
                s["g"] = group(key, s.get("sec"))
                if s["n"] in SHORT:
                    s["sn"] = SHORT[s["n"]]
                if m == "NASDAQ" and key in NO_SEC:
                    s["nosec"] = 1
                f = root / "data" / "logos" / f"{key}{suf}.png"
                if key not in logos and f.exists() and f"{key}{suf}" not in BAD_LOGO:
                    uri, sq, light = logo_uri(f)
                    logos[key] = {"u": uri, "sq": sq, **({"dk": 1} if light else {})}
    # search list for favourites: sector group, Korean alias for US names, no long industry text
    for m, rows in data.get("all", {}).items():
        for s in rows:
            key = s.get("code") or s["n"]
            s["g"] = group(key, s.pop("sec", None))
            if m == "NASDAQ" and key in KO:
                s["ko"] = KO[key]
            if m == "NASDAQ" and key in NO_SEC:
                s["nosec"] = 1
    return logos


def js(obj):  # JSON is valid JS; escape "</" so text can never close the script tag
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


if __name__ == "__main__":
    data_p, notes_p, out = sys.argv[1:4]
    data = json.load(open(data_p, encoding="utf-8"))
    notes = json.load(open(notes_p, encoding="utf-8"))
    logos = enrich(data)
    tpl = (root / "prototype" / "brief.template.html").read_text(encoding="utf-8")
    vp = root / "app" / "vapid_public.txt"   # Web Push public key (push_keys.py)
    vapid = vp.read_text().strip() if vp.exists() else None
    html = (tpl.replace("/*__DATA__*/null", js(data))
               .replace("/*__NOTES__*/null", js(notes))
               .replace("/*__LOGOS__*/null", js(logos))
               .replace("/*__VAPID__*/null", js(vapid)))
    pathlib.Path(out).write_text(html, encoding="utf-8")
    print("wrote", out, len(html) // 1024, "KB,", len(logos), "logos")
