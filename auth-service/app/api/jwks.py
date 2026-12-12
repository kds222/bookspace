import base64
import os

from fastapi import APIRouter
from jwcrypto import jwk

router = APIRouter(tags=["JWKS"])

PUBLIC_KEY = base64.b64decode(os.environ["JWT_PUBLIC_KEY"])

key = jwk.JWK.from_pem(PUBLIC_KEY)
key_dict = key.export_public(as_dict=True)

key_dict["kid"] = "main-key"
key_dict["alg"] = "RS256"
key_dict["use"] = "sig"


@router.get("/auth/jwks")
async def jwks():
    return {"keys": [key_dict]}
