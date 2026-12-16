import json

import pytest

from app import docker_full
from app.contracts.types import AppError


def test_full_docker_storage_requires_attested_separate_mounts(tmp_path, monkeypatch):
    data = tmp_path / "mounts"
    data.mkdir()
    manifest = tmp_path / "attestation"
    identifiers = {role: f"volume-{role}" for role in docker_full.ROLES}
    mount_ids = {}
    for index, role in enumerate(docker_full.ROLES):
        root = data / role
        root.mkdir(mode=0o700)
        (root / ".job-agent-volume").write_text(f"{role}:{identifiers[role]}\n")
        mount_ids[str(root)] = str(index)
    manifest.write_text(json.dumps(identifiers))
    monkeypatch.setattr(docker_full, "ROOT", data)
    monkeypatch.setattr(docker_full, "ATTESTATION", manifest)
    monkeypatch.setattr(docker_full, "mounts", lambda: mount_ids)
    volumes = docker_full.storage()
    assert {role: volume.identity for role, volume in volumes.items()} == identifiers
    with pytest.raises(AppError, match="validation"):
        docker_full.primary_slot(volumes["primary"], "../escape")
    mount_ids[str(data / "checkpoint")] = "remounted"
    with pytest.raises(AppError, match="unavailable"):
        volumes["checkpoint"].check()
    (data / "recovery" / ".job-agent-volume").write_text("primary:volume-primary\n")
    with pytest.raises(AppError, match="unavailable"):
        docker_full.storage()
    manifest.write_text(json.dumps(dict.fromkeys(docker_full.ROLES, "same-volume")))
    with pytest.raises(AppError, match="unavailable"):
        docker_full.storage()
