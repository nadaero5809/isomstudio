import io,sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sidecar/app"))
from collect.seller_pages import product_url,parse_product,media_url,PublicTransport
from collect.providers import ProviderError
class SellerContract(unittest.TestCase):
    def test_products(self):
        self.assertEqual(product_url("https://item.taobao.com/item.htm?id=123456789&spm=track")[1],"https://item.taobao.com/item.htm?id=123456789")
        self.assertEqual(product_url("https://detail.1688.com/offer/123456789.html?foo=1")[0],"1688")
        self.assertEqual(product_url("https://ko.aliexpress.com/item/1005001234567890.html?utm_source=x")[0],"알리")
        self.assertEqual(product_url("https://www.amazon.com/Product/dp/B006LXOJC0/ref=example")[2],"B006LXOJC0")
        for x in ("http://item.taobao.com/item.htm?id=123456789","https://item.taobao.com.evil.test/item.htm?id=123456789","https://user@item.taobao.com/item.htm?id=123456789","https://127.0.0.1/item.htm?id=123456789","https://e.tb.cn/share","https://www.amazon.com:444/dp/B006LXOJC0"):
            with self.assertRaises(ValueError):product_url(x)
    def test_four_platform_metadata(self):
        examples=[
          ("https://item.taobao.com/item.htm?id=123456789","https://video.alicdn.com/example.mp4"),
          ("https://detail.1688.com/offer/123456789.html","https://video.alicdn.com/example.mp4"),
          ("https://www.aliexpress.com/item/1005001234567890.html","https://video.aliexpress-media.com/example.mp4"),
          ("https://www.amazon.com/dp/B006LXOJC0","https://m.media-amazon.com/images/S/vse-vms/example.mp4"),
        ]
        for src,u in examples:
            with self.subTest(src=src):
                data={"@type":"Product","name":"Test product","video":{"@type":"VideoObject","name":"Actual product demo","contentUrl":u,"duration":"PT18S"}}
                html='<html><meta property="og:title" content="Demo"><script type="application/ld+json">'+json.dumps(data)+'</script><video src="'+u+'"></video><video src="https://evil.example/x.mp4"></video><script>var x="'+u.replace("example","ignore-script")+'";</script></html>'
                r=parse_product(html,src)
                self.assertEqual(len(r["candidates"]),1)
                self.assertEqual(r["candidates"][0]["metadata"]["mediaUrl"],u)
                self.assertEqual(r["candidates"][0]["sourceUrl"],product_url(src)[1])
                self.assertFalse(r["candidates"][0]["metadata"]["sellerVerified"])
                self.assertEqual(r["unavailableReferences"],1)
    def test_distinct_candidates_and_signed_reference(self):
        src="https://item.taobao.com/item.htm?id=123456789"
        html='<video><source src="https://video.alicdn.com/a.mp4"><source src="https://video.alicdn.com/b.mp4"></video><meta property="og:video" content="https://video.alicdn.com/a.mp4"><video src="https://video.alicdn.com/c.mp4?token=secret"></video>'
        r=parse_product(html,src)
        self.assertEqual(len(r["candidates"]),2);self.assertEqual(r["unavailableReferences"],1)
        self.assertNotEqual(r["candidates"][0]["externalId"],r["candidates"][1]["externalId"])
        self.assertNotIn("secret",json.dumps(r))
    def test_blocked_and_empty(self):
        src="https://www.amazon.com/dp/B006LXOJC0"
        with self.assertRaises(ProviderError) as caught:parse_product("<title>Robot Check</title>",src)
        self.assertEqual(caught.exception.state,"blocked")
        self.assertEqual(parse_product("<title>Public product</title>",src)["candidates"],[])
    def test_robots(self):
        class Fake(io.BytesIO):
            headers={"Content-Type":"text/plain"}
        t=PublicTransport();calls=[]
        def open(url,*args):
            calls.append(url)
            return Fake(b"User-agent: *\nDisallow: /item.htm\n")
        t.open=open
        with self.assertRaises(ProviderError):t.check_robots("https://item.taobao.com/item.htm?id=123456789",lambda h:True)
        self.assertEqual(len(calls),1)
if __name__=="__main__":unittest.main(verbosity=2)
