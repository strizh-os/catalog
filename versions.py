#!/usr/bin/env python3
"""Asks winget's public repository for the current version and size of every program: versions.py OUT.json

A GitHub workflow runs it once a day. The result is not signed, so StrizhOS only shows it and never decides anything by it."""
import concurrent.futures, json, os, pathlib, re, sys, urllib.request

HERE = pathlib.Path(__file__).parent
VERSION = re.compile(r"\d[\w.+-]{0,39}", re.A)


def get(url, **more):
    head = {"User-Agent": "strizh-catalog"}
    if url.startswith("https://api.github.com/") and (t := os.environ.get("GITHUB_TOKEN")): head["Authorization"] = "Bearer " + t
    return urllib.request.urlopen(urllib.request.Request(url, headers=head, **more), timeout=30)


def order(v): return [(1, int(x), "") if x.isdigit() else (0, 0, x) for x in re.split(r"[.+-]", v)]


def newest(names): return max((n for n in names if VERSION.fullmatch(n)), key=order)


def ask(package):
    where = package[0].lower() + "/" + package.replace(".", "/")
    dirs = json.load(get(f"https://api.github.com/repos/microsoft/winget-pkgs/contents/manifests/{where}"))
    version = newest([d["name"] for d in dirs if d["type"] == "dir"])
    text = get(f"https://raw.githubusercontent.com/microsoft/winget-pkgs/master/manifests/{where}/{version}/{package}.installer.yaml").read().decode()
    # One installer after another; the 64-bit one is what nearly everybody gets.
    parts = re.split(r"(?m)^- ", text.split("Installers:", 1)[1]); url = lambda p: re.search(r"InstallerUrl: *(\S+)", p)
    best = [p for p in parts if re.search(r"Architecture: *x64", p) and url(p)] or [p for p in parts if url(p)]
    fact = {"version": version}
    try:
        if size := int(get(url(best[0])[1], method="HEAD").headers.get("Content-Length") or 0): fact["size"] = size
    except OSError as e: print(f"{package}: size is unknown, {e}", file=sys.stderr)
    return fact


def main():
    out = pathlib.Path(sys.argv[1]); old = json.loads(out.read_text("utf-8")) if out.exists() else {}; new = {}
    ids = {}
    for f in sorted((HERE / "packages").glob("*.json")):
        p = json.loads(f.read_text("utf-8"))
        if w := p["source"].get("winget"): ids[p["id"]] = w
    with concurrent.futures.ThreadPoolExecutor(6) as pool: jobs = {i: pool.submit(ask, w) for i, w in ids.items()}
    for i, j in jobs.items():
        # What could not be asked today keeps what was known.
        try: new[i] = j.result()
        except Exception as e:
            print(f"{i}: {e!r}", file=sys.stderr)
            if i in old: new[i] = old[i]
    if not new: sys.exit("nothing was found")
    out.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n", "utf-8"); print(len(new), "of", len(ids))


if __name__ == "__main__": main()
