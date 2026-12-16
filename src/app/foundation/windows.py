"""Local-only Windows bindings. No provider probes or implicit provisioning."""
import ctypes
import hashlib
import json
import os
import re
import subprocess
from contextlib import closing
from datetime import UTC, datetime, timedelta
from multiprocessing.connection import Client, Listener
from pathlib import Path

from app.foundation.access import CredentialPurpose
from app.foundation.review_budget import AUTHORIZATION, EMPTY, LIMITS, Ledger, check, connect

PIPE = r"\\.\pipe\info5940-b6-20261214"
KEYS = {
    CredentialPurpose.ADZUNA_APP_ID: "ADZUNA_APP_ID",
    CredentialPurpose.ADZUNA_APP_KEY: "ADZUNA_API_KEY",
    CredentialPurpose.MODEL_KEY: "GEMINI_API_KEY",
}


class Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]


def dpapi(value: bytes, *, decrypt=False) -> bytes:
    check(os.name == "nt" and 0 < len(value) <= 16_777_216)
    buffer = ctypes.create_string_buffer(value)
    source, target = Blob(len(value), ctypes.addressof(buffer)), Blob()
    crypt = ctypes.windll.crypt32
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    try:
        check(fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)))
        return ctypes.string_at(target.data, target.size)
    finally:
        ctypes.memset(source.data, 0, source.size)
        if target.data:
            ctypes.memset(target.data, 0, target.size)
            ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(target.data))


def unseal(value):
    return dpapi(value, decrypt=True)


def private_root():
    root = Path(os.environ["LOCALAPPDATA"]) / "INFO5940-B6"
    check(root.is_absolute() and not root.drive.startswith("\\\\") and
          not root.resolve().is_relative_to(Path(__file__).resolve().parents[3]))
    # Never shell out with credential contents. Refuse links or wider grants.
    script = """
    $ErrorActionPreference='Stop'
    $dir=Join-Path $env:LOCALAPPDATA 'INFO5940-B6'
    $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User
    foreach($f in @((Get-Item -LiteralPath $dir)) + @(Get-ChildItem -LiteralPath $dir -Force)){
      if($f.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)){exit 1}
      # Use the built-in .NET ACL API even when a parent PowerShell 7 process
      # supplies a module path incompatible with Windows PowerShell 5.1.
      if($f.PSIsContainer){$acl=[IO.Directory]::GetAccessControl($f.FullName)}
      else{$acl=[IO.File]::GetAccessControl($f.FullName)}
      if($acl.GetOwner([Security.Principal.SecurityIdentifier]) -ne $sid){exit 1}
      $rules=$acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
      if(!$rules.Count){exit 1}
      foreach($rule in $rules){
        if($rule.IdentityReference -ne $sid -or $rule.AccessControlType -ne 'Allow'){exit 1}
      }
    }
    """
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", script],
                   capture_output=True, check=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
    return root


class Receiver:
    """Independent, operator-provisioned store. Only digests and redacted events cross the pipe."""

    def __init__(self, path):
        self.path = Path(path)

    def provision(self):
        self.path.touch(exist_ok=False)
        with closing(connect(self.path)) as db, db:
            db.execute("CREATE TABLE receipts (seq INTEGER PRIMARY KEY, digest TEXT, action TEXT, at TEXT)")

    def __call__(self, seq, head, change, *, allow_interrupt=False):
        with closing(connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT seq,digest FROM receipts ORDER BY seq DESC LIMIT 1").fetchone()
            check((row or (0, EMPTY)) == (seq, head))
            if change is not None:
                name, digest = change
                if name == "extend":
                    check(seq == 5)
                check(name in {"extend", "provision", "claim", "reserve", "succeeded", "failed", "publish", "decision"}
                      or allow_interrupt and name == "interrupt")
                check((name == "provision") == (seq == 0) and re.fullmatch("[a-f0-9]{64}", digest))
                db.execute("INSERT INTO receipts VALUES(?,?,?,?)",
                           (seq + 1, digest, name, datetime.now(UTC).isoformat()))


def serve_receipts(receiver, key):
    """Run under the independent collector account with a restricted pipe ACL."""
    check(len(key) == 32)
    with Listener(PIPE, family="AF_PIPE", authkey=key) as listener:
        while True:
            try:
                with listener.accept() as conn:
                    check(conn.poll(2))
                    seq, head, change = json.loads(conn.recv_bytes(512))
                    receiver(seq, head, change)
                    conn.send_bytes(b"ok")
            except Exception:
                # Invalid clients get no receipt. Never log their payload.
                continue


class WindowsAccess:
    """Offline operator evidence bound to one protected bundle and installation."""

    def __init__(self, root):
        self.root = root
        self.bundle = root / "providers.v1.dpapi"
        self.grant = root / "review-grant.dpapi"
        self.fingerprint = hashlib.sha256(self.bundle.read_bytes()).hexdigest()
        self.ledger = Ledger(root / "review.sqlite3", self.receipt, dpapi, unseal)

    def funding(self):
        """Local team confirmation only. This record cannot authorize transport."""
        record = json.loads(unseal((self.root / "review-adzuna.dpapi").read_bytes()))
        check(record["authorization"] == AUTHORIZATION and record["bundle"] == self.fingerprint)
        check(record["limits"] == LIMITS and record["adzuna_evaluation_rights"] is True)
        for field in ("adzuna_free_only", "gemini_billing_disabled",
                      "gemini_free_capacity", "manual_only"):
            check(record[field] is True)
        return record

    def evidence(self):
        grant = json.loads(unseal(self.grant.read_bytes()))
        check(grant["authorization"] == AUTHORIZATION and grant["bundle"] == self.fingerprint)
        check(hashlib.sha256(self.bundle.read_bytes()).hexdigest() == self.fingerprint)
        check(len(bytes.fromhex(grant["pipe_key"])) == 32)
        return grant

    def receipt(self, seq, head, change):
        key = bytes.fromhex(self.evidence()["pipe_key"])
        with Client(PIPE, family="AF_PIPE", authkey=key) as conn:
            conn.send_bytes(json.dumps([seq, head, change]).encode())
            check(conn.poll(2) and conn.recv_bytes(8) == b"ok")

    def authorize(self):
        # A credential or quota alone is never proof of free-only access.
        self.funding()
        grant = self.evidence()
        now = datetime.now(UTC)
        check(now < datetime.fromisoformat(grant["expires"]) <= now + timedelta(hours=24))
        check(grant["limits"] == LIMITS and grant["manual_only"] is True)
        for name in ("adzuna_free_only", "gemini_billing_disabled",
                     "gemini_free_capacity", "data_use", "trusted_tls", "independent_recovery",
                     "encrypted_storage", "protected_collector",
                     "adzuna_evaluation_rights", "gemini_input_clearance"):
            check(grant[name] is True)
        check(grant["model"] == "gemini-3.8-flash")
        check(grant["certificate"] == hashlib.sha256((self.root / "localhost.crt").read_bytes()).hexdigest())

    def credentials(self):
        self.authorize()
        values = json.loads(unseal(self.bundle.read_bytes()))
        # Existing bundles may include other services. Never pass those to the review.
        scoped = {purpose: values[name] for purpose, name in KEYS.items()}
        check(all(isinstance(v, str) and re.fullmatch(r"[!-~]{1,512}", v) for v in scoped.values()))
        return {purpose: value.encode("ascii") for purpose, value in scoped.items()}
