"""Temporary test substitute for Windows sessions without a DPAPI profile."""

import base64
import os


def use_test_dpapi_if_requested():
    if os.environ.get("ISOM_TEST_NO_DPAPI") != "1":
        return
    from core import credential_store

    def test_dpapi(data, decrypt=False):
        return base64.b64decode(data, validate=True) if decrypt else base64.b64encode(data)

    credential_store.dpapi = test_dpapi
