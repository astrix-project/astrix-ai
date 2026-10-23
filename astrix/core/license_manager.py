"""
Astrix AI - Cryptographic License Manager (Python SDK & CLI)

Supports deterministic offline verification via HMAC-SHA256 and online verification
against astrix.com.tr /api/v1/verify-license.
"""

import hmac
import hashlib
import json
import os
import urllib.request
import urllib.error
from datetime import datetime
from typing import Dict, Any, Optional

SECRET_SALT = b"ASTRIX_NVIDIA_INCEPTION_SECURE_HMAC_SALT_2026"
DEFAULT_LICENSE_FILE = os.path.expanduser("~/.astrix/license.json")


class AstrixLicenseManager:
    """
    Manages cryptographic license activation and verification for Astrix Code.
    """

    @classmethod
    def verify_offline(cls, key: str) -> Dict[str, Any]:
        """
        Validates the license key mathematically without requiring network access.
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
                "expires_at": expiry_date.strftime("%Y-%m-%d"),
                "message": "License key has expired."
            }

        payload = f"{tier}:{exp_date_str}:{nonce}".encode("utf-8")
        expected_sig = hmac.new(SECRET_SALT, payload, hashlib.sha256).hexdigest().upper()
        expected_checksum = expected_sig[:4]

        if checksum != expected_checksum:
            return {
                "valid": False,
                "message": "Cryptographic signature mismatch. License key is invalid or tampered."
            }

        tier_features = {
            "PRO": ["Local AST Compiler", "VS Code Extension", "Inline Ghost Completions", "Time-Travel Undo", "Performance Auditor"],
            "TEAM": ["Everything in Pro", "Git PR Bot", "Team Secret Sentry", "Admin Telemetry", "5 Developer Seats"],
            "ENTERPRISE": ["Everything in Team", "NVIDIA TensorRT-LLM Acceleration", "Air-Gapped On-Premises", "Custom Schema Lock"]
        }

        return {
            "valid": True,
            "license_key": key,
            "tier": tier,
            "offline_verified": True,
            "expires_at": expiry_date.strftime("%Y-%m-%d"),
            "features": tier_features.get(tier, ["Deterministic AST Engine"]),
            "message": "Cryptographic signature validated successfully."
        }

    @classmethod
    def verify_online(cls, key: str, base_url: str = "https://astrix.com.tr") -> Dict[str, Any]:
        """
        Attempts online validation via Astrix API; falls back to offline verification.
        """
        url = f"{base_url}/api/v1/verify-license"
        req_data = json.dumps({"key": key}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=req_data,
            headers={"Content-Type": "application/json", "User-Agent": "AstrixCLI/1.1.0"}
        )

        try:
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data
        except Exception:
            # Fallback to local cryptographic verification if server unreachable or offline
            return cls.verify_offline(key)

    @classmethod
    def activate(cls, key: str) -> Dict[str, Any]:
        """
        Verifies and persists the license key locally.
        """
        result = cls.verify_online(key)
        if not result.get("valid"):
            return result

        os.makedirs(os.path.dirname(DEFAULT_LICENSE_FILE), exist_ok=True)
        with open(DEFAULT_LICENSE_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "license_key": key,
                "tier": result.get("tier", "PRO"),
                "activated_at": datetime.utcnow().isoformat(),
                "expires_at": result.get("expires_at"),
                "features": result.get("features", [])
            }, f, indent=2)

        result["saved_to"] = DEFAULT_LICENSE_FILE
        return result

    @classmethod
    def get_active_license(cls) -> Optional[Dict[str, Any]]:
        """
        Reads and verifies active local license.
        """
        if not os.path.exists(DEFAULT_LICENSE_FILE):
            return None

        try:
            with open(DEFAULT_LICENSE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            key = data.get("license_key")
            if not key:
                return None
            check = cls.verify_offline(key)
            if check.get("valid"):
                return {**data, **check}
            return None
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
        return cls.get_tier() in ("PRO", "TEAM", "ENTERPRISE")

    @classmethod
    def has_team_access(cls) -> bool:
        return cls.get_tier() in ("TEAM", "ENTERPRISE")

    @classmethod
    def has_enterprise_access(cls) -> bool:
        return cls.get_tier() == "ENTERPRISE"

