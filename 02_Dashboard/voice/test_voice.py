"""Synthetic tests. No connection to the API, microphone or speaker."""
import asyncio
import base64
import json
from unittest.mock import patch, AsyncMock, MagicMock
import kino_voice as k
import camera_lookup as camera


class Player:
    returncode=0
    def __init__(self):
        self.stdin=self
        self.written=asyncio.Event()

    def write(self,data):
        self.written.set()

    async def drain(self):
        pass

    def close(self):
        pass

    async def wait(self):
        await asyncio.sleep(.08)
        return 0


class Socket:
    def __init__(self,player):
        self.player=player
        self.events=asyncio.Queue()
        self.messages=[]

    async def recv(self):
        return json.dumps(await self.events.get())

    async def send(self,text):
        self.messages.append(json.loads(text))


async def test():
    import speech_meter
    speech_meter.SOCKET=k.ROOT/"test-missing-display"
    speech_meter.NOD=k.ROOT/"test-missing-motion"
    assert "Speak English unless" in k.settings()["session"]["instructions"]
    response=MagicMock(status_code=200,content=b"\xff\xd8example")
    response.headers={"Content-Type":"image/jpeg","X-State":json.dumps(dict(
        seq=20,detected_seq=18,objects=[{"score":.84,"label":"cup"}]))}
    with patch.object(camera.requests,"get",return_value=response),patch.object(camera.astra,"analyze") as analyze:
        assert camera.inspect_camera("Look")["local_labels"]==["cup"]
        analyze.assert_not_called()
        analyze.return_value=({"answer":"A mug","overview":"A table"},200)
        assert camera.inspect_camera("Look",True)["frame"]==20
        analyze.assert_called_once_with(response.content,"Look")
        response.headers["X-State"]='{"black":true}'
        assert "error" in camera.inspect_camera("Look",True)
        response.status_code=503
        assert "error" in camera.inspect_camera("Look",True)
        assert analyze.call_count==1
    print("PASS: labels by default, exact JPEG for opted-in analysis, blank or missing feed rejected")
    web=k.Voice()
    async def quiet():
        await asyncio.sleep(10)
    web.read=quiet
    session=Socket(None)
    call=dict(type="function_call",name="search_web",call_id="example",arguments=json.dumps({"query":"weather"}))
    await session.events.put(dict(type="response.done",response=dict(status="completed",output=[call])))
    await session.events.put(dict(type="response.function_call_arguments.done",name="sleep"))
    result={"answer":"Test","sources":[{"title":"Example","url":"https://example.org/"}]}
    with patch.object(k,"lookup",return_value=result) as search:
        await asyncio.wait_for(web.chat(session),2)
        search.assert_called_once_with("weather")
        assert web.sources==result["sources"]
        assert session.messages[0]["item"]["call_id"]=="example"
        assert session.messages[1]["response"]["tool_choice"]=="none"
    print("PASS: web search returns sources, follows up without repeating the lookup")
    assert not k.settings()["session"]["audio"]["input"]["turn_detection"]["create_response"]
    for words in ("goodbye","good bye","good by","goodbye kino","bye bye","go to sleep"):
        assert k.FAREWELL.fullmatch(words)
    for words in ("how do you say goodbye","good morning","that was a good buy","thank you"):
        assert not k.FAREWELL.fullmatch(words)
    for words,local_first in (("goodbye",True),("goodbye kino",False),("what time is it",False)):
        v=k.Voice()
        ws=Socket(None)
        rec=v.exit_rec=MagicMock()
        rec.AcceptWaveform.return_value=local_first
        rec.Result.return_value=rec.FinalResult.return_value=json.dumps({"text":words})
        async def frame():
            await asyncio.sleep(.01)
            return bytes(k.BLOCK)
        v.read=frame
        if not local_first:
            await ws.events.put(dict(type="input_audio_buffer.committed"))
            await ws.events.put(dict(type="response.function_call_arguments.done",name="sleep"))
        assert await asyncio.wait_for(v.chat(ws),1)=="farewell"
        replies=[m for m in ws.messages if m["type"]=="response.create"]
        assert len(replies)==int(words=="what time is it")
    print("PASS: farewell ends streaming without a reply, normal question requests one answer")
    for rejected in (True,False):
        v=k.Voice()
        v.wait_wake=AsyncMock()
        v.chat=AsyncMock(return_value=None)
        ws=Socket(None)
        manager=MagicMock()
        manager.__aenter__.return_value=ws
        if rejected:
            await ws.events.put(dict(type="error",error={"code":"credit_balance_exhausted"}))
        else:
            await ws.events.put(dict(type="session.created"))
            await ws.events.put(dict(type="session.updated"))
        with patch.object(k,"credential",return_value="dummy"),patch.object(k,"connect",return_value=manager), \
             patch.object(k,"local_notice") as notice,patch.object(k,"play") as greet, \
             patch.object(k,"audio") as mic,patch.object(k.Path,"read_bytes",return_value=b"hello"):
            await v.cycle()
            if rejected:
                notice.assert_awaited_once_with(k.ALERTS["credit_balance_exhausted"])
                greet.assert_not_called()
                mic.assert_not_called()
            else:
                assert ws.messages==[k.settings()]
                greet.assert_awaited_once()
                v.chat.assert_awaited_once_with(ws)
    print("PASS: rejected sessions use local alert, accepted sessions greet and enter chat")
    voice=k.Voice()
    voice.wait_wake=AsyncMock()
    voice.chat=AsyncMock(return_value="farewell")
    socket=Socket(None)
    await socket.events.put(dict(type="session.created"))
    await socket.events.put(dict(type="session.updated"))
    connection=MagicMock()
    connection.__aenter__.return_value=socket
    spoken=[]
    async def speak(data):
        if data==b"farewell.pcm":
            connection.__aexit__.assert_awaited_once()
            assert voice.mic is None and voice.caption=="Goodbye, sir. See you soon."
        spoken.append(data)
    with patch.object(k,"connect",return_value=connection),patch.object(k,"credential",return_value="dummy"), \
         patch.object(k,"audio",return_value=Player()),patch.object(k,"play",speak), \
         patch.object(k.Path,"read_bytes",lambda path:path.name.encode()):
        await voice.cycle()
    assert spoken==[b"welcome.pcm",b"farewell.pcm"]
    print("PASS: API closes before exactly one local goodbye")
    assert k.WAKE.search("hey kino")
    assert k.WAKE.search("hey key no")
    for phrase in ("kino","hey","hey siri","hey you know","what can i do for you sir"):
        assert not k.WAKE.search(phrase)
    voice=k.Voice()
    player=Player()
    ws=Socket(player)
    async def fake_read():
        await asyncio.sleep(.04)
        return bytes(k.BLOCK)
    voice.read=fake_read
    with patch.object(k,"audio",return_value=player),patch.object(k,"IDLE",.2),patch.object(k,"BARGE_IN",True):
        await ws.events.put(dict(type="response.created"))
        await ws.events.put(dict(type="response.output_audio.delta",item_id="a",
                            delta=base64.b64encode(bytes(k.BLOCK*30)).decode()))
        task=asyncio.create_task(voice.chat(ws))
        await asyncio.wait_for(player.written.wait(),2)
        await ws.events.put(dict(type="input_audio_buffer.speech_started"))
        await asyncio.sleep(.08)
        assert any(m["type"]=="conversation.item.truncate" for m in ws.messages)
        await ws.events.put(dict(type="response.function_call_arguments.done",name="sleep"))
        await asyncio.wait_for(task,.5)
        await asyncio.wait_for(voice.chat(ws),1)
    player=Player()
    ws=Socket(player)
    with patch.object(k,"audio",return_value=player),patch.object(k,"BARGE_IN",False):
        await ws.events.put(dict(type="response.created"))
        await ws.events.put(dict(type="response.output_audio.delta",item_id="a",
                            delta=base64.b64encode(bytes(k.BLOCK*8)).decode()))
        task=asyncio.create_task(voice.chat(ws))
        await asyncio.wait_for(player.written.wait(),2)
        await ws.events.put(dict(type="input_audio_buffer.speech_started"))
        await asyncio.sleep(.1)
        assert not ws.messages and voice.state=="Speaking"
        await ws.events.put(dict(type="response.done",response={"status":"completed"}))
        await asyncio.sleep(.3)
        assert not ws.messages
        await asyncio.sleep(.3)
        assert voice.state=="Listening" and ws.messages[0]["type"]=="input_audio_buffer.append"
        await ws.events.put(dict(type="response.function_call_arguments.done",name="sleep"))
        await asyncio.wait_for(task,.5)
    print("PASS: echo suppression, listen resume, wake phrase, optional interruption, sleep and timeout")


if __name__=="__main__":
    asyncio.run(test())
