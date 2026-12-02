#!/usr/bin/env python3
"""Enable CarPlay on the official, unsigned Coda iOS IPA.

The upstream project already ships all CarPlay Swift code inside the binary; the
release build deliberately omits three things that make the system expose the
app on CarPlay:

  1. Info.plist: UISupportsCarPlay
  2. Info.plist: UIApplicationSceneManifest / CPTemplateApplicationSceneSessionRoleApplication
  3. Code signature: com.apple.developer.carplay-audio entitlement

This script patches 1 and 2 into the built app, writes an entitlements plist,
and signs the main executable (ldid preferred, codesign ad-hoc fallback) so
TrollStore can extract and re-apply that entitlement on installation.
"""

import argparse
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

SCENE_ROLE = "CPTemplateApplicationSceneSessionRoleApplication"


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--ipa", required=True, help="input unsigned IPA")
    p.add_argument("--out", required=True, help="output patched IPA")
    p.add_argument("--bundle-id", default="wow.caicai.coda.carplay")
    p.add_argument("--display-name", default="Coda CarPlay")
    p.add_argument("--delegate", default="CodaIOS.CarPlaySceneDelegate")
    p.add_argument("--executable", default=None,
                   help="main executable name; read from Info.plist when omitted")
    return p.parse_args()


def patch_info_plist(app: Path, args):
    info_path = app / "Info.plist"
    with info_path.open("rb") as f:
        info = plistlib.load(f)

    executable = args.executable or info["CFBundleExecutable"]

    info["CFBundleIdentifier"] = args.bundle_id
    info["CFBundleDisplayName"] = args.display_name
    info["UISupportsCarPlay"] = True

    manifest = info.get("UIApplicationSceneManifest")
    if not isinstance(manifest, dict):
        manifest = {}
    manifest["UIApplicationSupportsMultipleScenes"] = True
    configurations = manifest.get("UISceneConfigurations")
    if not isinstance(configurations, dict):
        configurations = {}
    configurations[SCENE_ROLE] = [
        {
            "UISceneConfigurationName": "CarPlay",
            "UISceneClassName": "CPTemplateApplicationScene",
            "UISceneDelegateClassName": args.delegate,
        }
    ]
    manifest["UISceneConfigurations"] = configurations
    info["UIApplicationSceneManifest"] = manifest

    with info_path.open("wb") as f:
        plistlib.dump(info, f, fmt=plistlib.FMT_XML, sort_keys=True)

    return executable


def write_entitlements(path: Path, bundle_id: str):
    # No get-task-allow: iOS 16 Developer Mode is not required for this app.
    # TrollStore keeps these keys and adds container-required itself.
    entitlements = {
        "com.apple.developer.carplay-audio": True,
        "application-identifier": f"TROLLTROLL.{bundle_id}",
        "com.apple.developer.team-identifier": "TROLLTROLL",
        "keychain-access-groups": ["TROLLTROLL.*", "com.apple.token"],
    }
    with path.open("wb") as f:
        plistlib.dump(entitlements, f, fmt=plistlib.FMT_XML, sort_keys=True)


def sign(binary: Path, entitlements: Path):
    ldid = shutil.which("ldid")
    if ldid:
        cmd = [ldid, "-S" + str(entitlements), str(binary)]
        print("signing:", " ".join(cmd), flush=True)
        subprocess.run(cmd, check=True)
        return "ldid"

    codesign = shutil.which("codesign")
    if codesign:
        cmd = [codesign, "--force", "--sign", "-",
               "--entitlements", str(entitlements), str(binary)]
        print("signing:", " ".join(cmd), flush=True)
        subprocess.run(cmd, check=True)
        return "codesign-adhoc"

    raise RuntimeError("neither ldid nor codesign is available; cannot embed entitlements")


def repack(payload_root: Path, out: Path):
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted((payload_root / "Payload").rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(payload_root).as_posix())
            elif path.is_symlink():
                info = zipfile.ZipInfo(path.relative_to(payload_root).as_posix())
                info.external_attr = (0o120777 << 16)
                z.writestr(info, os.readlink(path))


def main():
    args = parse_args()
    src = Path(args.ipa).resolve()
    dst = Path(args.out).resolve()
    if not src.is_file():
        raise SystemExit(f"input IPA not found: {src}")

    with tempfile.TemporaryDirectory(prefix="coda-carplay-") as td:
        root = Path(td)
        with zipfile.ZipFile(src) as z:
            z.extractall(root)

        apps = list((root / "Payload").glob("*.app"))
        if len(apps) != 1:
            raise SystemExit(f"expected exactly one .app bundle, found {len(apps)}")
        app = apps[0]
        print("app bundle:", app.name, flush=True)

        executable = patch_info_plist(app, args)
        binary = app / executable
        if not binary.is_file():
            raise SystemExit(f"main executable missing: {binary}")

        ent = root / "carplay.entitlements.plist"
        write_entitlements(ent, args.bundle_id)
        method = sign(binary, ent)
        repack(root, dst)

        print(f"wrote {dst} ({dst.stat().st_size} bytes)", flush=True)
        print(f"bundle id: {args.bundle_id}", flush=True)
        print(f"display name: {args.display_name}", flush=True)
        print(f"delegate: {args.delegate}", flush=True)
        print(f"signing method: {method}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
