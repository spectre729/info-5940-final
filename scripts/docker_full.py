"""Launch the full Docker app using separately verified macOS encrypted volumes."""

import argparse
import json
import os
import re
import secrets
import subprocess
from pathlib import Path
from tomllib import load

from app.foundation.access import attest_macos_volume


def private_dir(path: Path):
    path.mkdir(mode=0o700, exist_ok=True)
    if path.resolve() != path or not path.is_dir() or path.stat().st_uid != os.getuid():
        raise ValueError("Docker state needs an owned private directory.")
    if path.stat().st_mode & 0o077:
        raise ValueError("Docker state directories must have mode 0700.")


def pin_file(path: Path, contents: str, *, reuse=False):
    try:
        with path.open("x") as file:
            file.write(contents)
            file.flush()
            os.fsync(file.fileno())
    except FileExistsError:
        if path.is_symlink() or not path.is_file() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
            raise ValueError("A Docker storage or credential file is unsafe.") from None
        if not reuse and path.read_text() != contents:
            raise ValueError("Docker storage identity changed. Check the host mounts.") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, default=Path("config/settings.toml"))
    parser.add_argument("--env-file", type=Path, default=Path.home() / ".config/info-5940-job-agent/docker-demo/demo.env")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--model-provider", choices=("openai", "gemini"),
                        help="Model provider for live mode (default: openai).")
    parser.add_argument("--manual-scans", action="store_true")
    parser.add_argument("--smtp", action="store_true")
    parser.add_argument("--slot", default="active")
    parser.add_argument("compose", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if not args.compose:
            raise ValueError("Provide a Compose command such as up --build -d.")
        if args.model_provider and not args.live:
            raise ValueError("Model provider selection requires --live.")
        if not re.fullmatch(r"(?:active|restored(?:-[a-z0-9-]{1,32})?)", args.slot):
            raise ValueError("Select the active slot or a named restored slot.")
        with args.settings.open("rb") as file:
            config = load(file)
        if args.smtp and (not args.live or config.get("smtp", {}).get("enabled") is not True):
            raise ValueError("SMTP requires live mode and opt-in in the local settings.")
        env = os.environ.copy()
        identities, roots = {}, {}
        checkout = Path.cwd().resolve()
        for role in ("primary", "recovery", "checkpoint"):
            native = Path(config["local"][role + "_volume"]).resolve(strict=True)
            identity = attest_macos_volume(native)
            if identity is None or identity in identities.values() or native.is_relative_to(checkout):
                raise ValueError("Three separate, unlocked encrypted APFS volumes are required.")
            root = native.with_name(native.name + "-docker-full")
            if root.parent.stat().st_dev != native.stat().st_dev:
                raise ValueError("Docker directories must be siblings of the native directories on the same volumes.")
            identities[role], roots[role] = identity, root
        # Confirm it is a local daemon before arranging host file mounts.
        endpoint = env.get("DOCKER_HOST") or subprocess.check_output(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"], text=True).strip()
        if not endpoint.startswith("unix://"):
            raise ValueError("The encrypted host paths require a local Docker daemon.")
        for role, root in roots.items():
            private_dir(root)
            if attest_macos_volume(root) != identities[role]:
                raise ValueError("A Docker state directory is on the wrong volume.")
            pin_file(root / ".job-agent-volume", f"{role}:{identities[role]}\n")
            env[f"FULL_{role.upper()}"] = str(root)
        audit = roots["recovery"].with_name(roots["recovery"].name + "-audit")
        audit.mkdir(mode=0o700, exist_ok=True)
        if (audit.resolve() != audit or not audit.is_dir() or audit.stat().st_mode & 0o077
                or audit.stat().st_uid not in (os.getuid(), 10002)
                or attest_macos_volume(audit) != identities["recovery"]):
            raise ValueError("The collector directory must be private and on the verified recovery volume.")
        env["FULL_AUDIT"] = str(audit)
        state = args.env_file.resolve(strict=True).parent.parent / "docker-full"
        if state.is_relative_to(checkout):
            raise ValueError("Docker keys and attestation must be outside the checkout.")
        private_dir(state)
        key, attestation = state / "backup-key", state / "storage-attestation.json"
        if not key.exists() and any((root / filename).exists() for root, filename in (
            (roots["primary"], "active/app.sqlite3"), (roots["primary"], "restored/app.sqlite3"),
            (roots["recovery"], "deletions.sqlite3"), (roots["checkpoint"], "deletion-checkpoint.sqlite3"),
        )):
            raise ValueError("The backup integrity key is missing for the existing Docker store.")
        pin_file(key, secrets.token_hex(32) + "\n", reuse=True)
        pin_file(attestation, json.dumps(identities, sort_keys=True))
        env.update(FULL_UID=str(os.getuid()), FULL_GID=str(os.getgid()), FULL_ATTESTATION=str(attestation),
                   FULL_BACKUP_KEY=str(key), FULL_PRIMARY_SLOT=args.slot,
                   FULL_MANUAL_SCANS="1" if args.manual_scans else "0")
        compose = ["docker", "compose", "--env-file", str(args.env_file), "-f", "docker/full/compose.yaml"]
        if args.live:
            compose += ["-f", "docker/full/live.yaml",
                        "-f", f"docker/full/{args.model_provider or 'openai'}.yaml"]
        if args.smtp:
            smtp = config["smtp"]
            env["FULL_SMTP_CONFIG"] = json.dumps({key: smtp[key] for key in (
                "enabled", "host", "port", "sender", "username",
            ) if key in smtp})
            compose += ["-f", "docker/full/smtp.yaml"]
        return subprocess.run(compose + args.compose, env=env).returncode
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Full Docker launcher: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
