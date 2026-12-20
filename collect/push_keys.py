"""Make the Web Push key pair once (VAPID). Run on this PC:  py collect/push_keys.py

- public key  -> app/vapid_public.txt (goes into the page; not secret)
- private key -> Windows Credential Manager "MorningMap/VAPIDPrivateKey" (never printed or saved to a file).
  key_window.py has a button that copies it for the GitHub secret VAPID_PRIVATE_KEY.
Running it again keeps the existing pair (a new pair would cut off phones that already subscribed).
"""
import base64, pathlib
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
import keystore

TARGET = "MorningMap/VAPIDPrivateKey"
PUB = pathlib.Path(__file__).resolve().parents[1] / "app" / "vapid_public.txt"
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()

if keystore.load(TARGET) and PUB.exists():
    print("keys already made; public key in", PUB)
else:
    k = ec.generate_private_key(ec.SECP256R1())
    keystore.save(b64(k.private_numbers().private_value.to_bytes(32, "big")), TARGET)
    PUB.write_text(b64(k.public_key().public_bytes(serialization.Encoding.X962,
                                                   serialization.PublicFormat.UncompressedPoint)) + "\n")
    print("made a new key pair; public key in", PUB)
