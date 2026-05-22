from fastapi import APIRouter
from jwcrypto import jwk
import os
import base64

router = APIRouter()

PUBLIC_KEY = base64.b64decode(os.getenv("JWT_PUBLIC_KEY"))

key = jwk.JWK.from_pem(PUBLIC_KEY)

key_dict = key.export_public(as_dict=True)

key_dict["kid"] = "main-key"
key_dict["alg"] = "RS256"
key_dict["use"] = "sig"


@router.get("/.well-known/jwks.json")
async def jwks():
    return {"keys": [key_dict]}
