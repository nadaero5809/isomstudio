import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
import wave
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"sidecar/app"))
from core import local_storage,shorts_music
from ai import text_provider


class WorkspaceUpdateTest(unittest.TestCase):
    def test_move_then_reopen_preserves_database_and_media(self):
        with tempfile.TemporaryDirectory() as current,tempfile.TemporaryDirectory(dir=ROOT) as other:
            source=Path(current)/"original"
            source.mkdir()
            target=Path(other)/"new data"
            config=Path(other)/"location.json"
            relative=Path("projects/pj_test/renders/output.mp4")
            (source/relative).parent.mkdir(parents=True)
            (source/relative).write_bytes(b"test media")
            with closing(sqlite3.connect(source/"app.db")) as db:
                db.execute("CREATE TABLE renders(project_id TEXT,path TEXT)")
                db.execute("INSERT INTO renders VALUES (?,?)",("pj_test","renders/output.mp4"))
                db.commit()
            events=[]
            with patch.dict(os.environ,{"ISOM_STORAGE_CONFIG":str(config)}):
                with patch("core.local_storage.shutil.disk_usage",return_value=SimpleNamespace(free=0)):
                    with self.assertRaisesRegex(ValueError,"여유 공간"):
                        local_storage.move_data(ROOT,source,str(target),events.append)
                self.assertFalse(config.exists())
                result=local_storage.move_data(ROOT,source,str(target),events.append)
                self.assertEqual(Path(result),target)
                self.assertEqual((target/relative).read_bytes(),(source/relative).read_bytes())
                with patch.dict(os.environ,{"ISOM_DATA_DIR":""}):
                    self.assertEqual(local_storage.data_root(ROOT),target)
            self.assertEqual(events[-1],100)

    def test_bgm_copy_and_mute(self):
        with tempfile.TemporaryDirectory() as scratch:
            root=Path(scratch)
            library=root/"bgm"
            library.mkdir()
            project=root/"project"
            project.mkdir()
            song=library/"test.wav"
            with wave.open(str(song),"wb") as output:
                output.setparams((1,2,16000,0,"NONE","not compressed"))
                output.writeframes(bytes(32000))
            ffprobe=os.environ.get("ISOM_FFPROBE") or shutil.which("ffprobe")
            if not ffprobe:self.skipTest("FFprobe not available")
            track=shorts_music.library(library,ffprobe)[0]
            options={"mode":"track","track":track["id"],"volume":.3}
            music,note=shorts_music.select(project,library,ffprobe,"animal",options)
            self.assertIsNone(note)
            song.unlink()
            copied,_=shorts_music.select(project,library,ffprobe,"animal",options,music)
            self.assertEqual(copied,music)
            timeline={"tracks":[],"duration":12}
            shorts_music.apply(timeline,music)
            self.assertEqual(timeline["tracks"][0]["clips"][0]["volume"],.3)
            shorts_music.apply(timeline,None)
            self.assertFalse(timeline["tracks"])

    def test_codex_discovers_native_install_without_path(self):
        with tempfile.TemporaryDirectory() as scratch:
            candidate=Path(scratch)/"OpenAI/Codex/bin/1.23/codex.exe"
            candidate.parent.mkdir(parents=True)
            candidate.touch()
            with patch.dict(os.environ,{"LOCALAPPDATA":scratch,"ISOM_CODEX_EXE":""}), \
                 patch.object(text_provider,"CLI_OVERRIDE",""),patch.object(text_provider.shutil,"which",return_value=None):
                self.assertEqual(Path(text_provider.cli_path()),candidate)
