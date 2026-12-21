"""Generate disposable local Auth proof credentials without printing them."""

import json
import secrets
import time
from pathlib import Path
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from jwt.algorithms import ECAlgorithm


def main() -> None:
    destination = Path(".env.auth-proof")
    secret = secrets.token_hex(32)
    key = ECAlgorithm.to_jwk(ec.generate_private_key(ec.SECP256R1()), as_dict=True)
    key.update(kid=str(uuid4()), alg="ES256", key_ops=["sign", "verify"])
    now = int(time.time())
    anon = jwt.encode(
        {"role": "anon", "iss": "supabase", "iat": now, "exp": now + 86400},
        secret,
        algorithm="HS256",
    )
    values = {
        "ANI_TEST_PG_PASSWORD": secrets.token_hex(24),
        "ANI_AUTH_DB_PASSWORD": secrets.token_hex(24),
        "ANI_AUTH_JWT_SECRET": secret,
        "ANI_AUTH_JWKS": json.dumps([key], separators=(",", ":")),
        "ANI_AUTH_ANON_KEY": anon,
    }
    with destination.open("x", encoding="utf-8") as file:
        for name, value in values.items():
            file.write(f"{name}={value}\n")
    print("Created ignored local Auth proof configuration.")


if __name__ == "__main__":
    main()
