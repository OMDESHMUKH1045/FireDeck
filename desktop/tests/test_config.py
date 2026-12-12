from firedeck.config import Config


def test_profile_roundtrip(tmp_path):
    p = tmp_path / "config.json"
    c = Config(p)
    c.remember("10.0.0.2:5555", "Living room")
    assert Config(p).data["profiles"]["10.0.0.2:5555"]["name"] == "Living room"
    assert p.stat().st_mode & 0o077 == 0
