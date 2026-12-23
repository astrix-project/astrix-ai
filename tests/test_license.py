import base64
import json
import os
import tempfile
import unittest
from unittest import mock

from astrix.core import license_manager as lm
from astrix.core.license_manager import AstrixLicenseManager

OLD_COMPROMISED_KEY = "3a3dbe468eb09d41c4f7bb1a71a660dd8e99a457e8803e51ac07b1b8c464c20c"

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    HAVE_CRYPTOGRAPHY = True
except ImportError:  # pragma: no cover - optional dependency
    HAVE_CRYPTOGRAPHY = False


def _keypair():
    priv = ed25519.Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    ).hex()
    return priv, pub_hex


class TestLicenseGate(unittest.TestCase):

    def test_features_are_open_while_license_is_not_enforced(self):
        with mock.patch.object(lm, "LICENSE_ENFORCED", False), \
                mock.patch.object(AstrixLicenseManager, "get_active_license", return_value=None):
            self.assertTrue(AstrixLicenseManager.has_pro_access())
            self.assertTrue(AstrixLicenseManager.has_team_access())
            self.assertTrue(AstrixLicenseManager.has_enterprise_access())

    def test_enforced_without_license_is_community(self):
        with mock.patch.object(lm, "LICENSE_ENFORCED", True), \
                mock.patch.object(AstrixLicenseManager, "get_active_license", return_value=None):
            self.assertEqual(AstrixLicenseManager.get_tier(), "COMMUNITY")
            self.assertFalse(AstrixLicenseManager.has_pro_access())
            self.assertFalse(AstrixLicenseManager.has_team_access())

    def test_compromised_key_is_no_longer_trusted(self):
        self.assertNotEqual(lm.ED25519_PUBLIC_KEY_HEX, OLD_COMPROMISED_KEY)
        self.assertRegex(lm.ED25519_PUBLIC_KEY_HEX, r"^[0-9a-f]{64}$")

    def test_embedded_pem_matches_hex(self):
        der = base64.b64decode("".join(
            line for line in lm.ED25519_PUBLIC_KEY_PEM.splitlines() if not line.startswith("-----")
        ))
        self.assertEqual(der[-32:].hex(), lm.ED25519_PUBLIC_KEY_HEX)


@unittest.skipUnless(HAVE_CRYPTOGRAPHY, "cryptography not installed")
class TestSignatureVerification(unittest.TestCase):

    def test_valid_signature_accepted_by_both_backends(self):
        priv, pub_hex = _keypair()
        msg = AstrixLicenseManager.get_canonical_payload("ASTRIX-PRO-20991231-AAAA-BBBB", "PRO", "2099-12-31")
        sig = base64.b64encode(priv.sign(msg.encode("utf-8"))).decode()
        self.assertTrue(lm.verify_ed25519_signature(pub_hex, msg, sig))
        self.assertTrue(lm._verify_ed25519_pure_python(
            bytes.fromhex(pub_hex), msg.encode("utf-8"), base64.b64decode(sig)
        ))

    def test_signature_from_another_key_rejected(self):
        priv, _ = _keypair()
        msg = AstrixLicenseManager.get_canonical_payload("ASTRIX-PRO-20991231-AAAA-BBBB", "PRO", "2099-12-31")
        sig = base64.b64encode(priv.sign(msg.encode("utf-8"))).decode()
        self.assertFalse(lm.verify_ed25519_signature(lm.ED25519_PUBLIC_KEY_HEX, msg, sig))

    def test_forged_local_license_file_is_ignored(self):
        priv, _ = _keypair()
        key, tier, exp = "ASTRIX-PRO-20991231-AAAA-BBBB", "PRO", "2099-12-31"
        sig = base64.b64encode(priv.sign(AstrixLicenseManager.get_canonical_payload(key, tier, exp).encode())).decode()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "license.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"license_key": key, "tier": tier, "expires_at": exp, "signature": sig}, f)
            with mock.patch.object(lm, "DEFAULT_LICENSE_FILE", path), \
                    mock.patch.object(lm, "LICENSE_ENFORCED", True):
                self.assertIsNone(AstrixLicenseManager.get_active_license())
                self.assertFalse(AstrixLicenseManager.has_pro_access())


if __name__ == "__main__":
    unittest.main()
