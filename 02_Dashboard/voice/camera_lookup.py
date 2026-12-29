"""Read only the current local frame, on a visual question."""
import json
import requests
import astra

TOOL = {"type":"function", "name":"inspect_camera",
        "description":"Only for a user asking about what the camera sees now. Obtain a new observation on every visual question, including follow-ups. Never use for a general knowledge question.",
        "parameters":{"type":"object","properties":{"question":{"type":"string","description":"Short visual question, without assumptions about what is in view."}},
                      "required":["question"],"additionalProperties":False}}


def inspect_camera(question, allow_image=False):
    if not isinstance(question,str) or not question.strip() or len(question)>350:
        return {"error":"Please repeat the visual question briefly."}
    try:
        r=requests.get("http://127.0.0.1:8765/frame",timeout=2,allow_redirects=False)
        if r.status_code!=200 or r.headers.get("Content-Type")!="image/jpeg":
            return {"error":"No live camera frame is available."}
        s=json.loads(r.headers["X-State"])
        if s.get("flat") or s.get("black") or not r.content.startswith(b"\xff\xd8"):
            return {"error":"The current camera image is blank or lacks detail. Do not guess."}
        seq=s["seq"]
        if not allow_image:
            if s.get("detected_seq") is None or s.get("detector_error"):
                return {"error":"No current local object detection. I cannot see details."}
            labels=[o["label"] for o in s.get("objects",[]) if o["score"]>=.65]
            if not labels:
                return {"error":"No objects identified confidently in the latest local scan."}
            return {"frame":seq,"local_labels":labels,
                    "limits":"Only tentative object labels are available. No colors, actions, text or relationships."}
        scene,status=astra.analyze(r.content,question.strip())
        if status!=200:
            return {"error":scene.get("error","Could not analyze this frame.")}
        return {"frame":seq,"observation":scene["overview"],"answer":scene["answer"]}
    except (requests.RequestException,KeyError,TypeError,ValueError,AttributeError):
        return {"error":"Unable to read the current camera view. Do not guess."}
