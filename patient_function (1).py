"""
Night Watch Care - patient voice page (Python 3.12, Lambda Function URL)

GET /                    big-button page with alarm and voice
GET /speak?lang=&kind=   text + Polly audio (kind = explain | remind | again)
POST /took               tells the family the dose was taken
POST /missed             tells family AND nurse the dose was missed
POST /call               asks the nurse to come

Env vars: NURSE_TOPIC_ARN, FAMILY_TOPIC_ARN
DEMO DATA: in real use the medicine text must come from a prescription
entered or confirmed by a doctor or nurse.
Kannada has no Polly voice, so the browser's own voice reads it.
"""
import base64
import json
import os

import boto3

polly = boto3.client("polly")
sns = boto3.client("sns")

PATIENT, BED = "Mr Rao", "12"
LANG = {"en": "en-IN", "hi": "hi-IN"}
TEXT = {
    ("en", "explain"): "Your medicine is Paracetamol, 500 milligrams. It is for fever and pain. "
                       "Take it at 8 in the morning and 8 at night, after food.",
    ("en", "remind"): "It is time for your Paracetamol. Take it after food, then press the green button or say yes.",
    ("en", "again"): "You have not taken your medicine yet. Please take it now, then press the green button or say yes.",
    ("hi", "explain"): "आपकी दवा पैरासिटामोल है, पाँच सौ मिलीग्राम। यह बुखार और दर्द के लिए है। "
                       "इसे सुबह आठ बजे और रात आठ बजे, खाने के बाद लें।",
    ("hi", "remind"): "आपकी पैरासिटामोल लेने का समय हो गया है। खाने के बाद लें, फिर हरा बटन दबाएँ या हाँ कहें।",
    ("hi", "again"): "आपने अभी तक दवा नहीं ली है। कृपया अभी लें, फिर हरा बटन दबाएँ या हाँ कहें।",
    ("kn", "explain"): "ನಿಮ್ಮ ಔಷಧಿ ಪ್ಯಾರಸಿಟಮಾಲ್, ಐನೂರು ಮಿಲಿಗ್ರಾಂ. ಇದು ಜ್ವರ ಮತ್ತು ನೋವಿಗೆ. "
                       "ಬೆಳಿಗ್ಗೆ ಎಂಟು ಗಂಟೆಗೆ ಮತ್ತು ರಾತ್ರಿ ಎಂಟು ಗಂಟೆಗೆ, ಊಟದ ನಂತರ ತೆಗೆದುಕೊಳ್ಳಿ.",
    ("kn", "remind"): "ನಿಮ್ಮ ಪ್ಯಾರಸಿಟಮಾಲ್ ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯ ಆಗಿದೆ. ಊಟದ ನಂತರ ತೆಗೆದುಕೊಳ್ಳಿ, ನಂತರ ಹಸಿರು ಬಟನ್ ಒತ್ತಿ ಅಥವಾ ಹೌದು ಎನ್ನಿ.",
    ("kn", "again"): "ನೀವು ಇನ್ನೂ ಔಷಧಿ ತೆಗೆದುಕೊಂಡಿಲ್ಲ. ದಯವಿಟ್ಟು ಈಗ ತೆಗೆದುಕೊಳ್ಳಿ, ನಂತರ ಹಸಿರು ಬಟನ್ ಒತ್ತಿ ಅಥವಾ ಹೌದು ಎನ್ನಿ.",
}

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Night Watch Care</title>
<style>
body{font-family:sans-serif;max-width:480px;margin:auto;padding:16px;text-align:center}
button{display:block;width:100%;font-size:24px;padding:22px;margin:12px 0;border:0;border-radius:14px;color:#fff}
.hear{background:#1a73e8}.took{background:#188038}.call{background:#d93025}.rem{background:#5f6368;font-size:18px;padding:14px}
select{font-size:20px;padding:8px}#txt,#msg{font-size:20px;margin:12px 0}
.card{border:2px solid #ccc;border-radius:12px;padding:10px;font-size:18px}
</style></head><body>
<h1>Your medicine</h1>
<label>Language: <select id="lang"><option value="en">English</option>
<option value="hi">हिन्दी</option><option value="kn">ಕನ್ನಡ</option></select></label>
<div class="card"><b>Paracetamol 500 mg</b><br>8:00 AM and 8:00 PM, after food<br>For fever and pain</div>
<button class="hear" onclick="say('explain')">Hear my medicine</button>
<button class="took" onclick="took()">I took it</button>
<button class="call" onclick="act('/call','A nurse has been called.')">Call nurse</button>
<button class="rem" onclick="startAlarm()">Demo: start alarm now</button>
<div id="txt"></div><div id="msg"></div>
<script>
const $=id=>document.getElementById(id);
const REC={en:'en-IN',hi:'hi-IN',kn:'kn-IN'};
const YES=/yes|yeah|took|haan|हाँ|हां|ಹೌದು|ತೆಗೆದುಕೊಂಡೆ/i;
const DOSES=['08:00','20:00'];
let tries=0,due=false,timer=null,fired='';
async function say(kind){
  const l=$('lang').value;
  const d=await (await fetch('/speak?lang='+l+'&kind='+kind)).json();
  $('txt').textContent=d.text;
  if(d.audio){new Audio('data:audio/mp3;base64,'+d.audio).play();}
  else{const u=new SpeechSynthesisUtterance(d.text);u.lang='kn-IN';speechSynthesis.speak(u);}
}
async function act(path,m){await fetch(path,{method:'POST'});$('msg').textContent=m;}
function beep(){try{const c=new (window.AudioContext||window.webkitAudioContext)();
  for(let i=0;i<3;i++){const o=c.createOscillator();o.connect(c.destination);o.frequency.value=880;
  o.start(c.currentTime+i*0.4);o.stop(c.currentTime+i*0.4+0.25);}
  if(navigator.vibrate)navigator.vibrate([300,150,300]);}catch(e){}}
function listen(){const R=window.SpeechRecognition||window.webkitSpeechRecognition;if(!R)return;
  const r=new R();r.lang=REC[$('lang').value];
  r.onresult=e=>{if(YES.test(e.results[0][0].transcript))took();};
  try{r.start();}catch(e){}}
function startAlarm(){tries=0;due=true;ring();}
function ring(){
  if(!due)return;
  if(tries>=3){due=false;act('/missed','Your family and the nurse have been told.');return;}
  beep();say(tries===0?'remind':'again');setTimeout(listen,6000);
  tries++;timer=setTimeout(ring,15000);
}
function took(){due=false;clearTimeout(timer);act('/took','Thank you. Your family has been told.');}
setInterval(()=>{const n=new Date();
  const t=('0'+n.getHours()).slice(-2)+':'+('0'+n.getMinutes()).slice(-2);
  if(DOSES.includes(t)&&fired!==t){fired=t;startAlarm();}},15000);
</script></body></html>"""


def reply(code, body, ctype="application/json"):
    return {"statusCode": code, "headers": {"Content-Type": ctype + "; charset=utf-8"}, "body": body}


def notify(env_name, subject, message):
    arn = os.environ.get(env_name)
    if arn:
        sns.publish(TopicArn=arn, Subject=subject[:100], Message=message)


def lambda_handler(event, context):
    http = event.get("requestContext", {}).get("http", {})
    method, path = http.get("method"), event.get("rawPath", "/")
    params = event.get("queryStringParameters") or {}

    if method == "GET" and path == "/":
        return reply(200, PAGE, "text/html")

    if method == "GET" and path == "/speak":
        lang = params.get("lang", "en")
        text = TEXT.get((lang, params.get("kind", "explain")))
        if not text:
            return reply(400, json.dumps({"error": "bad lang or kind"}))
        audio = ""
        if lang in LANG:  # Kannada is read by the browser instead
            raw = polly.synthesize_speech(
                Text=text, OutputFormat="mp3", VoiceId="Aditi", LanguageCode=LANG[lang]
            )["AudioStream"].read()
            audio = base64.b64encode(raw).decode()
        return reply(200, json.dumps({"text": text, "audio": audio}))

    if method == "POST" and path == "/took":
        notify("FAMILY_TOPIC_ARN", f"{PATIENT} took the dose",
               f"{PATIENT} (bed {BED}) confirmed the scheduled dose.")
        return reply(200, json.dumps({"ok": True}))

    if method == "POST" and path == "/missed":
        msg = f"{PATIENT} (bed {BED}) did not confirm the scheduled dose after 3 reminders. Please check."
        notify("NURSE_TOPIC_ARN", f"Missed dose - bed {BED}", msg)
        notify("FAMILY_TOPIC_ARN", f"Missed dose - {PATIENT}", msg)
        return reply(200, json.dumps({"ok": True}))

    if method == "POST" and path == "/call":
        notify("NURSE_TOPIC_ARN", f"Patient call - bed {BED}",
               f"{PATIENT} (bed {BED}) is asking for a nurse.")
        return reply(200, json.dumps({"ok": True}))

    return reply(404, json.dumps({"error": "not found"}))
