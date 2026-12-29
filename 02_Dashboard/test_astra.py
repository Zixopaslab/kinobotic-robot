"""Offline tests. No real credentials, motors, camera, or external requests."""
import base64
import json
from unittest.mock import patch
import app
import astra

url="http://127.0.0.1:8765"
client=app.app.test_client()
def post(seq,question="Where is the mug?"):
    return client.post("/astra/analyze",base_url=url,headers={"Origin":url},
                       json=dict(seq=seq,question=question))

with patch.object(astra.requests,"post") as api, patch.object(astra,"credential",return_value="") as key:
    assert post(1).status_code==409
    assert client.post("/control",base_url=url,headers={"Origin":url},json={"action":"astra"}).status_code==200
    assert app.state["mode"]=="astra"
    app.stamp=app.now()
    app.snapshots.extend([(1,b"first"),(2,b"second")])
    assert post(3).status_code==409
    assert post(1).status_code==503
    assert client.post("/astra/analyze",base_url=url,json={"seq":1}).status_code==403
    assert post(1,"?"*351).status_code==400
    api.assert_not_called()
    key.return_value="dummy"
    api.return_value.status_code=200
    scene={"overview":"A table","answer":"Left","objects":[
        {"label":"mug","location":"left","box":[10,20,150,230]},
        {"label":"book","location":"right","box":[-1,1,20,20]}]}
    api.return_value.json.return_value={"status":"completed","output":[{"type":"message",
        "content":[{"type":"output_text","text":json.dumps(scene)}]}]}
    result=post(1)
    assert result.status_code==200 and result.json["objects"][1]["box"]==[]
    args=api.call_args.kwargs
    payload=args["json"]
    assert payload["model"]=="gpt-6.3-astra" and payload["store"] is False
    assert base64.b64decode(payload["input"][0]["content"][1]["image_url"].split(",")[1])==b"first"
    assert "dummy" not in result.text
    assert post(2).status_code==429
    for code in (401,403,404,429,500):
        astra.last_request=-100
        api.return_value.status_code=code
        assert post(2).status_code==502
    assert client.post("/control",base_url=url,headers={"Origin":url},
                       json={"action":"arm","viewer":"x"}).status_code==409
    assert not app.state["armed"]
print("PASS: explicit snapshot, no key, wrong origin, stale frame, structured output, request limits, API errors, no steering")
