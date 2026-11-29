"""Cloudflare R2 is S3-compatible; here the S3 API is faked with moto, so this proves our code speaks S3 correctly
(moto only intercepts AWS hostnames, so the endpoint is overridden here; this does not show your real R2 credentials work - docs/SETUP_R2.md has a live check)."""
import io
import types

import boto3
import requests
from moto import mock_aws

from app.storage.r2 import R2Storage


def _settings():
    return types.SimpleNamespace(r2_endpoint_url="https://s3.amazonaws.com", r2_account_id="acct", r2_access_key_id="k",
                                 r2_secret_access_key="s", r2_bucket="videos")


@mock_aws
def test_r2_roundtrip(tmp_path):
    st = R2Storage(_settings())
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="videos")
    st.save("u1/videos/a.mp4", io.BytesIO(b"hello video"), "video/mp4")
    assert st.exists("u1/videos/a.mp4") and not st.exists("nope")
    dest = tmp_path / "out"
    st.download_to_path("u1/videos/a.mp4", dest)
    assert dest.read_bytes() == b"hello video"
    url = st.presigned_url("u1/videos/a.mp4", 60)
    assert "X-Amz-Signature" in url and st.local_path("x") is None
    assert requests.get(url).content == b"hello video"
    st.delete("u1/videos/a.mp4")
    assert not st.exists("u1/videos/a.mp4")


def test_local_storage_blocks_path_traversal(tmp_path):
    import pytest
    from app.storage.local import LocalStorage
    st = LocalStorage(str(tmp_path))
    with pytest.raises(ValueError):
        st.save("../evil.txt", io.BytesIO(b"x"), "text/plain")
