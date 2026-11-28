import io
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sidecar/app"))
from core.shorts_schedule import random_time
from collect import youtube_publish


class ScheduleTest(unittest.TestCase):
    def test_only_unreserved_minute_in_window(self):
        now=datetime(2026,11,26,0,0,tzinfo=timezone.utc)
        taken={"2026-11-26T11:01:00+00:00"}
        self.assertEqual(random_time("2026-11-26T20:00:01+09:00","2026-11-26T20:02:01+09:00",taken,now),
                         "2026-11-26T11:02:00+00:00")
        with self.assertRaises(ValueError):
            random_time("2026-11-26T20:00:00","2026-11-26T20:01:00",set(),now)

    def test_upload_official_request_and_returned_schedule(self):
        from datetime import timedelta
        when=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat(timespec="seconds")
        requests=[]
        class Response(io.BytesIO):
            headers={}
        def open_fixture(request,timeout):
            requests.append(request)
            if request.method=="POST":
                reply=Response()
                reply.headers={"Location":"https://www.googleapis.com/upload/youtube/v3/videos?upload_id=fixture"}
                return reply
            self.assertEqual(request.data.read(),b"fixture mp4")
            return Response(json.dumps({"id":"testID12345","status":{"publishAt":when}}).encode())
        with TemporaryDirectory() as folder:
            file=Path(folder)/"short.mp4"
            file.write_bytes(b"fixture mp4")
            with patch.object(youtube_publish,"build_opener") as opener:
                opener.return_value.open.side_effect=open_fixture
                result=youtube_publish.upload("fixture",file,"쇼츠","문구",when,False)
        self.assertTrue(result["confirmed"])
        self.assertEqual(json.loads(requests[0].data)["status"],
            {"privacyStatus":"private","publishAt":when,"selfDeclaredMadeForKids":False})
        self.assertEqual(requests[1].get_header("Content-range"),"bytes 0-10/11")
