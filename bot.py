"""Dacity bot: writes one original post with Claude and publishes it to X.
Standard library only. Posts only: no replies, DMs, likes or follows.
Publishes only when the environment variable LIVE is exactly "true"."""
import base64, difflib, hashlib, hmac, json, os, re, secrets, sys, time
import urllib.error, urllib.parse, urllib.request

MODEL = "claude-sonnet-5-5"
HISTORY = "history.json"
SUFFIX = " $Dacity | 18+, unofficial, high risk, operator holds."
BANNED = re.compile(
    r"official|original|rockstar|take-?two|partner|listing|announc|moon|profit|"
    r"cash|money|rich|wealth|gain|earn|invest|buy|sell|hold|price|chart|market|"
    r"pump|gem\b|lambo|million|fomo|hurry|last chance|don.t miss|guarantee|"
    r"airdrop|giveaway|win\b|prize|\d|[@#$%€]|https?:|www\.|\.com", re.I)
PROMPT = """Write ONE short post for a clearly labeled bot account of an unofficial
fan memecoin inspired by a pink stunt plane in a GTA 6 trailer.
Audience: adult meme and game fans. Write a joke, a question or a creative prompt
about neon sunsets, palm trees, stunt planes or pink smoke.
No facts or news, no talk of money or trading, no numbers, links, hashtags,
mentions or cashtags. Maximum 160 characters. Reply with the post text only.
Make it clearly different from these earlier posts:
"""


def request(url, headers, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={**headers, "content-type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.load(res)
    except urllib.error.HTTPError as err:
        sys.exit(f"{url} returned {err.code}: {err.read().decode()[:500]}")


def generate(history):
    data = request(
        "https://api.anthropic.com/v1/messages",
        {"x-api-key": os.environ["ANTHROPIC_API_KEY"],
         "anthropic-version": "2023-06-01"},
        {"model": MODEL, "max_tokens": 2000, "messages": [
            {"role": "user", "content": PROMPT + "\n".join(history[-30:])}]})
    return "".join(b.get("text", "") for b in data["content"]
                   if b.get("type") == "text").strip().strip('"')


def acceptable(body, history):
    if not body or len(body) > 160 or "\n" in body or BANNED.search(body):
        return False
    return all(difflib.SequenceMatcher(None, body.lower(), old.lower()).ratio() < 0.7
               for old in history)


def oauth_header(url):
    enc = lambda s: urllib.parse.quote(s, safe="")
    params = {
        "oauth_consumer_key": os.environ["X_API_KEY"],
        "oauth_nonce": secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": os.environ["X_ACCESS_TOKEN"],
        "oauth_version": "1.0",
    }
    joined = "&".join(f"{enc(k)}={enc(v)}" for k, v in sorted(params.items()))
    base = "&".join(["POST", enc(url), enc(joined)])
    key = f"{enc(os.environ['X_API_SECRET'])}&{enc(os.environ['X_ACCESS_SECRET'])}"
    digest = hmac.new(key.encode(), base.encode(), hashlib.sha1).digest()
    params["oauth_signature"] = base64.b64encode(digest).decode()
    return "OAuth " + ", ".join(f'{enc(k)}="{enc(v)}"' for k, v in params.items())


def main():
    try:
        with open(HISTORY, encoding="utf-8") as f:
            history = json.load(f)
    except FileNotFoundError:
        history = []
    for _ in range(5):
        body = generate(history)
        if acceptable(body, history):
            break
        print("Rejected draft:", body)
    else:
        sys.exit("No draft passed the checks. Nothing posted.")
    post = body + SUFFIX
    print(post)
    if os.environ.get("LIVE") != "true":
        print("DRAFT MODE: not published.")
        return
    url = "https://api.x.com/2/tweets"
    request(url, {"authorization": oauth_header(url)}, {"text": post})
    history.append(body)
    with open(HISTORY, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=1)
    print("Published.")


if __name__ == "__main__":
    main()
