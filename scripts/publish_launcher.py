"""Version and publish the independent ECS client into ElektraLauncher."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parent.parent
TARGET = "XxD4rkNoahtorious666xX/ElektraLauncher"
SOURCE = "XxD4rkNoahtorious666xX/Elektra-Control-Server---Client"
ENDPOINT = f"repos/{TARGET}/contents/programs.json"
ID = "ecc"
APP_ID = "Elektra.ControlServer.Client"
ASSET = "ecc_Setup.exe"
VERSION = re.compile(r"([0-9]+)\.([0-9]+)\.([0-9]+)")


def ver(text):
    m = VERSION.fullmatch(text)
    if not m:
        raise ValueError(f"Ugyldig versjon: {text!r}")
    return tuple(int(i) for i in m.groups())


def fmt(parts):
    return ".".join(map(str, parts))


def gh(*args, body=None):
    return subprocess.run(
        ["gh", *args], input=json.dumps(body) if body is not None else None,
        text=True, encoding="utf-8", stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, check=True, timeout=600,
    ).stdout


def catalog():
    data = json.loads(gh("api", ENDPOINT + "?ref=main"))
    raw = json.loads(base64.b64decode(data["content"]))
    if raw.get("schema") != 1 or not isinstance(raw.get("programs"), list):
        raise ValueError("Launcherens programs.json har ukjent skjema.")
    existing(raw)  # Validate identity before release.
    return raw, data["sha"]


def existing(raw):
    found = [p for p in raw["programs"] if p.get("id") == ID]
    if len(found) > 1:
        raise ValueError("Duplikat av ecc i programs.json.")
    for p in raw["programs"]:
        if p.get("app_id", "").casefold() == APP_ID.casefold() and p.get("id") != ID:
            raise ValueError("AppId til ECS-klienten brukes allerede av en annen program-ID.")
    if found and found[0].get("app_id") != APP_ID:
        raise ValueError("Klientoppføringen har feil AppId.")
    return found[0] if found else None


def choose_version(base, previous, bump):
    if previous is None:
        return base
    a, b, c = previous
    if bump == "major":
        next_ver = (a + 1, 0, 0)
    elif bump == "minor":
        next_ver = (a, b + 1, 0)
    else:
        next_ver = (a, b, c + 1)
    return max(base, next_ver)


def source_commit():
    sha = os.environ["GITHUB_SHA"]
    if not re.fullmatch(r"[a-fA-F0-9]{40}", sha):
        raise ValueError("Ugyldig GITHUB_SHA.")
    if os.environ.get("GITHUB_REPOSITORY", "").casefold() != SOURCE.casefold():
        raise ValueError("Workflowen kjører i feil kildekoderepositorium.")
    if os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise ValueError("Publisering er kun tillatt fra main.")
    return sha


def base_version():
    text = (ROOT / "version.txt").read_text(encoding="utf-8-sig")
    match = re.search(r"StringStruct\('FileVersion', '([0-9.]+)'\)", text)
    if not match:
        raise ValueError("Fant ikke FileVersion i version.txt.")
    return ver(match[1])


def prepare(bump):
    sha = source_commit()
    base = base_version()
    if not os.environ.get("GH_TOKEN"):
        print("Ingen ELEKTRA_PUBLISH_TOKEN: bygger kun Actions-artifact.")
        outputs = {"skip": "false", "version": fmt(base), "publish": "false"}
    else:
        raw, _ = catalog()
        item = existing(raw)
        if item and item.get("enabled") and item.get("source_commit") == sha:
            print("Denne commiten er allerede publisert.")
            outputs = {"skip": "true", "version": item["version"], "publish": "false"}
        else:
            tags = gh("api", "--paginate", f"repos/{TARGET}/tags?per_page=100",
                      "--jq", ".[].name").splitlines()
            known = [ver(t[len(ID)+2:]) for t in tags if re.fullmatch(rf"{ID}-v[0-9]+\.[0-9]+\.[0-9]+", t)]
            if item and item.get("enabled"):
                known.append(ver(item["version"]))
            if bump == "auto":
                event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
                message = (event.get("head_commit") or {}).get("message", "")
                bump = "major" if message.lower().startswith("major:") else "minor" if message.lower().startswith("minor:") else "patch"
            version = fmt(choose_version(base, max(known) if known else None, bump))
            outputs = {"skip": "false", "version": version, "publish": "true"}
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        for key, value in outputs.items():
            stream.write(f"{key}={value}\n")


def replace_once(path, pattern, replacement):
    text = path.read_text(encoding="utf-8-sig")
    new, count = re.subn(pattern, replacement, text, flags=re.M)
    if count != 1:
        raise ValueError(f"Forventet ett versjonsfelt i {path.name}, fant {count}.")
    path.write_text(new, encoding="utf-8-sig" if path.suffix==".iss" else "utf-8")


def apply_version(version):
    parts = ver(version)
    if any(n > 65535 for n in parts):
        raise ValueError("Windows-versjonsfeltene må være 0–65535.")
    numbers = ", ".join(map(str, (*parts, 0)))
    path = ROOT / "version.txt"
    for key in ("filevers", "prodvers"):
        replace_once(path, rf"({key}\s*=\s*)\([^)]*\)", lambda m: m[1]+f"({numbers})")
    for key in ("FileVersion", "ProductVersion"):
        replace_once(path, rf"StringStruct\('{key}', '[^']*'\)", lambda _: f"StringStruct('{key}', '{version}')")
    replace_once(ROOT / "installer.iss", r'^#define\s+MyAppVersion\s+"[^"]+"[ \t]*$',
                 lambda _: f'#define MyAppVersion "{version}"')
    replace_once(ROOT / "installer.iss", r'^VersionInfoVersion\s*=[^\r\n]+$',
                 lambda _: f'VersionInfoVersion={version}.0')


def update(raw, version, sha, digest, size):
    item = existing(raw)
    if item and item.get("enabled"):
        if item.get("source_commit") == sha and item.get("version") == version:
            if item.get("sha256") == digest and item.get("size") == size:
                return False
            raise ValueError("Publisert versjon har annen kontrollsum.")
        if ver(item["version"]) >= ver(version):
            raise ValueError("Katalogen har allerede samme eller nyere versjon.")
    if item is None:
        item = {}
        raw["programs"].append(item)
    item.update(
        id=ID, name="Elektra Control Server - Client", short="ECS Client",
        description="Fjernstyr lyd, lys og kortdatabase på Elektra Control Server.",
        version=version, app_id=APP_ID, executable="Elektra Control Server - Client.exe",
        tag=f"{ID}-v{version}", asset=ASSET, sha256=digest, size=size,
        enabled=True, source_repository=SOURCE, source_commit=sha,
    )
    item["data_dirs"] = ["Elektra/Control Server - Client"]
    item["legacy_paths"] = []
    return True


def publish(version, installer):
    sha = source_commit()
    ver(version)
    installer = Path(installer).resolve()
    if installer.name != ASSET:
        raise ValueError("Uventet filnavn på installer.")
    with installer.open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("Installeren er ikke en Windows EXE.")
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    size = installer.stat().st_size
    if not 0 < size < 2 * 1024**3:
        raise ValueError("Ugyldig filstørrelse for release.")
    tag = f"{ID}-v{version}"
    raw, _ = catalog()
    if not update(raw, version, sha, digest, size):
        print("Allerede publisert.")
        return
    # gh uploads assets before publishing; don't overwrite existing releases.
    gh("release", "create", tag, str(installer), "--repo", TARGET,
       "--target", "main", "--title", f"Elektra Control Server - Client {version}",
       "--notes", f"Kilde: https://github.com/{SOURCE}/commit/{sha}\nSHA256: {digest}",
       "--latest=false")
    release = json.loads(gh("api", f"repos/{TARGET}/releases/tags/{tag}"))
    assets = [a for a in release["assets"] if a["name"] == ASSET]
    if release.get("draft") or release.get("prerelease") or len(assets) != 1:
        raise ValueError("Release eller asset kunne ikke bekreftes.")
    uploaded = assets[0]
    if uploaded.get("state") != "uploaded" or uploaded.get("size") != size:
        raise ValueError("Opplastet fil har feil størrelse eller status.")
    if uploaded.get("digest"):
        if uploaded["digest"] != f"sha256:{digest}":
            raise ValueError("Opplastet fil har feil SHA256.")
    else:
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            gh("release", "download", tag, "--repo", TARGET, "--pattern", ASSET, "--dir", directory)
            with (Path(directory)/ASSET).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError("Opplastet fil har feil SHA256.")
    # Refetch the catalog on each attempt: never discard other programs' updates.
    for i in range(4):
        raw, blob = catalog()
        if not update(raw, version, sha, digest, size):
            return
        payload = {
            "message": f"Publish {ID} {version}",
            "content": base64.b64encode((json.dumps(raw, ensure_ascii=False, indent=2) + "\n").encode()).decode(),
            "sha": blob, "branch": "main",
        }
        try:
            gh("api", "--method", "PUT", ENDPOINT, "--input", "-", body=payload)
            print(f"Publisert {version}: https://github.com/{TARGET}/releases/tag/{tag}")
            return
        except subprocess.CalledProcessError as exc:
            status = exc.stderr or ""
            if i == 3 or not ("HTTP 409" in status or "HTTP 422" in status):
                raise
            time.sleep(2 * (i + 1))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="op", required=True)
    select = sub.add_parser("prepare")
    select.add_argument("--bump", choices=("auto", "patch", "minor", "major"), default="auto")
    apply = sub.add_parser("apply-version")
    apply.add_argument("version")
    pub = sub.add_parser("publish")
    pub.add_argument("version")
    pub.add_argument("installer")
    args = p.parse_args()
    try:
        if args.op == "prepare": prepare(args.bump)
        elif args.op == "apply-version": apply_version(args.version)
        else: publish(args.version, args.installer)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"GitHub CLI mislyktes: {exc.stderr.strip()}") from None


if __name__ == "__main__":
    main()
