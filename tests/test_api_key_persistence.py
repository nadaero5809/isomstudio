import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from urllib.error import URLError
from urllib.request import Request, urlopen


SIDE_CAR = Path(__file__).resolve().parents[1] / "sidecar" / "app" / "main.py"
GEMINI = "/api/ai/keys"
YOUTUBE = "/api/collect/youtube/key"
FIXTURE_START = (
    "import runpy, sys; sys.path[:0] = sys.argv[1:3]; "
    "from api_key_fixture import use_test_dpapi_if_requested; "
    "use_test_dpapi_if_requested(); runpy.run_path(sys.argv[3], run_name='__main__')"
)


@contextmanager
def sidecar(data, credentials, **key_env):
    token = secrets.token_hex(32)
    with socket.socket() as handle:
        handle.bind(("127.0.0.1", 0))
        port = handle.getsockname()[1]
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("ISOM_GEMINI_API_KEY")
           and key not in ("ISOM_YOUTUBE_API_KEY", "ISOM_LAUNCHER_PID")}
    env.update(ISOM_DATA_DIR=str(data), ISOM_CREDENTIALS_DIR=str(credentials),
               SIDECAR_TOKEN=token, SIDECAR_PORT=str(port))
    env.update(key_env)

    def request(path, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
        with urlopen(Request(f"http://127.0.0.1:{port}{path}", body, headers), timeout=3) as response:
            return json.load(response)["data"]

    args = [str(SIDE_CAR)]
    if env.get("ISOM_TEST_NO_DPAPI") == "1":
        args = ["-c", FIXTURE_START, str(Path(__file__).parent), str(SIDE_CAR.parent), str(SIDE_CAR)]
    process = subprocess.Popen([sys.executable, "-B", *args], env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                request("/health")
                break
            except URLError:
                if process.poll() is not None:
                    raise RuntimeError(f"Sidecar exited with code {process.returncode}")
                time.sleep(0.05)
        else:
            raise RuntimeError("Sidecar did not start")
        yield request
    finally:
        process.terminate()
        process.wait(timeout=5)


@unittest.skipUnless(os.name == "nt", "Windows DPAPI")
class ApiKeyPersistenceTest(unittest.TestCase):
    def test_restart_replace_and_clear(self):
        original = "fixture-gemini-original-A123"
        replacement = "fixture-gemini-replacement-B456"
        third_slot = "fixture-gemini-extra-C789"
        youtube = "fixture-youtube-D012"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            storage = root / "keys"
            with sidecar(root / "first-copy", storage) as request:
                request(GEMINI + "/configure", {"slot": 1, "key": original})
                request(GEMINI + "/configure", {"slot": 1, "key": replacement})
                request(GEMINI + "/configure", {"slot": 3, "key": third_slot})
                request(YOUTUBE, {"key": youtube})

            self.assertEqual({file.name for file in storage.iterdir()},
                             {"gemini-1.dpapi", "gemini-3.dpapi", "youtube.dpapi"})
            for file in storage.iterdir():
                raw = file.read_bytes()
                for key in (original, replacement, third_slot, youtube):
                    self.assertNotIn(key.encode(), raw)

            with sidecar(root / "second-copy", storage, ISOM_GEMINI_API_KEY="fixture-env-E345",
                         ISOM_YOUTUBE_API_KEY="fixture-env-F678") as request:
                gemini = request(GEMINI)["gemini"]
                self.assertEqual(gemini[0]["source"], "saved")
                self.assertTrue(gemini[0]["masked"].endswith("B456"))
                self.assertEqual(gemini[2]["source"], "saved")
                video = request(YOUTUBE)
                self.assertEqual(video["source"], "saved")
                self.assertTrue(video["masked"].endswith("D012"))
                cleared = request(GEMINI + "/configure", {"slot": 1, "key": ""})
                self.assertEqual(cleared["gemini"][0]["source"], "environment")
                self.assertEqual(request(YOUTUBE, {"key": ""})["source"], "environment")

            self.assertEqual([file.name for file in storage.iterdir()], ["gemini-3.dpapi"])
            with sidecar(root / "first-copy", storage) as request:
                gemini = request(GEMINI)["gemini"]
                self.assertFalse(gemini[0]["configured"])
                self.assertEqual(gemini[2]["source"], "saved")
                self.assertFalse(request(YOUTUBE)["configured"])
