"""Authentication service with scrypt password hashing and HMAC-signed sessions."""
from __future__ import annotations

import base64
from dataclasses import asdict, dataclass, field
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import time

from .models import Catalog, INDIAN_STATES, User, normalize_state
from .simulation import _DEFAULT_PERSONAS

_USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1


def hash_password(password: str) -> str:
    """Hash a password with a per-user random salt using scrypt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash in constant time."""
    try:
        scheme, salt_hex, digest_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    candidate = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
    )
    return hmac.compare_digest(candidate, expected)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


@dataclass
class Account:
    """Registered shopper account record (kept separate from public catalog records)."""

    username: str
    user_id: str
    name: str
    password_hash: str
    budget: float
    region: str
    declared_category: str
    allowed_categories: list[str] = field(default_factory=list)
    decision_style: str = "balanced"
    exploration_willingness: float = 0.5

    def to_public_dict(self) -> dict:
        """Return safe non-secret account fields for API responses."""
        return {
            "username": self.username,
            "user_id": self.user_id,
            "name": self.name,
            "budget": self.budget,
            "region": self.region,
            "declared_category": self.declared_category,
            "allowed_categories": list(self.allowed_categories),
        }


class AuthService:
    """Manages shopper accounts, scrypt credentials, and HMAC-signed session tokens."""

    def __init__(
        self,
        catalog: Catalog,
        store_path: str | Path | None = None,
        secret_path: str | Path | None = None,
        ttl_seconds: int = 7 * 86400,
    ):
        self.store_path = Path(store_path) if store_path else None
        self.secret_path = Path(secret_path) if secret_path else None
        self.ttl_seconds = ttl_seconds
        self._secret = self._load_or_create_secret()
        self.accounts: dict[str, Account] = {}
        self.revoked_jtis: set[str] = set()
        self._load_accounts()
        self.ensure_demo_accounts(catalog)
        self.sync_accounts_to_catalog(catalog)

    def _load_or_create_secret(self) -> bytes:
        if self.secret_path and self.secret_path.exists():
            raw = self.secret_path.read_text(encoding="utf-8").strip()
            if len(raw) >= 32:
                return raw.encode("utf-8")
        key = secrets.token_hex(32)
        if self.secret_path:
            self.secret_path.parent.mkdir(parents=True, exist_ok=True)
            self.secret_path.write_text(key, encoding="utf-8")
        return key.encode("utf-8")

    def _load_accounts(self) -> None:
        if not self.store_path or not self.store_path.exists():
            return
        try:
            rows = json.loads(self.store_path.read_text(encoding="utf-8"))
        except Exception:
            return
        migrated = False
        seeded_states = {
            "u0": "Delhi",
            "u1": "Telangana",
            "u2": "Maharashtra",
            "u3": "Karnataka",
            "u4": "Gujarat",
            "u5": "Tamil Nadu",
        }
        for row in rows:
            acc = Account(**row)
            if acc.region not in INDIAN_STATES:
                if acc.user_id in seeded_states:
                    acc.region = seeded_states[acc.user_id]
                else:
                    try:
                        acc.region = normalize_state(acc.region)
                    except ValueError:
                        acc.region = "Telangana"
                migrated = True
            self.accounts[acc.username] = acc
        if migrated:
            self._save_accounts()

    def _save_accounts(self) -> None:
        if not self.store_path:
            return
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(acc) for acc in self.accounts.values()]
        self.store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @staticmethod
    def normalize_username(username: str) -> str:
        return username.strip().lower()

    def ensure_demo_accounts(self, catalog: Catalog, demo_password: str = "demo123") -> None:
        """Provision default demo accounts for seeded catalog shoppers if missing."""
        existing_uids = {acc.user_id for acc in self.accounts.values()}
        changed = False
        for uid, user in catalog.users.items():
            if uid in existing_uids:
                continue
            base = (user.name or uid).strip().lower()
            uname = re.sub(r"[^a-z0-9._-]+", "", base) or uid
            if uname in self.accounts:
                uname = uid
            self.accounts[uname] = Account(
                username=uname,
                user_id=uid,
                name=user.name or uid,
                password_hash=hash_password(demo_password),
                budget=user.budget,
                region=user.region,
                declared_category=user.declared_category,
                allowed_categories=list(user.allowed_categories),
                decision_style=user.decision_style,
                exploration_willingness=user.exploration_willingness,
            )
            changed = True
        if changed:
            self._save_accounts()

    def sync_accounts_to_catalog(self, catalog: Catalog) -> None:
        """Ensure every registered account has a corresponding User entry in Catalog."""
        for acc in self.accounts.values():
            if acc.user_id not in catalog.users:
                catalog.users[acc.user_id] = User(
                    id=acc.user_id,
                    name=acc.name,
                    budget=acc.budget,
                    region=acc.region,
                    declared_category=acc.declared_category,
                    allowed_categories=list(acc.allowed_categories),
                    decision_style=acc.decision_style,
                    exploration_willingness=acc.exploration_willingness,
                )

    def _next_user_id(self, catalog: Catalog) -> str:
        taken = set(catalog.users.keys()) | {acc.user_id for acc in self.accounts.values()}
        max_num = -1
        for uid in taken:
            if uid.startswith("u") and uid[1:].isdigit():
                max_num = max(max_num, int(uid[1:]))
        return f"u{max_num + 1}"

    def get_by_user_id(self, user_id: str) -> Account | None:
        for acc in self.accounts.values():
            if acc.user_id == user_id:
                return acc
        return None

    def register(
        self,
        catalog: Catalog,
        username: str,
        password: str,
        name: str,
        budget: float,
        region: str,
        declared_category: str,
        allowed_categories: list[str] | None = None,
    ) -> Account:
        """Create a new shopper account and add its User record to the active catalog."""
        uname = self.normalize_username(username)
        if not _USERNAME_RE.match(uname):
            raise ValueError("Username must be 3-32 characters (letters, numbers, ., _, -)")
        if uname in self.accounts:
            raise FileExistsError("An account with that username already exists")
        if len(password) < 6 or len(password) > 128:
            raise ValueError("Password must be 6-128 characters")
        display_name = name.strip()[:60]
        if not display_name:
            raise ValueError("Display name is required")
        canonical_state = normalize_state(region)
        if declared_category not in catalog.categories:
            raise ValueError(f"Unknown category '{declared_category}'")
        allowed = list(allowed_categories or [])
        if any(cat not in catalog.categories for cat in allowed):
            raise ValueError("Allowed categories contain an unknown category")

        uid = self._next_user_id(catalog)
        idx = len(catalog.users)
        style, willingness = _DEFAULT_PERSONAS[idx % len(_DEFAULT_PERSONAS)]

        account = Account(
            username=uname,
            user_id=uid,
            name=display_name,
            password_hash=hash_password(password),
            budget=float(budget),
            region=canonical_state,
            declared_category=declared_category,
            allowed_categories=allowed,
            decision_style=style,
            exploration_willingness=willingness,
        )
        self.accounts[uname] = account
        catalog.users[uid] = User(
            id=uid,
            name=display_name,
            budget=float(budget),
            region=canonical_state,
            declared_category=declared_category,
            allowed_categories=allowed,
            decision_style=style,
            exploration_willingness=willingness,
        )
        self._save_accounts()
        return account

    def update_account_profile(self, user: User) -> None:
        """Persist preference updates (budget, region, categories) for an account."""
        acc = self.get_by_user_id(user.id)
        if not acc:
            return
        acc.budget = user.budget
        acc.region = user.region
        acc.declared_category = user.declared_category
        acc.allowed_categories = list(user.allowed_categories)
        self._save_accounts()

    def change_password(self, account: Account, current_password: str, new_password: str) -> None:
        """Replace an account password after verifying the current one."""
        if not verify_password(current_password, account.password_hash):
            raise PermissionError("Current password is incorrect")
        if len(new_password) < 6 or len(new_password) > 128:
            raise ValueError("New password must be 6-128 characters")
        if new_password == current_password:
            raise ValueError("New password must be different from the current one")
        account.password_hash = hash_password(new_password)
        self._save_accounts()

    def authenticate(self, username: str, password: str) -> Account | None:
        """Verify username and password, returning the Account or None."""
        uname = self.normalize_username(username)
        account = self.accounts.get(uname)
        if not account:
            # Perform dummy hash work so timing stays roughly constant on unknown usernames.
            verify_password(password, hash_password("timing-padding"))
            return None
        if not verify_password(password, account.password_hash):
            return None
        return account

    def issue_token(self, account: Account) -> str:
        """Issue an HMAC-SHA256 signed session token for an authenticated account."""
        payload = {
            "uid": account.user_id,
            "username": account.username,
            "jti": secrets.token_urlsafe(12),
            "exp": int(time.time()) + self.ttl_seconds,
        }
        body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        sig = _b64url_encode(hmac.new(self._secret, body.encode("ascii"), hashlib.sha256).digest())
        return f"{body}.{sig}"

    def verify_token(self, token: str) -> Account | None:
        """Validate token signature, expiry, revocation status, and backing account."""
        if not token or "." not in token:
            return None
        try:
            body, sig = token.split(".", 1)
            expected_sig = _b64url_encode(
                hmac.new(self._secret, body.encode("ascii"), hashlib.sha256).digest()
            )
            if not hmac.compare_digest(sig, expected_sig):
                return None
            payload = json.loads(_b64url_decode(body).decode("utf-8"))
        except Exception:
            return None

        jti = payload.get("jti", "")
        if not jti or jti in self.revoked_jtis:
            return None
        if int(payload.get("exp", 0)) <= int(time.time()):
            return None
        account = self.accounts.get(payload.get("username", ""))
        if not account or account.user_id != payload.get("uid"):
            return None
        return account

    def revoke_token(self, token: str) -> None:
        """Revoke an existing signed session token."""
        if not token or "." not in token:
            return
        try:
            body, _ = token.split(".", 1)
            payload = json.loads(_b64url_decode(body).decode("utf-8"))
            jti = payload.get("jti")
            if jti:
                self.revoked_jtis.add(jti)
        except Exception:
            return

    def demo_directory(self, catalog: Catalog) -> list[dict]:
        """Return safe non-secret demo login identifiers for seeded accounts."""
        out = []
        for uid in sorted(catalog.users.keys()):
            acc = self.get_by_user_id(uid)
            if acc and uid in {"u0", "u1", "u2", "u3", "u4", "u5"}:
                out.append({"username": acc.username, "name": acc.name, "user_id": uid})
        return out
