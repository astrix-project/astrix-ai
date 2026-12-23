"""
Astrix AI - Cryptographic License Manager (Python SDK & CLI)

Implements asymmetric Ed25519 (RFC 8032) digital signature verification.
The private signing key resides strictly on the Astrix production server;
the public key is embedded in this client SDK for deterministic, unforgeable
offline and online verification.
"""

import base64
import hashlib
import json
import os
import urllib.request
import urllib.error
from datetime import datetime
from typing import Dict, Any, Optional

from astrix import __version__

DEFAULT_LICENSE_FILE = os.path.expanduser("~/.astrix/license.json")

# While sales are closed every feature is available without a license. Set to
# True (and ship a release) to make the tier checks below enforce licenses again.
LICENSE_ENFORCED = False

# Astrix license signing public key (rotated 2026-12; the previous key
# 3a3dbe46... is compromised and no longer trusted).
ED25519_PUBLIC_KEY_HEX = "db273f9db403445919322696efea941e8aff9ec225c6582f58180db33921c26b"
ED25519_PUBLIC_KEY_PEM = (
    "-----BEGIN PUBLIC KEY-----\n"
    "MCowBQYDK2VwAyEA2yc/nbQDRFkZMiaW7+qUHor/nsIlxlgvWBgNszkhwms=\n"
    "-----END PUBLIC KEY-----"
)

# Curve25519 parameters for RFC 8032 pure-python fallback
_P = 2**255 - 19
_L = 2**252 + 27742317777372353535851937790883648493


def _inv(x: int) -> int:
    return pow(x, _P - 2, _P)


_D = -121665 * _inv(121666) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * _inv(_D * y * y + 1)
    x = pow(xx, (_P + 3) // 8, _P)
    if (x * x - xx) % _P != 0:
        x = (x * _I) % _P
    if x % 2 != 0:
        x = _P - x
    return x


_BY = 4 * _inv(5) % _P
_BX = _xrecover(_BY)
_B = [_BX % _P, _BY % _P]


def _edwards(P, Q):
    x1, y1 = P[0], P[1]
    x2, y2 = Q[0], Q[1]
    x3 = (x1 * y2 + x2 * y1) * _inv(1 + _D * x1 * x2 * y1 * y2)
    y3 = (y1 * y2 + x1 * x2) * _inv(1 - _D * x1 * x2 * y1 * y2)
    return [x3 % _P, y3 % _P]


def _scalarmult(P, e: int):
    if e == 0:
        return [0, 1]
    Q = _scalarmult(P, e // 2)
    Q = _edwards(Q, Q)
    if e & 1:
        Q = _edwards(Q, P)
    return Q


def _verify_ed25519_pure_python(public_key_bytes: bytes, message_bytes: bytes, signature_bytes: bytes) -> bool:
    """
    Pure Python RFC 8032 Ed25519 verification without any external C dependencies.
    """
    if len(signature_bytes) != 64 or len(public_key_bytes) != 32:
        return False
    try:
        Rraw = signature_bytes[:32]
        Sraw = signature_bytes[32:]
        S = int.from_bytes(Sraw, "little")
        if S >= _L:
            return False

        y = int.from_bytes(public_key_bytes, "little") & ((1 << 255) - 1)
        x = _xrecover(y)
        if (x & 1) != ((int.from_bytes(public_key_bytes, "little") >> 255) & 1):
            x = _P - x
        A = [x, y]

        y_r = int.from_bytes(Rraw, "little") & ((1 << 255) - 1)
        x_r = _xrecover(y_r)
        if (x_r & 1) != ((int.from_bytes(Rraw, "little") >> 255) & 1):
            x_r = _P - x_r
        R = [x_r, y_r]

        h = int.from_bytes(hashlib.sha512(Rraw + public_key_bytes + message_bytes).digest(), "little") % _L

        SB = _scalarmult(_B, S)
        hA = _scalarmult(A, h)
        RhA = _edwards(R, hA)
        return SB[0] == RhA[0] and SB[1] == RhA[1]
    except Exception:
        return False


def verify_ed25519_signature(public_key_hex: str, message: str, signature_b64: str) -> bool:
    """
    Verifies an Ed25519 signature. Uses cryptography library if available,
    falling back to RFC 8032 pure-python math.
    """
    if not public_key_hex or not message or not signature_b64:
        return False

    try:
        pub_bytes = bytes.fromhex(public_key_hex)
        sig_bytes = base64.b64decode(signature_b64)
        msg_bytes = message.encode("utf-8")
    except Exception:
        return False

    # 1. Try standard cryptography module (fast C OpenSSL)
    try:
        from cryptography.hazmat.primitives.asymmetric import ed25519
        pk = ed25519.Ed25519PublicKey.from_public_bytes(pub_bytes)
        pk.verify(sig_bytes, msg_bytes)
        return True
    except ImportError:
        pass
    except Exception:
        return False

    # 2. Pure Python RFC 8032 fallback (zero dependencies)
    return _verify_ed25519_pure_python(pub_bytes, msg_bytes, sig_bytes)


class AstrixLicenseManager:
    """
    Manages cryptographic license activation and asymmetric Ed25519 verification for Astrix Code.
    """

    @classmethod
    def get_canonical_payload(cls, key: str, tier: str, expires_at: str) -> str:
        """
        Builds the canonical string signed by the Astrix server private key:
        ASTRIX:<LICENSE_KEY>:<TIER>:<EXPIRES_AT_YYYY-MM-DD>
        """
        exp_date_only = expires_at.strip()[:10]
        return f"ASTRIX:{key.strip().upper()}:{tier.strip().upper()}:{exp_date_only}"

    @classmethod
    def verify_offline(cls, key: str, license_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Validates the license key mathematically and cryptographically without requiring network access.
        Enforces Ed25519 digital signature validation against Astrix official public key.
        """
        key = key.strip().upper()
        parts = key.split("-")

        if len(parts) != 5 or parts[0] != "ASTRIX":
            return {
                "valid": False,
                "message": "Invalid license key format. Expected: ASTRIX-[TIER]-[EXPDATE]-[RAND]-[CHKSUM]"
            }

        prefix, tier, exp_date_str, nonce, checksum = parts

        if len(exp_date_str) != 8 or not exp_date_str.isdigit():
            return {
                "valid": False,
                "message": "Invalid expiration date format."
            }

        try:
            year = int(exp_date_str[0:4])
            month = int(exp_date_str[4:6])
            day = int(exp_date_str[6:8])
            expiry_date = datetime(year, month, day, 23, 59, 59)
            expires_at_str = expiry_date.strftime("%Y-%m-%d")
        except ValueError:
            return {
                "valid": False,
                "message": "Corrupted date in license."
            }

        if datetime.utcnow() > expiry_date:
            return {
                "valid": False,
                "expired": True,
                "tier": tier,
                "expires_at": expires_at_str,
                "message": "License key has expired."
            }

        # If full license data is not supplied, look for active local lease
        if not license_data:
            active = cls.get_active_license()
            if active and active.get("license_key") == key:
                license_data = active

        # Asymmetric Ed25519 Signature Verification
        signature = ""
        if license_data:
            signature = license_data.get("signature") or license_data.get("server_token") or ""

        if not signature:
            return {
                "valid": False,
                "message": "License requires online activation token with Ed25519 digital signature. Run: astrix license activate <KEY>"
            }

        canonical_payload = cls.get_canonical_payload(key, tier, expires_at_str)
        is_signature_valid = verify_ed25519_signature(ED25519_PUBLIC_KEY_HEX, canonical_payload, signature)

        if not is_signature_valid:
            return {
                "valid": False,
                "message": "Ed25519 cryptographic signature mismatch. Forged, invalid, or tampered license token."
            }

        tier_features = {
            "ACADEMIC": ["Local AST Compiler", "VS Code Extension", "Inline Ghost Completions", "Academic Grant"],
            "PRO": ["Local AST Compiler", "VS Code Extension", "Inline Ghost Completions", "Time-Travel Undo", "Performance Auditor"],
            "TEAM": ["Everything in Pro", "Git PR Bot", "Team Secret Sentry", "Admin Telemetry", "25 Developer Seats"],
            "ENTERPRISE": ["Everything in Team", "NVIDIA TensorRT-LLM Acceleration", "Air-Gapped On-Premises", "Custom Schema Lock"]
        }

        return {
            "valid": True,
            "license_key": key,
            "tier": tier,
            "offline_verified": True,
            "ed25519_verified": True,
            "expires_at": expires_at_str,
            "features": tier_features.get(tier, ["Deterministic AST Engine"]),
            "message": "Asymmetric Ed25519 signature validated successfully."
        }

    @classmethod
    def verify_online(cls, key: str, base_url: str = "https://astrix.com.tr") -> Dict[str, Any]:
        """
        Validates license key against the official Astrix server API and fetches the Ed25519 server token.
        """
        url = f"{base_url}/api/v1/verify-license"
        req_data = json.dumps({"key": key}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=req_data,
            headers={"Content-Type": "application/json", "User-Agent": f"AstrixCLI/{__version__}"}
        )

        try:
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                # If server returns valid license, verify its Ed25519 signature before trusting it
                if data.get("valid"):
                    sig = data.get("signature") or data.get("server_token") or ""
                    tier = data.get("tier", "PRO")
                    exp = data.get("expires_at", "")
                    payload = cls.get_canonical_payload(key, tier, exp)
                    if not verify_ed25519_signature(ED25519_PUBLIC_KEY_HEX, payload, sig):
                        return {
                            "valid": False,
                            "message": "Server returned invalid cryptographic signature."
                        }
                return data
        except Exception:
            # Fallback to local verified lease if server is unreachable
            active = cls.get_active_license()
            if active and active.get("license_key") == key:
                return active
            return cls.verify_offline(key)

    @classmethod
    def activate(cls, key: str) -> Dict[str, Any]:
        """
        Activates and persists the license key and its cryptographic Ed25519 signature token locally.
        """
        result = cls.verify_online(key)
        if not result.get("valid"):
            return result

        sig = result.get("signature") or result.get("server_token", "")

        os.makedirs(os.path.dirname(DEFAULT_LICENSE_FILE), exist_ok=True)
        with open(DEFAULT_LICENSE_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "license_key": key,
                "tier": result.get("tier", "PRO"),
                "activated_at": datetime.utcnow().isoformat(),
                "expires_at": result.get("expires_at"),
                "features": result.get("features", []),
                "server_token": sig,
                "signature": sig
            }, f, indent=2)

        result["saved_to"] = DEFAULT_LICENSE_FILE
        return result

    @classmethod
    def get_active_license(cls) -> Optional[Dict[str, Any]]:
        """
        Reads and verifies active local license file.
        Requires valid asymmetric Ed25519 signature token to prevent unauthorized offline keygenning.
        """
        if not os.path.exists(DEFAULT_LICENSE_FILE):
            return None

        try:
            with open(DEFAULT_LICENSE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            key = data.get("license_key")
            sig = data.get("signature") or data.get("server_token")
            tier = data.get("tier")
            exp = data.get("expires_at")

            if not key or not sig or not tier or not exp:
                return None

            payload = cls.get_canonical_payload(key, tier, exp)
            if not verify_ed25519_signature(ED25519_PUBLIC_KEY_HEX, payload, sig):
                return None

            # Verify expiration
            try:
                exp_date = datetime.strptime(exp[:10], "%Y-%m-%d")
                if datetime.utcnow() > exp_date:
                    return None
            except Exception:
                return None

            return {
                **data,
                "valid": True,
                "ed25519_verified": True
            }
        except Exception:
            return None

    @classmethod
    def get_tier(cls) -> str:
        """
        Returns active tier name: 'COMMUNITY', 'PRO', 'TEAM', or 'ENTERPRISE'.
        """
        lic = cls.get_active_license()
        if lic and lic.get("valid"):
            return str(lic.get("tier", "COMMUNITY")).upper()
        return "COMMUNITY"

    @classmethod
    def has_pro_access(cls) -> bool:
        if not LICENSE_ENFORCED:
            return True
        return cls.get_tier() in ("ACADEMIC", "PRO", "TEAM", "ENTERPRISE")

    @classmethod
    def has_team_access(cls) -> bool:
        if not LICENSE_ENFORCED:
            return True
        return cls.get_tier() in ("TEAM", "ENTERPRISE")

    @classmethod
    def has_enterprise_access(cls) -> bool:
        if not LICENSE_ENFORCED:
            return True
        return cls.get_tier() == "ENTERPRISE"
