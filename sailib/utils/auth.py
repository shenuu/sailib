import os
import re
import jwt
import json
import requests
from fastapi import Request

import logging
logger = logging.getLogger(os.getenv("APP_NAME"))

def _load_pem_key(uri: str) -> list:
    _res = requests.get(uri)
    if _res.status_code==200:
        return [{
            "pem": _res.text,
        }]
    return []

def _jwk_to_pem(jwk: dict):
    from jwt.algorithms import RSAAlgorithm, ECAlgorithm
    """
    Build a public key object from a JWK. Supports RSA and EC.
    """
    kty = jwk.get("kty")
    if kty == "RSA":
        return RSAAlgorithm.from_jwk(json.dumps(jwk))
    if kty == "EC":
        return ECAlgorithm.from_jwk(json.dumps(jwk))

def _load_jwk_keys(uri: str) -> list:
    _res = requests.get(uri)
    _keys = []
    if _res.status_code == 200:
        _jwks = _res.json()
        for jwk in _jwks.get("keys", []):
            _keys.append({
                "kid": jwk["kid"],
                "pem": _jwk_to_pem(jwk),
            })
    return _keys

from pydantic import BaseModel, HttpUrl
from typing import Optional, List

class OAuth2Certifier(BaseModel):
    type: str  # e.g. "pem", "jwk"
    uri: HttpUrl
    iss: Optional[str] = None
    aud: Optional[str] = None

class CertAgency():
    keys = {}
    def __init__(self, certs: list[OAuth2Certifier]):
        self.certs = certs
        self._load_keys()

    def _load_keys(self):
        for cert in self.certs:
            _keys = []
            if cert.type == "pem":
                _keys = _load_pem_key(cert.uri)
            elif cert.type == "jwk":
                _keys = _load_jwk_keys(cert.uri)

            for _key in _keys:
                _kid = _key.get("kid", None) or cert.iss or "default"
                _key.update({"iss": cert.iss, "aud": cert.aud})
                CertAgency.keys.update({_kid: _key})

    @classmethod
    def get_key(cls, token: str):
        """
        find the key of token, kid from header first, then iss in payload
        """
        try:
            _header = jwt.get_unverified_header(token)
            _kid = _header.get("kid", None)
            _alg = _header.get("alg", None)
            if not _kid:
                _payload = jwt.decode(token, options={"verify_signature": False})
                _kid = _payload.get("iss", "default")

            _key = cls.keys.get(_kid, None)
            if _key:
                return {"alg":_alg, **_key}
        except Exception as e:
            logger.info(f"CertAgency.get_key error: {e}")
        return None


def _get_token(request: Request) -> str:
    _token = request.headers.get("Authorization", None)
    try:
        _token = re.sub(r"^Bearer\s+", "", _token, flags=re.IGNORECASE)
        return _token.strip()
    except Exception as e:
        logger.debug(f"Request authorization error: {e}")
    return None

def _decode_token(token: str, cert, verify: bool = True):
    _vkv = {}
    _options = {"verify_signature": verify, "verify_exp": verify, "require": ["exp"]}
    if cert.get("aud", None):
        _options.update({"verify_aud": verify})
        _options["require"].append("aud")
        _vkv.update({"audience": cert["aud"]})
    if cert.get("iss", None):
        _options.update({"verify_iss": verify})
        _options["require"].append("iss")
        _vkv.update({"issuer": cert["iss"]})
    _vkv.update({"options": _options})
    try:
        _token = jwt.decode(token, key=cert["pem"], algorithms=cert["alg"], **_vkv)
        return _token
    except Exception as e:
        logger.info(f"Decode token error: {e}")
    return None

def jwt_token(request: Request):
    _token = _get_token(request)
    if not _token:
        return None

    _key = CertAgency.get_key(_token)
    if not _key:
        return None

    _token = _decode_token(_token, _key)
    return _token