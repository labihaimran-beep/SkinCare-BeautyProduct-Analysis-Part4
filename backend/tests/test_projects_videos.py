import io

from PIL import Image
from .conftest import png_bytes, signup, upload_video


def make_project(client, h, **kw):
    r = client.post("/api/projects", headers=h, json={"name": "Glow Serum", "title": "Glow Serum demo",
                                                        "tags": ["skincare", "#serum", "Serum"], **kw})
    assert r.status_code == 201, r.text
    return r.json()


def test_project_crud_and_tag_normalisation(client, auth):
    p = make_project(client, auth)
    assert p["tags"] == ["skincare", "serum"]
    r = client.patch(f"/api/projects/{p['id']}", headers=auth, json={"brand": "Acme"})
    assert r.json()["brand"] == "Acme" and r.json()["name"] == "Glow Serum"
    assert len(client.get("/api/projects", headers=auth).json()) == 1
    assert client.delete(f"/api/projects/{p['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/projects/{p['id']}", headers=auth).status_code == 404


def test_rejects_angle_brackets_in_title(client, auth):
    r = client.post("/api/projects", headers=auth, json={"name": "x", "title": "bad <b>"})
    assert r.status_code == 422


def test_multi_image_upload_angles_and_limits(client, auth):
    p = make_project(client, auth)
    files = [("files", (f"{i}.png", png_bytes(), "image/png")) for i in range(3)]
    r = client.post(f"/api/projects/{p['id']}/images", headers=auth, files=files, data={"angle": "front"})
    assert r.status_code == 201 and len(r.json()) == 3 and r.json()[0]["angle"] == "front"
    img = r.json()[0]
    assert client.get(img["url"]).status_code == 200  # signed local link works without auth header
    assert client.patch(f"/api/projects/{p['id']}/images/{img['id']}", headers=auth, json={"angle": "back"}).json()["angle"] == "back"
    bad = client.post(f"/api/projects/{p['id']}/images", headers=auth,
                      files=[("files", ("a.txt", b"hello", "text/plain"))])
    assert bad.status_code == 415
    assert client.delete(f"/api/projects/{p['id']}/images/{img['id']}", headers=auth).status_code == 204
    assert len(client.get(f"/api/projects/{p['id']}", headers=auth).json()["images"]) == 2


def test_users_cannot_see_each_others_data(client, auth):
    p = make_project(client, auth)
    other = signup(client, "b@example.com", "Bob")
    assert client.get(f"/api/projects/{p['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/projects/{p['id']}", headers=other).status_code == 404
    assert client.get("/api/projects", headers=other).json() == []
    v = upload_video(client, auth)
    assert client.get(f"/api/videos/{v['id']}", headers=other).status_code == 404
    assert client.patch(f"/api/videos/{v['id']}", headers=other, json={"title": "hax"}).status_code == 404
    assert client.get("/api/videos", headers=other).json() == []


def test_video_upload_playback_range_and_validation(client, auth):
    v = upload_video(client, auth, tags="a, b ,a", privacy="unlisted")
    assert v["tags"] == ["a", "b"] and v["privacy"] == "unlisted"
    r = client.get(v["playback_url"], headers={"Range": "bytes=0-9"})
    assert r.status_code == 206 and len(r.content) == 10  # seeking works
    bad = client.post("/api/videos", headers=auth, data={"title": "x"},
                      files={"file": ("a.pdf", b"%PDF", "application/pdf")})
    assert bad.status_code == 415
    empty = client.post("/api/videos", headers=auth, data={"title": "x"},
                        files={"file": ("a.mp4", b"", "video/mp4")})
    assert empty.status_code == 422
    assert client.post("/api/videos", headers=auth, data={"title": "<x>"},
                       files={"file": ("a.mp4", b"1234", "video/mp4")}).status_code == 422


def test_video_size_limit(client, auth, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "max_video_mb", 0)
    r = client.post("/api/videos", headers=auth, data={"title": "x"},
                    files={"file": ("a.mp4", b"1234", "video/mp4")})
    assert r.status_code == 413


def test_media_link_tampering_rejected(client, auth):
    v = upload_video(client, auth)
    assert client.get(v["playback_url"] + "x").status_code == 403


def test_thumbnail_is_converted_to_1280x720_jpeg(client, auth):
    v = upload_video(client, auth)
    r = client.post(f"/api/videos/{v['id']}/thumbnail", headers=auth,
                    files={"file": ("sq.png", png_bytes((600, 600)), "image/png")})
    assert r.status_code == 200 and r.json()["thumbnail_url"]
    img = Image.open(io.BytesIO(client.get(r.json()["thumbnail_url"]).content))
    assert img.format == "JPEG" and img.size == (1280, 720)
    p = make_project(client, auth)
    pi = client.post(f"/api/projects/{p['id']}/images", headers=auth,
                     files=[("files", ("a.png", png_bytes(), "image/png"))]).json()[0]
    r2 = client.post(f"/api/videos/{v['id']}/thumbnail/from-image/{pi['id']}", headers=auth)
    assert r2.status_code == 200
    assert client.delete(f"/api/videos/{v['id']}/thumbnail", headers=auth).json()["thumbnail_url"] is None


def test_assign_video_to_project_and_delete_project_keeps_video(client, auth):
    p = make_project(client, auth)
    v = upload_video(client, auth, project_id=p["id"])
    assert v["project_name"] == "Glow Serum"
    assert client.get("/api/projects", headers=auth).json()[0]["video_count"] == 1
    client.delete(f"/api/projects/{p['id']}", headers=auth)
    assert client.get(f"/api/videos/{v['id']}", headers=auth).json()["project_id"] is None
