import sys, pathlib
sys.path.insert(0, r"C:/Users/<you>/.agents/skills/gpt-consult/scripts")
import test_check_consult_gates as t
import check_consult as cc
body=t.make_body()
print("bodylen",len(body),"start",repr(body[:20]),"hasblank", "\n\n" in body)
text="\n".join(["conversation id: c","retrieved at: r","chars: %d"%len(body),"sha256: x","model: m","part: P0","",body])
print("textlen",len(text),"blank",text.find("\n\n"))
print("bodyof",len(cc.body_of(text)),repr(cc.body_of(text)[:20]))
print("header",cc.parse_header(text))
