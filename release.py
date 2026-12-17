#!/usr/bin/env python3
"""Test a committed release snapshot locally. Only --publish may write to GitHub."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

REPO = "apoorvdarshan/lithosai-bar"
BRANCH = "main"
VERSION = r"v(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def api(path, *args):
    return json.loads(output("gh", "api", "--hostname", "github.com",
                             f"repos/{REPO}/{path}", *args))


def remote_refs(tag):
    lines = output("git", "ls-remote", f"https://github.com/{REPO}.git",
                   f"refs/heads/{BRANCH}", "refs/tags/*").splitlines()
    refs = {ref: oid for oid, ref in (line.split() for line in lines)}
    ref = f"refs/tags/{tag}"
    return refs, refs.get(ref + "^{}", refs.get(ref))


def remote(tag, sha):
    """Check exact refs, including peeled annotated tags, and include private drafts."""
    refs, target = remote_refs(tag)
    require(not target or target == sha, f"{tag} already points to another commit")
    pages = api("releases?per_page=100", "--paginate", "--slurp")
    releases = [item for page in pages for item in page]
    matches = [r for r in releases if r["tag_name"] == tag]
    require(len(matches) <= 1, "Ambiguous releases; inspect GitHub")
    release = matches[0] if matches else None
    if release:
        require(target, "Release without a matching remote tag")
        if not release["draft"]:
            print("Already published:", release["html_url"])
            raise SystemExit(0)
        require(release["target_commitish"] == sha and not release["prerelease"],
                "Unrelated draft; inspect GitHub")
    require(refs.get(f"refs/heads/{BRANCH}") == sha, f"Push HEAD to {BRANCH} first")
    known = {r["tag_name"] for r in releases} | {r[10:] for r in refs if r.startswith("refs/tags/")}
    for other in known:
        if re.fullmatch(VERSION, other):
            require(tuple(map(int, other[1:].split("."))) <= tuple(map(int, tag[1:].split("."))),
                    f"Newer version exists: {other}")
    return target, release


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def publish(tag, sha, artifact, notes):
    target, draft = remote(tag, sha)
    if not target:
        api("git/refs", "-f", f"ref=refs/tags/{tag}", "-f", f"sha={sha}")
        target, draft = remote(tag, sha)
        require(target == sha, "Tag creation could not be verified")

    name = artifact.name
    title = f"LithosAI Bar {tag[1:]}"
    prefix = f"{notes}\n\nSource: `{sha}`\n\nSHA-256 of `{name}`: "
    checksum = digest(artifact)
    if draft:
        body = draft["body"] or ""
        require(draft["name"] == title and body.startswith(prefix)
                and re.fullmatch(r"`[0-9a-f]{64}`", body[len(prefix):]),
                "Unrecognized draft; refusing to edit")
        if draft["assets"]:
            # Retain the first upload only if GitHub confirms its recorded digest.
            checksum = body[len(prefix) + 1:-1]
        elif body != prefix + f"`{checksum}`":
            draft = api(f"releases/{draft['id']}", "-X", "PATCH",
                        "-f", f"body={prefix}`{checksum}`")
    else:
        draft = api("releases", "-f", f"tag_name={tag}", "-f", f"target_commitish={sha}",
                    "-f", f"name={title}", "-f", f"body={prefix}`{checksum}`", "-F", "draft=true")

    sidecar = artifact.with_suffix(artifact.suffix + ".sha256")
    sidecar.write_text(f"{checksum}  {name}\n")
    expected = {name: "sha256:" + checksum, sidecar.name: "sha256:" + digest(sidecar)}

    def verified_assets(item):
        require(item["id"] == draft["id"] and item["tag_name"] == tag
                and item["body"] == prefix + f"`{checksum}`", "Release changed")
        present = set()
        for asset in item["assets"]:
            key = asset["name"]
            require(key in expected and asset["state"] == "uploaded"
                    and asset["digest"] == expected[key], f"Unexpected or incomplete asset: {key}")
            present.add(key)
        return present

    for path in (artifact, sidecar):
        current = api(f"releases/{draft['id']}")
        require(current["draft"] and current["target_commitish"] == sha, "Draft changed")
        if path.name not in verified_assets(current):
            require("sha256:" + digest(path) == expected[path.name], "Local asset changed")
            run("gh", "release", "upload", tag, path, "-R", f"github.com/{REPO}")

    target, current = remote(tag, sha)
    require(target == sha and current and verified_assets(current) == expected.keys(),
            "Tag or draft incomplete")
    api(f"releases/{draft['id']}", "-X", "PATCH", "-F", "draft=false")
    result = api(f"releases/{draft['id']}")
    require(not result["draft"] and verified_assets(result) == expected.keys(),
            "Publication could not be verified")
    require(remote_refs(tag)[1] == sha, "Published tag changed")
    print(result["html_url"])


def check_version(version):
    config = json.loads(Path("release.json").read_text())
    require(config["version"] == version and type(config["build"]) is int and config["build"] > 0,
            "Check release.json version and build")
    lines = Path("RELEASE_NOTES.md").read_text().strip().splitlines()
    notes = "\n".join(lines[1:]).strip()
    require(lines and lines[0] == f"# v{version}" and notes, "Update RELEASE_NOTES.md")
    return notes


def build(version, publish_release):
    run("swift", "test")
    build_number = str(json.loads(Path("release.json").read_text())["build"])
    env = dict(os.environ, APP_VERSION=version, APP_BUILD=build_number, NO_INSTALL="1")
    app = Path("build/LithosAI Bar.app")
    image = Path(f"LithosAI.Bar.{version}.dmg")
    if publish_release:
        require(env.get("NOTARY_PROFILE"), "Set NOTARY_PROFILE")
        env["SIGN_IDENTITY"] = "Developer ID Application: Apoorv Darshan (23RV7FYH36)"
    run("./build-dmg.sh", *([] if publish_release else ["--dry-run"]), env=env)
    Path(f"build/LithosAI Bar {version}.dmg").rename(image)
    if publish_release:
        run("codesign", "--verify", "--strict", image)
        run("xcrun", "stapler", "validate", image)
    plist = app / "Contents/Info.plist"
    for key, value in (("CFBundleShortVersionString", version), ("CFBundleVersion", build_number)):
        require(output("plutil", "-extract", key, "raw", plist) == value, f"Wrong {key}")
    run("hdiutil", "verify", image)
    arch = output("lipo", "-archs", app / "Contents/MacOS/LithosAIBar")
    return image, f"Developer ID signed and notarized macOS DMG ({arch}). Drag the app to Applications."


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("tag", help="vMAJOR.MINOR.PATCH")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    require(re.fullmatch(VERSION, args.tag, re.ASCII), "Expected vMAJOR.MINOR.PATCH")
    root = Path(__file__).resolve().parent
    os.chdir(root)
    require(not output("git", "status", "--porcelain", "--untracked-files=all"),
            "Commit or remove local changes first")
    sha = output("git", "rev-parse", "HEAD")
    version = args.tag[1:]
    check_version(version)
    if args.publish:
        require(output("git", "branch", "--show-current") == BRANCH, f"Use {BRANCH}")
        if output("git", "tag", "--list", args.tag):
            require(output("git", "rev-parse", f"refs/tags/{args.tag}^{{commit}}") == sha,
                    "Local tag points to another commit")
        remote(args.tag, sha)

    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        snapshot = work / "source.tar"
        run("git", "archive", "--output", snapshot, sha)
        run("tar", "-xf", snapshot, "-C", work)
        os.chdir(work)
        try:
            notes = check_version(version)
            artifact, install = build(version, args.publish)
            notes += "\n\n" + install
            require(artifact.stat().st_size > 0, "Empty artifact")
            print(sha, artifact.name, digest(artifact))
            if args.publish:
                publish(args.tag, sha, artifact, notes)
            else:
                print("Dry run complete; no tag, release or upload.")
        finally:
            os.chdir(root)


if __name__ == "__main__":
    main()
