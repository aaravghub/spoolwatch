"""MakerWorld links. Details of a model are public; its print file needs a signed-in Bambu account, so the owner of the
dashboard signs in once with a code sent to their email. No password is asked for or kept, and nothing here works around
MakerWorld's checks: when it wants a person, the page says so and offers the upload instead."""
import json, os, re, time, urllib.error, urllib.parse, urllib.request

API = "https://api.bambulab.com/v1/"
MAX = 500 << 20


class SignIn(Exception): """MakerWorld needs a signed-in account for this."""


def _call(path, body=None, token=None):
    h = {"User-Agent": "Spoolwatch", "Accept": "application/json", "Content-Type": "application/json"}
    if token: h["Authorization"] = "Bearer " + token
    r = urllib.request.Request(API + path, None if body is None else json.dumps(body).encode(), h)
    try:
        with urllib.request.urlopen(r, timeout=20) as x: return json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read(4000).decode("utf-8", "ignore")
        if e.code in (418, 429) or "cloudflare" in raw.lower() or "captcha" in raw.lower():
            raise ValueError("MakerWorld wants to check that you are a person. Open the link, download the 3MF there and upload it here.")
        try: why = json.loads(raw).get("error") or ""
        except (ValueError, AttributeError): why = ""
        if token and e.code in (401, 403): raise SignIn(why or "MakerWorld refused the sign-in.")
        raise ValueError(f"MakerWorld said: {why}" if why else f"MakerWorld answered with error {e.code}.")
    except (OSError, json.JSONDecodeError):
        raise ValueError("MakerWorld could not be reached.")


def parse(text):
    m = re.search(r"makerworld\.com(?:\.cn)?/(?:[A-Za-z-]+/)?models/(\d+)", text)
    if not m: raise ValueError("That is not a MakerWorld model link. It looks like makerworld.com/en/models/12345.")
    p = re.search(r"profileId-(\d+)", text)
    return int(m[1]), int(p[1]) if p else None


def details(text):
    design, wanted = parse(text); d = _call(f"design-service/design/{design}")
    if not d.get("instances"): raise ValueError("That model has no print profile on MakerWorld.")
    first = next((i["id"] for i in d["instances"] if wanted in (i["id"], i.get("profileId"))), d.get("defaultInstanceId"))
    return {"design": design, "title": d.get("title", ""), "cover": d.get("coverUrl", ""), "by": (d.get("designCreator") or {}).get("name", ""),
            "licence": d.get("license", ""), "chosen": first,
            "profiles": [{"id": i["id"], "title": i.get("title", ""), "minutes": round((i.get("prediction") or 0) / 60),
                          "grams": i.get("weight") or 0, "colours": i.get("materialColorCnt") or 1} for i in d["instances"][:40]]}


class Account:
    def __init__(self, folder): self.file = os.path.join(folder, "makerworld.json")

    def token(self):
        try:
            with open(self.file) as f: j = json.load(f)
        except (OSError, ValueError): return None
        return j["token"] if j["until"] > time.time() else None

    def code(self, email):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): raise ValueError("Type the email address of your Bambu account.")
        _call("user-service/user/sendemail/code", {"email": email, "type": "codeLogin"})

    def sign_in(self, email, code):
        j = _call("user-service/user/login", {"account": email, "code": code})
        if not j.get("accessToken"): raise ValueError("Bambu did not accept that code. Ask for a new one.")
        with open(os.open(self.file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump({"token": j["accessToken"], "until": time.time() + (j.get("expiresIn") or 7776000) - 3600}, f)

    def sign_out(self):
        if os.path.exists(self.file): os.remove(self.file)

    def download(self, instance, dest):
        token = self.token()
        if not token: raise SignIn("Sign in to MakerWorld first.")
        j = _call(f"design-service/instance/{int(instance)}/f3mf?type=download", token=token)
        u = urllib.parse.urlparse(j.get("url", ""))
        if u.scheme != "https" or not (u.hostname or "").endswith((".bblmw.com", ".bambulab.com", ".amazonaws.com")):
            raise ValueError("MakerWorld did not give a download address.")
        try:
            # the file address is already signed: the account token stays out of this request
            with urllib.request.urlopen(urllib.request.Request(u.geturl(), headers={"User-Agent": "Spoolwatch"}), timeout=60) as x, open(dest, "wb") as f:
                size = 0
                while chunk := x.read(1 << 16):
                    size += len(chunk)
                    if size > MAX: raise ValueError("That file is too large.")
                    f.write(chunk)
        except OSError:
            raise ValueError("The download from MakerWorld stopped. Try again.")
