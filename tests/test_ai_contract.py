import os,sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sidecar/app"))
from ai import text_provider as ai
class AIContract(unittest.TestCase):
    def setUp(self):
        ai.KEYS.clear();ai.STATES.clear();ai.ACTIVE_MODELS.clear()
        ai.MODEL_CHOICES.clear();ai.MODEL_ATTEMPTS.clear()
        ai.LAST_USED.clear();ai.IN_FLIGHT.clear()
    def test_three_languages(self):
        r=ai.generate("queries","gemini",1,{"product":"미니 청소기"},lambda prompt:'{"ko":"미니 청소기","zh":"迷你吸尘器","en":"mini vacuum"}')
        self.assertEqual(r["en"],"mini vacuum")
    def test_script_validation(self):
        r=ai.generate("script","codex",1,{"product":"샘플","language":"한국어"},lambda prompt:json.dumps({"lines":["한 문장","두 문장"],"title1":"첫 줄","title2":"두 번째","hooks":["후킹"]}))
        self.assertEqual(r["lines"],["한 문장","두 문장"])
        self.assertEqual(r["titleLines"][0],"첫 줄")
        with self.assertRaises(ValueError):ai.decode('{"lines":["bad\\nline"]}',"script")
        with self.assertRaises(ValueError):ai.decode('{"lines":[]}',"script")
    def test_seo(self):
        r=ai.generate("seo","gemini",2,{},lambda prompt:'{"titles":["상품 가이드"],"description":"확인한 특징","hashtags":["#상품"],"pinnedComment":"링크 확인"}')
        self.assertEqual(len(r["titles"]),1);self.assertEqual(r["pinnedComment"],"링크 확인")
    def test_masked_session_key(self):
        key="TEST_LOCAL_123456789abcdef"
        r=ai.configure(5,key)
        serialized=json.dumps(r,ensure_ascii=False)
        self.assertNotIn(key,serialized)
        self.assertEqual(r["gemini"][4]["masked"],"••••cdef")
        ai.configure(5,"")
        self.assertNotIn(5,ai.KEYS)

    def test_key_check_only_lists_models_and_preserves_generation_state(self):
        from unittest.mock import patch
        ai.configure(1,"fixture-key")
        ai.STATES[1]="quota"
        with patch.object(ai,"gemini_json",return_value={"models":[{}]}) as send:
            self.assertEqual(ai.check_key(1),{"ok":True})
        send.assert_called_once_with("models?pageSize=1","fixture-key",timeout=5,retries=0)
        self.assertEqual(ai.STATES[1],"quota")
        self.assertFalse(ai.ACTIVE_MODELS)

    def test_key_check_does_not_retry_503(self):
        from urllib.error import HTTPError
        from unittest.mock import patch
        ai.configure(1,"fixture-key")
        with patch.object(ai,"build_opener") as opener, patch.object(ai.time,"sleep") as sleep:
            request=opener.return_value.open
            request.side_effect=HTTPError(ai.GEMINI_URL,503,"",{"Retry-After":"1"},None)
            with self.assertRaisesRegex(ValueError,"HTTP 503"):
                ai.check_key(1)
            self.assertEqual(request.call_count,1)
            self.assertEqual(request.call_args.kwargs["timeout"],5)
            sleep.assert_not_called()
    def test_youtube_payload(self):
        from unittest.mock import patch, MagicMock
        self.addCleanup(ai.KEYS.clear)
        ai.configure(1,"test-key-123456789")
        ai.select_model(1,"gemini-3.8-flash")
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value=json.dumps(
            {"candidates":[{"content":{"parts":[{"text":'{"recognized":false}'}]}}]}).encode()
        url="https://www.youtube.com/watch?v=AbcdeFGH123"
        with patch.object(ai,"build_opener",return_value=opener):
            reply=ai.gemini(ai.visual_prompt(),1,youtube_url=url)
        self.assertFalse(ai.decode(reply,"visual_reference")["recognized"])
        body=json.loads(opener.open.call_args.args[0].data)
        self.assertEqual(body["contents"][0]["parts"][1], {"fileData":{"fileUri":url}})

    def test_long_dotted_key_paste_and_forward(self):
        from unittest.mock import patch, MagicMock
        key="fixture."+"x"*300+".test"
        status=ai.configure(2," \r\n"+key+"\t ")
        ai.select_model(2,"gemini-3.8-flash")
        self.assertEqual(status["gemini"][1]["state"],"configured")
        self.assertNotIn(key,json.dumps(status))
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value=b'{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}'
        with patch.object(ai,"build_opener",return_value=opener):
            ai.gemini("test",2)
        self.assertEqual(opener.open.call_args.args[0].get_header("X-goog-api-key"),key)
        for bad in ("   ",key+"\r\nOther: value","https://aistudio.google.com/api-keys","...test"):
            with self.assertRaises(ValueError):
                ai.configure(2,bad)
            self.assertEqual(ai.key_at(2),key)
        ai.configure(2,"")
        self.assertNotIn(2,ai.KEYS)

    def test_provider_error_without_echoing_credentials(self):
        import io
        from urllib.error import HTTPError
        from unittest.mock import patch
        key="fixture.test.private"
        ai.configure(3,key)
        ai.select_model(3,"gemini-3.8-flash")
        for code,reason,state in [(400,"API_KEY_INVALID","invalid"),(400,"","error"),(403,"","denied"),(404,"","error"),(429,"","quota")]:
            body=json.dumps({"error":{"message":key,"details":[{"reason":reason}]}}).encode()
            with patch.object(ai,"build_opener") as opener:
                opener.return_value.open.side_effect=HTTPError("https://example.invalid",code,"",{},io.BytesIO(body))
                with self.assertRaisesRegex(ValueError,f"HTTP {code}") as caught:
                    ai.gemini("test",3)
            self.assertNotIn(key,str(caught.exception))
            self.assertEqual(ai.STATES[3],state)

    def test_gemini_404_recovers_and_caches_model_per_slot(self):
        import io
        from urllib.error import HTTPError
        from unittest.mock import patch
        key="fixture-gemini-key"
        ai.configure(1,key)
        ai.configure(2,"another-fixture-key")
        missing=HTTPError("https://example.invalid",404,"",{},io.BytesIO(b"{}"))
        alternatives={"models":[
            {"name":"models/gemini-3.5-flash","supportedGenerationMethods":["generateContent"]},
            {"name":"models/gemini-3.8-flash","supportedGenerationMethods":["generateContent"]},
            {"name":"models/gemini-3.6-flash","supportedGenerationMethods":["countTokens"]},
            {"name":"models/gemini-3.8-flash-image","supportedGenerationMethods":["generateContent"]},
        ]}
        success={"modelVersion":"gemini-3.5-flash","candidates":[{"content":{"parts":[{"text":'{"ok":true}'}]}}]}
        with patch.object(ai,"model_name",return_value="gemini-flash-latest"),patch.object(ai,"gemini_json",
                side_effect=[alternatives,missing,success,success]) as request:
            self.assertEqual(ai.generate("test","gemini",1,{}),{"ok":True})
            self.assertEqual(ai.generate("test","gemini",1,{}),{"ok":True})
            self.assertEqual([call.args[0] for call in request.mock_calls],
                             ["models?pageSize=1000","models/gemini-3.8-flash:generateContent",
                              "models/gemini-3.5-flash:generateContent","models/gemini-3.5-flash:generateContent"])
        self.assertEqual(ai.status()["gemini"][0]["model"],"gemini-3.5-flash")
        self.assertNotIn("model",ai.status()["gemini"][1])
        self.assertNotIn("model",ai.configure(1,"replacement-key")["gemini"][0])

    def test_503_same_request_recovers_then_stops_when_unavailable(self):
        import io
        from urllib.error import HTTPError
        from unittest.mock import patch
        def unavailable(headers=None):
            return HTTPError("https://example.invalid",503,"",headers or {},io.BytesIO(b"{}"))
        reply=b'{"candidates":[{"content":{"parts":[{"text":"{\\"ok\\":true}"}]}}]}'
        ai.configure(1,"fixture-key")
        ai.select_model(1,"gemini-3.5-flash-lite")
        with patch.object(ai,"build_opener") as build,patch.object(ai.time,"sleep") as wait:
            send=build.return_value.open
            send.side_effect=[unavailable({"Retry-After":"3"}),unavailable(),io.BytesIO(reply)]
            self.assertEqual(ai.generate("test","gemini",1,{}),{"ok":True})
            self.assertEqual([c.args for c in wait.call_args_list],[(3,),(2,)])
            self.assertEqual(len({c.args[0].full_url for c in send.call_args_list}),1)
            send.reset_mock();wait.reset_mock()
            send.side_effect=[unavailable() for _ in range(3)]
            with self.assertRaisesRegex(ValueError,"503.*일시적으로"):
                ai.generate("test","gemini",1,{})
            self.assertEqual(send.call_count,3)
            self.assertEqual(ai.STATES[1],"unavailable")
            send.reset_mock();wait.reset_mock()
            send.side_effect=[unavailable({"Retry-After":"120"})]
            with self.assertRaisesRegex(ValueError,"503"):
                ai.generate("test","gemini",1,{})
            self.assertEqual(send.call_count,1)
            wait.assert_not_called()

    def test_auto_switches_model_with_same_key_on_busy_or_quota(self):
        import io
        from urllib.error import HTTPError
        from unittest.mock import patch
        key="fixture-gemini-key"
        preferred="gemini-3.8-flash"
        lite="gemini-3.5-flash-lite"
        listing={"models":[{"name":"models/"+name,"supportedGenerationMethods":["generateContent"]}
                          for name in (preferred,lite)]}
        success={"modelVersion":lite,"candidates":[{"content":{"parts":[{"text":'{"ok":true}'}]}}]}
        for code in (429,503):
            with self.subTest(code=code):
                ai.configure(1,key)
                error=HTTPError("https://example.invalid",code,"",{},io.BytesIO(b"{}"))
                with patch.object(ai,"model_name",return_value=preferred),patch.object(ai,"gemini_json",
                        side_effect=[listing,error,success]) as request:
                    self.assertEqual(ai.generate("test","gemini",1,{}),{"ok":True})
                    self.assertEqual([call.args[1] for call in request.call_args_list],[key,key,key])
                    self.assertEqual(request.call_args_list[-1].args[0],"models/"+lite+":generateContent")
                slot=ai.status()["gemini"][0]
                self.assertEqual(slot["model"],lite)
                self.assertEqual([(item["model"],item["http"]) for item in slot["attempts"]],[(preferred,code),(lite,200)])
                self.assertEqual(ai.status()["lastUsedSlot"],1)
                self.assertFalse(slot["inFlight"])

    def test_model_list_network_error_reports_phase_and_kind(self):
        from urllib.error import URLError
        from unittest.mock import patch
        key="fixture-private-key"
        ai.configure(1,key)
        with patch.object(ai,"gemini_json",side_effect=URLError(PermissionError(key))) as send:
            with self.assertRaisesRegex(ValueError,"모델 목록 조회.*네트워크 연결이 차단") as caught:
                ai.gemini("test",1)
        self.assertNotIn(key,str(caught.exception))
        send.assert_called_once_with("models?pageSize=1000",key)
        self.assertEqual(ai.status()["gemini"][0]["attempts"],[])

    def test_quota_window_tier_and_retry_are_from_google_response(self):
        import io
        from urllib.error import HTTPError
        from unittest.mock import patch
        ai.configure(2,"fixture-quota-key")
        model="gemini-3.5-flash-lite"
        ai.select_model(2,model)
        cases=[("GenerateRequestsPerDayPerProjectPerModel-FreeTier","20","free","day"),
               ("GenerateRequestsPerMinutePerProjectPerModel","5","unknown","minute"),
               ("GenerateRequestsPerDayPerProjectPerModel-FreeTier","0","free","unallocated"),
               ("","1","unknown","unknown")]
        for ident,value,tier,window in cases:
            data={"error":{"details":[{"violations":[{"quotaId":ident,"quotaValue":value}]},{"retryDelay":"12.5s"}]}}
            error=HTTPError("https://example.invalid",429,"",{"Retry-After":"5"},io.BytesIO(json.dumps(data).encode()))
            with patch.object(ai,"gemini_json",side_effect=error),patch.object(ai.time,"time",return_value=1000):
                with self.assertRaisesRegex(ValueError,"429"):
                    ai.gemini("test",2)
            quota=ai.status()["gemini"][1]["attempts"][0]["quota"]
            self.assertEqual((quota["tier"],quota["window"],quota["at"]),(tier,window,1000000))
            self.assertEqual(quota.get("retryAt"),None if window=="unallocated" else 1012500)

    def test_bad_response(self):
        for invalid in ("not JSON","[]",'{}'):
            with self.assertRaises(ValueError):ai.decode(invalid,"queries")
    def test_visual_reference_without_clear_product(self):
        result=ai.decode('{"recognized":false}',"visual_reference")
        self.assertFalse(result["recognized"])
        with self.assertRaises(ValueError):
            ai.decode('{"recognized":"true"}',"visual_reference")
    def test_visual_reference_rejects_links_as_search_terms(self):
        with self.assertRaises(ValueError):
            ai.decode('{"recognized":true,"title":"청소용 솔","evidence":"손잡이와 솔모",'
                      '"ko":"청소용 솔","zh":"清洁刷","en":"https://example.com"}',"visual_reference")
if __name__=="__main__":unittest.main(verbosity=2)
