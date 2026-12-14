"""Synthetic-only B6 browser fixture. Run as a separate process, never from the product entry point."""

import asyncio
import json
import os
import re
import signal
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType


def windows_test_adapter():
    """Only for disposable tests on Windows. Never attest production storage."""
    if sys.platform != "win32":
        return
    sys.modules["fcntl"] = ModuleType("fcntl")
    # Only test discovery needs this constant. Collector tests are excluded on Windows.
    signal.SIGKILL = 9
    os.O_NOFOLLOW = 0
    from app.foundation import access, recovery

    def check(volume):
        if (not volume.root.is_dir() or volume.root.is_relative_to(volume.checkout)
                or not volume.identity or volume.attest(volume.root) != volume.identity):
            raise access.AppError(access.ErrorCode.UNAVAILABLE)

    access.PrivateVolume.check = check
    def sync(path):
        if not path.is_dir():
            with path.open("rb+") as file:
                os.fsync(file.fileno())

    recovery._sync = sync


class Replay:
    async def generate(self, instruction, data):
        payload = json.loads(data)
        if "sources" in payload:
            claims = []
            for i, source in enumerate(payload["sources"]):
                for line in dict.fromkeys(source.splitlines()):
                    text = line.strip().lstrip("-•* ").strip()
                    if text:
                        key = "graduation" if "graduat" in text.lower() else None
                        claims.append({"source": i, "excerpt": text, "fact_key": key})
            return json.dumps({"claims": claims}).encode()
        if "Choose a unique ordered subset" in instruction:
            return json.dumps({"claim_ids": list(reversed(payload["claims"]))}).encode()
        matches = []
        for key, claim in payload["claims"].items():
            for term in ("Python", "SQL", "Tableau", "research", "design"):
                pattern = r"\b" + term + r"\b"
                if all(re.search(pattern, s, re.I) for s in (claim, payload["details"][0])):
                    matches.append({"claim_id": key, "detail": 0, "shared_term": term})
                    break
        return json.dumps({"matches": matches, "gaps": [], "unknowns": ["work authorization"]}).encode()


def jobs():
    rows = []
    for i, (title, company, city, work, text, hours) in enumerate([
        ("Product Data Analyst", "Orbit Labs", "New York, NY", "hybrid",
         "Use Python and SQL to understand customer journeys. Partner with product teams to plan experiments and measure adoption.", 2),
        ("Growth Analyst", "Bloom Studio", "San Francisco, CA", "remote",
         "Explore user engagement with SQL and Tableau. Share weekly insights with our growth team.", 5),
        ("Business Intelligence Analyst", "Cascade", "Seattle, WA", "onsite",
         "Build Tableau reports and SQL models for operations teams.", 9),
        ("Junior Data Scientist", "Prism Health", "Boston, MA", "hybrid",
         "Use Python to explore healthcare data and validate research findings.", 26),
        ("Analytics Associate", "Northstar", "Chicago, IL", "unknown",
         "Maintain inventory reports using SQL and communicate trends to regional managers.", 80),
        ("Data Analyst Intern", "Tandem", "Austin, TX", "remote",
         "Collaborate with engineers to measure product usage using Python.", None),
        ("Accounting Assistant", "Example Finance", "Ithaca, NY", "unknown",
         "Accounting certification required.", None),
    ]):
        rows.append(dict(source_id=f"sample-{i}", title=title, employer=company, location=city,
                         work_arrangement=work, text=text, posted=(
                             (datetime.now(UTC) - timedelta(hours=hours)).isoformat() if hours else None)))
    return json.dumps(rows + [rows[0]]).encode()


async def seed(backend):
    from app.contracts.types import OperationId, ProfileId
    from app.profile.service import Review, Source

    owner = backend.principal
    profile = ProfileId("sample")
    resume = (b"- Built Python dashboards to track customer retention and product adoption.\n"
              b"- Wrote SQL queries to analyze purchasing patterns across 12,000 orders.\n"
              b"- Created Tableau reports for weekly operations reviews.")
    draft = await backend.profiles.propose_profile(
        owner, profile, (Source("text", resume),), preferences=(("Role", "Data analyst"), ("Location", "New York")),
    )
    backend.profiles.confirm_profile(owner, draft.id, tuple(Review(c.id, "accept") for c in draft.claims),
                                     expected_version=None, operation_id=OperationId("seed"))


def main():
    import uvicorn

    windows_test_adapter()
    from app.delivery.service import DeliveryService
    from app.main import create_app
    from app.model_gateway.client import ModelGateway
    from app.web.routes import Backend
    from test_foundation_restart import foundation, principal

    with TemporaryDirectory(prefix="u01-synthetic-") as temp:
        root = Path(temp)
        cert, key = root / "test.crt", root / "test.key"
        config = root / "test.cnf"
        config.write_text("[req]\ndistinguished_name=dn\n[dn]\n", encoding="ascii")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-config", str(config), "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
        store, *_ = foundation.__wrapped__(root)
        backend = Backend(store, ModelGateway(Replay()), DeliveryService(store), principal.__wrapped__(),
                          fixture=jobs(), model_mode="synthetic")
        asyncio.run(seed(backend))
        port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
        origin = f"https://127.0.0.1:{port}"
        app = create_app(backend, origin=origin)
        app.state.synthetic_preview = True
        print("Synthetic data only. Local test certificate. No live model, sources or mail.", flush=True)
        print(origin, backend.sessions.issue_bootstrap(), flush=True)
        uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False, access_log=False,
                    ssl_certfile=str(cert), ssl_keyfile=str(key))


if __name__ == "__main__":
    main()
