import unittest,os,sys,sqlite3
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sidecar/app"))
from collect.providers import canonical_url,plan,normalize_youtube,youtube_search,seconds,ProviderError
from collect.browser_search import BrowserSearch
from core.migrations import migrate
from core.famous import CATEGORY_TAGS,SEARCH_LANGUAGES,THEMES,choose_theme,next_platform_video,theme_record,topic_language,youtube_theme
class TestProviders(unittest.TestCase):
    def test_youtube_login_opens_normal_chrome_with_public_urls(self):
        root=Path(__file__).resolve().parent
        chrome=root/"Google/Chrome/Application/chrome.exe"
        browser=BrowserSearch(root,root,None)
        with patch.dict(os.environ,{"PROGRAMFILES":str(root),"ISOM_BROWSER_EXE":str(root/"msedge.exe")}), \
                patch.object(Path,"is_file",autospec=True,side_effect=lambda file:file==chrome), \
                patch("collect.browser_search.subprocess.Popen") as launch, \
                patch.object(browser,"_messages") as search_worker:
            self.assertEqual(browser.platforms()["유튜브"],"external")
            self.assertEqual(browser.platform_action("유튜브","login"),{"state":"external"})
            self.assertEqual(browser.platform_action("유튜브","check"),{"state":"external"})
            self.assertEqual([call.args[0] for call in launch.call_args_list],[
                [str(chrome.resolve()),"--new-window","https://www.youtube.com/signin?next=%2F"],
                [str(chrome.resolve()),"--new-window","https://www.youtube.com/"],
            ])
            with self.assertRaises(ValueError):browser.platform_action("유튜브","logout")
            search_worker.assert_not_called()

    def test_all_famous_categories_have_localized_search_presets(self):
        self.assertEqual(THEMES.keys(),CATEGORY_TAGS.keys())
        all_ids=[]
        for category,presets in THEMES.items():
            with self.subTest(category=category):
                self.assertGreaterEqual(len(presets),3)
                records=[theme_record(preset) for preset in presets]
                all_ids.extend(record["id"] for record in records)
                recent=[record["id"] for record in records[:-1]]
                self.assertEqual(choose_theme(recent,category),records[-1])
                for record in records:
                    self.assertEqual(record["queries"].keys(),SEARCH_LANGUAGES.keys())
                    for lang,query in record["queries"].items():
                        self.assertEqual(topic_language(query),lang)
        self.assertEqual(len(all_ids),len(set(all_ids)))

    def test_urls(self):
        self.assertEqual(canonical_url("https://www.youtube.com/shorts/abcdefghijk?si=test"),"https://www.youtube.com/watch?v=abcdefghijk")
        self.assertEqual(canonical_url("https://youtu.be/abcdefghijk?t=12"),"https://www.youtube.com/watch?v=abcdefghijk")
        self.assertEqual(canonical_url("https://detail.1688.com/offer/123.html?spm=1"),"https://detail.1688.com/offer/123.html")
        self.assertEqual(canonical_url("https://www.taobao.com/item.htm?id=123&spm=foo"),"https://item.taobao.com/item.htm?id=123")
        self.assertEqual(canonical_url("https://www.aliexpress.com/item/123.html?utm_source=abc"),"https://www.aliexpress.com/item/123.html")
        self.assertIn("vendorItemId=44",canonical_url("https://www.coupang.com/vp/products/1?vendorItemId=44&itemId=7&src=foo"))
    def test_search_plan(self):
        q,plans=plan({"ko":"미니 청소기","zh":"迷你吸尘器","en":"mini vacuum"},["타오바오","틱톡","더우인","유튜브","샤오홍슈","인스타"])
        self.assertEqual(plans[0]["query"],"迷你吸尘器")
        self.assertEqual(plans[1]["query"],"mini vacuum")
        self.assertTrue(plans[0]["searchUrl"].startswith("https://s.taobao.com/"))
        self.assertEqual(plans[5]["query"],"미니 청소기")
        with self.assertRaises(ValueError):plan({"ko":"x"},["알리"])
        self.assertEqual(plans[0]["state"],"queued")
        self.assertEqual(plans[0]["mode"],"public")
        with self.assertRaises(ValueError):plan({"ko":"x"},["unknown"])
    def test_urls_are_not_search_keywords(self):
        for value in ("https://link.coupang.com/a/Example", "link.coupang.com/a/Example",
                      "상품명 https://www.coupang.com/vp/products/123", "www.example.com/product"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "상품 링크 대신"):
                plan({"zh":value},["더우인","샤오홍슈","타오바오"])
    def test_youtube_actual_contract(self):
        calls=[]
        def transport(endpoint,params,key):
            calls.append((endpoint,params))
            if endpoint=="search":
                return {"items":[{"id":{"videoId":"abcdefghijk"},"snippet":{"title":"Mini Vacuum &amp; accessories","channelTitle":"Example","thumbnails":{"medium":{"url":"https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg"}}}}]}
            return {"items":[{"id":"abcdefghijk","contentDetails":{"duration":"PT1M12S"},"statistics":{"viewCount":"14000","likeCount":"130"},"status":{"license":"creativeCommon"}}]}
        results=youtube_search("mini vacuum",10,transport)
        self.assertEqual(calls[0][1]["videoDuration"],"short")
        self.assertEqual(len(results),1);r=results[0]
        self.assertEqual(r["metadata"]["duration"],72);self.assertEqual(r["metadata"]["views"],14000)
        self.assertEqual(r["metadata"]["likes"],130);self.assertIsNone(r["metadata"]["comments"])
        self.assertIsNone(r["metadata"]["isShorts"]);self.assertEqual(r["title"],"Mini Vacuum & accessories")
    def test_legacy_schema(self):
        c=sqlite3.connect(":memory:")
        c.executescript("CREATE TABLE projects(id TEXT PRIMARY KEY); CREATE TABLE source_items(id TEXT PRIMARY KEY,project_id TEXT,url TEXT); CREATE TABLE jobs(id TEXT PRIMARY KEY);")
        c.execute("INSERT INTO source_items VALUES('old','p1','https://example.com')")
        migrate(c);migrate(c)
        self.assertEqual(c.execute("SELECT url FROM source_items WHERE id='old'").fetchone()[0],"https://example.com")
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0],2)

    def test_famous_trend_needs_distinct_recent_videos_in_two_topics(self):
        now=datetime(2026,11,27,tzinfo=timezone.utc)
        video={"external_id":"abcdefghijk","metadata":{"views":5000,"duration":40,"publishedAt":"2026-11-25T00:00:00Z"}}
        older={"external_id":"abcdefghijl","metadata":{**video["metadata"],"publishedAt":"2026-11-02T00:00:00Z"}}
        with patch("core.famous.youtube_search",return_value=[video,video,older]) as search:
            self.assertEqual(youtube_theme(["curious-cats"],"animal",now),(None,"insufficient"))
            self.assertEqual(search.call_count,3)
            self.assertNotIn("호기심 많은 고양이",[call.args[0] for call in search.call_args_list])

    def test_famous_trend_falls_back_on_provider_failure(self):
        with patch("core.famous.youtube_search",side_effect=ProviderError("blocked","요청 한도")) as search:
            self.assertEqual(youtube_theme([],"animal"),(None,"youtube_error"))
            search.assert_called_once()

    def test_famous_downloads_leave_room_for_tiktok_candidates(self):
        youtube={"platform":"유튜브","title":"유튜브 #shorts","metadata":{"shortForm":True,"views":100000}}
        tiktok={"platform":"틱톡","title":"틱톡 영상","metadata":{}}
        attempts={"유튜브":3,"틱톡":0,"인스타":0}
        protected=set(attempts)
        self.assertIs(next_platform_video([youtube],attempts,protected,12,{}),youtube)
        attempts["유튜브"]+=1
        self.assertIsNone(next_platform_video([youtube],attempts,protected,12,{}))
        self.assertIs(next_platform_video([youtube,tiktok],attempts,protected,12,{}),tiktok)
        self.assertIs(next_platform_video([youtube],attempts,set(),12,{}),youtube)

    def test_famous_downloads_balance_ready_platforms(self):
        youtube={"platform":"유튜브","title":"유튜브 #shorts","metadata":{"shortForm":True,"views":100000}}
        tiktok={"platform":"틱톡","title":"틱톡 영상","metadata":{}}
        attempts={"유튜브":5,"틱톡":2}
        self.assertIs(next_platform_video([youtube,tiktok],attempts,set(),12,{}),tiktok)
        attempts["유튜브"]=10
        self.assertIsNone(next_platform_video([youtube,tiktok],attempts,set(),12,{}))
if __name__=="__main__":unittest.main(verbosity=2)
