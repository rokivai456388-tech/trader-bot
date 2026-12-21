from flask import Flask, request, jsonify
import asyncio
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import binascii
import aiohttp
import requests
import json
import os
import time
import like_pb2
import like_count_pb2
import uid_generator_pb2
import threading
import urllib3
import random

# -------------------------------
# API KEY & TOKEN AUTO-GEN CONFIG
# -------------------------------
API_KEY = os.getenv("API_KEY", "MASTER")
WRONG_KEY_RESPONSE = {
    "error": "I DEFINATELY FUCK YOU SO GO AND BUILD YOUR SELF AN API",
    "credits": "@BOT_MASTER_BANGLA"
}

TOKEN_API_URL = os.getenv("TOKEN_API_URL", "http://168.220.88.145:5000/api/jwt")
AUTO_REFRESH_SECONDS = int(os.getenv("AUTO_REFRESH_SECONDS", "21600"))  # 6 hours
REGEN_WHEN_EMPTY_OR_EXPIRED = True

token_regen_lock = threading.Lock()
last_token_regen_time = {}
# -------------------------------

# Configuration
TOKEN_BATCH_SIZE = 225
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Global State for Batch Management
current_batch_indices = {}
batch_indices_lock = threading.Lock()


def normalize_server_name(server_name: str) -> str:
    return (server_name or "BD").strip().upper()


def get_accounts_file_path(server_name: str) -> str:
    srv = normalize_server_name(server_name).lower()
    env_key = f"ACCOUNTS_FILE_{srv.upper()}"
    return os.getenv(env_key, f"accounts_{srv}.json")


def get_token_file_path(server_name: str) -> str:
    srv = normalize_server_name(server_name).lower()
    env_key = f"TOKEN_FILE_{srv.upper()}"
    return os.getenv(env_key, f"token_{srv}.json")


def load_accounts_from_file(file_path: str) -> list[tuple[str, str]]:
    if not os.path.exists(file_path):
        print(f"[AutoToken] Accounts file not found: {file_path}")
        return []

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"[AutoToken] Failed to read {file_path}: {e}")
        return []

    if not isinstance(data, list):
        print(f"[AutoToken] {file_path} must contain a JSON list.")
        return []

    accounts = []
    for item in data:
        if isinstance(item, dict):
            uid = str(item.get("uid", "")).strip()
            password = str(item.get("password", "")).strip()
            if uid and password:
                accounts.append((uid, password))
    return accounts


def fetch_single_token(uid: str, password: str, timeout: int = 15) -> str | None:
    try:
        resp = requests.get(
            TOKEN_API_URL,
            params={"uid": uid, "password": password},
            timeout=timeout
        )
        resp.raise_for_status()
        payload = resp.json()
        token = payload.get("token")
        if payload.get("status") == "success" and token:
            return token
        print(f"[AutoToken] No token for UID {uid}: {payload}")
        return None
    except Exception as e:
        print(f"[AutoToken] Error fetching token for UID {uid}: {e}")
        return None


def generate_tokens_from_accounts(server_name: str = "BD", force: bool = False) -> list[dict]:
    srv = normalize_server_name(server_name)
    accounts_path = get_accounts_file_path(srv)
    output_path = get_token_file_path(srv)
    now = time.time()

    with token_regen_lock:
        last_time = last_token_regen_time.get(output_path, 0)
        if not force and AUTO_REFRESH_SECONDS > 0 and (now - last_time) < AUTO_REFRESH_SECONDS:
            return load_tokens(srv, auto_generate=False)

        accounts = load_accounts_from_file(accounts_path)
        if not accounts:
            print(f"[AutoToken] No accounts available in {accounts_path} to generate tokens for {srv}.")
            return []

        print(f"[AutoToken] Generating tokens from {accounts_path} ({len(accounts)} accounts) -> {output_path}...")
        generated = []
        for idx, (uid, password) in enumerate(accounts, start=1):
            token = fetch_single_token(uid, password)
            if token:
                generated.append({"token": token})
            print(f"[AutoToken] Progress: {idx}/{len(accounts)} | Success so far: {len(generated)}")

        if generated:
            out_dir = os.path.dirname(output_path)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(generated, f, indent=2, ensure_ascii=False)
            last_token_regen_time[output_path] = time.time()
            print(f"[AutoToken] Saved {len(generated)} tokens to {output_path}.")
        else:
            print(f"[AutoToken] Warning: 0 tokens generated for {srv}.")

        return generated


def get_next_batch_tokens(server_name, all_tokens):
    if not all_tokens:
        return []

    total_tokens = len(all_tokens)

    if total_tokens <= TOKEN_BATCH_SIZE:
        return all_tokens

    with batch_indices_lock:
        if server_name not in current_batch_indices:
            current_batch_indices[server_name] = 0

        current_index = current_batch_indices[server_name]

        start_index = current_index
        end_index = start_index + TOKEN_BATCH_SIZE

        if end_index > total_tokens:
            remaining = end_index - total_tokens
            batch_tokens = all_tokens[start_index:total_tokens] + all_tokens[0:remaining]
        else:
            batch_tokens = all_tokens[start_index:end_index]

        next_index = (current_index + TOKEN_BATCH_SIZE) % total_tokens
        current_batch_indices[server_name] = next_index

        return batch_tokens


def get_random_batch_tokens(server_name, all_tokens):
    if not all_tokens:
        return []

    total_tokens = len(all_tokens)

    if total_tokens <= TOKEN_BATCH_SIZE:
        return all_tokens.copy()

    return random.sample(all_tokens, TOKEN_BATCH_SIZE)


def load_tokens(server_name, for_visit=False, auto_generate=True):
    srv = normalize_server_name(server_name)
    path = get_token_file_path(srv)
    tokens = []

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list) and all(isinstance(t, dict) and "token" in t for t in data):
                tokens = data
            else:
                print(f"Warning: Token file {path} is not in the expected format.")
    except FileNotFoundError:
        print(f"Warning: Token file {path} not found.")
    except json.JSONDecodeError:
        print(f"Warning: Token file {path} contains invalid JSON.")

    should_regen = False
    if auto_generate and REGEN_WHEN_EMPTY_OR_EXPIRED:
        if not tokens:
            should_regen = True
        elif AUTO_REFRESH_SECONDS > 0:
            last_time = last_token_regen_time.get(path, 0)
            if last_time == 0 and os.path.exists(path):
                last_time = os.path.getmtime(path)
                last_token_regen_time[path] = last_time
            if (time.time() - last_time) >= AUTO_REFRESH_SECONDS:
                should_regen = True

    if should_regen:
        regen_tokens = generate_tokens_from_accounts(srv, force=False)
        if regen_tokens:
            tokens = regen_tokens

    print(f"Loaded {len(tokens)} tokens from {path} for server {srv}")
    return tokens


def encrypt_message(plaintext):
    key = b'4>!?DMF*4U+:T$.4'
    iv = b'tru1*eN!tIC.b}j~'
    cipher = AES.new(key, AES.MODE_CBC, iv)
    padded_message = pad(plaintext, AES.block_size)
    encrypted_message = cipher.encrypt(padded_message)
    return binascii.hexlify(encrypted_message).decode('utf-8')


def create_protobuf_message(user_id, region):
    message = like_pb2.like()
    message.uid = int(user_id)
    message.region = region
    return message.SerializeToString()


def create_protobuf_for_profile_check(uid):
    message = uid_generator_pb2.uid_generator()
    message.krishna_ = int(uid)
    message.teamXdarks = 1
    return message.SerializeToString()


def enc_profile_check_payload(uid):
    protobuf_data = create_protobuf_for_profile_check(uid)
    encrypted_uid = encrypt_message(protobuf_data)
    return encrypted_uid


async def send_single_like_request(encrypted_like_payload, token_dict, url):
    edata = bytes.fromhex(encrypted_like_payload)
    token_value = token_dict.get("token", "")
    if not token_value:
        print("Warning: send_single_like_request received an empty or invalid token_dict.")
        return 999

    headers = {
        'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
        'Connection': "Keep-Alive",
        'Accept-Encoding': "gzip",
        'Authorization': f"Bearer {token_value}",
        'Content-Type': "application/x-www-form-urlencoded",
        'Expect': "100-continue",
        'X-Unity-Version': "2018.4.11f1",
        'X-GA': "v1 1",
        'ReleaseVersion': "OB56"
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=edata, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status != 200:
                    print(f"Like request failed for token {token_value[:10]}... with status: {response.status}")
                return response.status
    except asyncio.TimeoutError:
        print(f"Like request timed out for token {token_value[:10]}...")
        return 998
    except Exception as e:
        print(f"Exception in send_single_like_request for token {token_value[:10]}...: {e}")
        return 997


async def send_likes_with_token_batch(uid, server_region_for_like_proto, like_api_url, token_batch_to_use):
    if not token_batch_to_use:
        print("No tokens provided in the batch to send_likes_with_token_batch.")
        return []

    like_protobuf_payload = create_protobuf_message(uid, server_region_for_like_proto)
    encrypted_like_payload = encrypt_message(like_protobuf_payload)

    tasks = []
    for token_dict_for_request in token_batch_to_use:
        tasks.append(send_single_like_request(encrypted_like_payload, token_dict_for_request, like_api_url))

    results = await asyncio.gather(*tasks, return_exceptions=True)

    successful_sends = sum(1 for r in results if isinstance(r, int) and r == 200)
    failed_sends = len(token_batch_to_use) - successful_sends
    print(f"Attempted {len(token_batch_to_use)} like sends from batch. Successful: {successful_sends}, Failed/Error: {failed_sends}")
    return results


def make_profile_check_request(encrypted_profile_payload, server_name, token_dict):
    token_value = token_dict.get("token", "")
    if not token_value:
        print("Warning: make_profile_check_request received an empty token_dict.")
        return None

    if server_name == "IND":
        url = "https://client.ind.freefiremobile.com/GetPlayerPersonalShow"
    elif server_name in {"BR", "US", "SAC", "NA"}:
        url = "https://client.us.freefiremobile.com/GetPlayerPersonalShow"
    else:
        url = "https://clientbp.ppmainecoonghj.com/GetPlayerPersonalShow"

    edata = bytes.fromhex(encrypted_profile_payload)
    headers = {
        'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 9; ASUS_Z01QD Build/PI)",
        'Connection': "Keep-Alive",
        'Accept-Encoding': "gzip",
        'Authorization': f"Bearer {token_value}",
        'Content-Type': "application/x-www-form-urlencoded",
        'Expect': "100-continue",
        'X-Unity-Version': "2018.4.11f1",
        'X-GA': "v1 1",
        'ReleaseVersion': "OB56"
    }
    try:
        response = requests.post(url, data=edata, headers=headers, verify=False, timeout=10)
        response.raise_for_status()
        binary_data = response.content
        decoded_info = decode_protobuf_profile_info(binary_data)
        return decoded_info
    except requests.exceptions.HTTPError as e:
        print(f"HTTP error in make_profile_check_request for token {token_value[:10]}...: {e.response.status_code} - {e.response.text[:100]}")
    except requests.exceptions.RequestException as e:
        print(f"Request error in make_profile_check_request for token {token_value[:10]}...: {e}")
    except Exception as e:
        print(f"Unexpected error in make_profile_check_request for token {token_value[:10]}... processing response: {e}")
    return None


def decode_protobuf_profile_info(binary_data):
    try:
        items = like_count_pb2.Info()
        items.ParseFromString(binary_data)
        return items
    except Exception as e:
        print(f"Error decoding Protobuf profile data: {e}")
        return None


app = Flask(__name__)


INDEX_HTML = """<!doctype html>
<html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Like Sender</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0f1420;color:#e8ecf5;font-family:system-ui,sans-serif;padding:16px}
.card{width:100%;max-width:420px;background:#1a2133;border-radius:16px;padding:24px;box-shadow:0 10px 40px #0008}
h1{margin:0 0 4px;font-size:22px}p.sub{margin:0 0 20px;color:#8b95ad;font-size:13px}
label{display:block;font-size:12px;color:#8b95ad;margin:12px 0 4px}
input,select{width:100%;padding:12px;border-radius:10px;border:1px solid #2c3652;background:#10162a;color:#fff;font-size:15px}
button{width:100%;margin-top:18px;padding:13px;border:0;border-radius:10px;background:#4f7cff;color:#fff;font-size:16px;font-weight:600;cursor:pointer}
button:disabled{opacity:.6}
#out{margin-top:18px;font-size:14px}.row{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #2c3652}
.ok{color:#4ade80}.warn{color:#fbbf24}.err{color:#f87171}
</style></head><body><div class="card">
<h1>Like Sender</h1><p class="sub">UID আর সার্ভার দিয়ে লাইক পাঠান</p>
<label>API Key</label><input id="key" type="password" placeholder="API key">
<label>Player UID</label><input id="uid" inputmode="numeric" placeholder="123456789">
<label>Server</label>
<select id="server"><option>BD</option><option>IND</option><option>BR</option><option>US</option><option>SAC</option><option>NA</option></select>
<button id="go">Send Likes</button><div id="out"></div></div>
<script>
const $=i=>document.getElementById(i);
$('key').value=localStorage.getItem('k')||'';
$('go').onclick=async()=>{
 const key=$('key').value.trim(),uid=$('uid').value.trim(),s=$('server').value,o=$('out');
 if(!key||!uid){o.innerHTML='<span class="err">API key ও UID দিন</span>';return}
 localStorage.setItem('k',key);$('go').disabled=true;o.textContent='পাঠানো হচ্ছে...';
 try{
  const r=await fetch('/like?'+new URLSearchParams({key,uid,server_name:s}));
  const d=await r.json();
  if(!r.ok){o.innerHTML='<span class="err"></span>';o.firstChild.textContent=d.error||('Error '+r.status);return}
  const c=d.status==1?'ok':'warn';
  const rows=[['Nickname',d.PlayerNickname],['UID',d.UID],['Before',d.LikesbeforeCommand],['After',d.LikesafterCommand],['Likes added',d.LikesGivenByAPI]];
  o.innerHTML='';rows.forEach(([a,b])=>{const e=document.createElement('div');e.className='row';e.innerHTML='<span></span><b class="'+c+'"></b>';e.children[0].textContent=a;e.children[1].textContent=b;o.appendChild(e)});
 }catch(e){o.innerHTML='<span class="err">Network error</span>'}
 finally{$('go').disabled=false}
};
</script></body></html>"""


@app.route('/', methods=['GET'])
def index():
    return INDEX_HTML


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({"status": "ok", "service": "like-api"})


@app.route('/like', methods=['GET'])
def handle_requests():
    key = request.args.get('key')
    if key != API_KEY:
        return jsonify(WRONG_KEY_RESPONSE), 401

    uid_param = request.args.get("uid")
    server_name_param = normalize_server_name(request.args.get("server_name", ""))
    use_random = request.args.get("random", "false").lower() == "true"

    if not uid_param or not request.args.get("server_name"):
        return jsonify({
            "error": "UID and server_name are required",
            "credits": "@BOT_MASTER_BANGLA"
        }), 400

    all_available_tokens = load_tokens(server_name_param, for_visit=False, auto_generate=True)
    if not all_available_tokens:
        return jsonify({
            "error": f"No tokens loaded or token file invalid for server {server_name_param}.",
            "credits": "@BOT_MASTER_BANGLA"
        }), 500

    print(f"Total tokens available for {server_name_param}: {len(all_available_tokens)}")

    token_for_profile_check = all_available_tokens[0] if all_available_tokens else None
    if not token_for_profile_check:
        return jsonify({
            "error": f"Cannot get a token for profile check from {server_name_param}.",
            "credits": "@BOT_MASTER_BANGLA"
        }), 500

    if use_random:
        tokens_for_like_sending = get_random_batch_tokens(server_name_param, all_available_tokens)
        print(f"Using RANDOM batch selection for {server_name_param}")
    else:
        tokens_for_like_sending = get_next_batch_tokens(server_name_param, all_available_tokens)
        print(f"Using ROTATING batch selection for {server_name_param}")

    encrypted_player_uid_for_profile = enc_profile_check_payload(uid_param)

    before_info = make_profile_check_request(encrypted_player_uid_for_profile, server_name_param, token_for_profile_check)
    before_like_count = 0

    if before_info and hasattr(before_info, 'AccountInfo'):
        before_like_count = int(before_info.AccountInfo.Likes)
    else:
        print(f"Could not reliably fetch 'before' profile info for UID {uid_param} on {server_name_param}.")

    print(f"UID {uid_param} ({server_name_param}): Likes before = {before_like_count}")

    if server_name_param == "IND":
        like_api_url = "https://client.ind.freefiremobile.com/LikeProfile"
    elif server_name_param in {"BR", "US", "SAC", "NA"}:
        like_api_url = "https://client.us.freefiremobile.com/LikeProfile"
    else:
        like_api_url = "https://clientbp.ppmainecoonghj.com/LikeProfile"

    if tokens_for_like_sending:
        print(f"Using token batch for {server_name_param} (size {len(tokens_for_like_sending)}) to send likes.")
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(send_likes_with_token_batch(uid_param, server_name_param, like_api_url, tokens_for_like_sending))
        finally:
            loop.close()
    else:
        print(f"Skipping like sending for UID {uid_param} as no tokens available for like sending.")

    after_info = make_profile_check_request(encrypted_player_uid_for_profile, server_name_param, token_for_profile_check)
    after_like_count = before_like_count
    actual_player_uid_from_profile = int(uid_param)
    player_nickname_from_profile = "N/A"

    if after_info and hasattr(after_info, 'AccountInfo'):
        after_like_count = int(after_info.AccountInfo.Likes)
        actual_player_uid_from_profile = int(after_info.AccountInfo.UID)
        if after_info.AccountInfo.PlayerNickname:
            player_nickname_from_profile = str(after_info.AccountInfo.PlayerNickname)
        else:
            player_nickname_from_profile = "N/A"
    else:
        print(f"Could not reliably fetch 'after' profile info for UID {uid_param} on {server_name_param}.")

    print(f"UID {uid_param} ({server_name_param}): Likes after = {after_like_count}")

    likes_increment = after_like_count - before_like_count
    request_status = 1 if likes_increment > 0 else (2 if likes_increment == 0 else 3)

    response_data = {
        "LikesGivenByAPI": likes_increment,
        "LikesafterCommand": after_like_count,
        "LikesbeforeCommand": before_like_count,
        "PlayerNickname": player_nickname_from_profile,
        "UID": actual_player_uid_from_profile,
        "status": request_status,
        "Note": f"Used same token pool for profile check and {'random' if use_random else 'rotating'} batch of {len(tokens_for_like_sending)} tokens for like sending.",
        "credits": "@BOT_MASTER_BANGLA"
    }
    return jsonify(response_data)


@app.route('/token_info', methods=['GET'])
def token_info():
    key = request.args.get('key')
    if key != API_KEY:
        return jsonify(WRONG_KEY_RESPONSE), 401

    servers = ["IND", "BD", "BR", "US", "SAC", "NA"]
    info = {}

    for server in servers:
        regular_tokens = load_tokens(server, for_visit=False, auto_generate=False)
        info[server] = {
            "accounts_file": get_accounts_file_path(server),
            "token_file": get_token_file_path(server),
            "regular_tokens": len(regular_tokens),
            "visit_tokens": "Not used anymore (same as regular tokens)"
        }

    response = {
        "servers": info,
        "credits": "@BOT_MASTER_BANGLA"
    }
    return jsonify(response)


@app.route('/refresh_tokens', methods=['GET', 'POST'])
def refresh_tokens():
    key = request.args.get('key') or (request.get_json(silent=True) or {}).get('key')
    if key != API_KEY:
        return jsonify(WRONG_KEY_RESPONSE), 401

    server_name_param = normalize_server_name(
        request.args.get("server_name") or (request.get_json(silent=True) or {}).get("server_name") or "BD"
    )
    tokens = generate_tokens_from_accounts(server_name_param, force=True)
    return jsonify({
        "status": "success",
        "server_name": server_name_param,
        "accounts_file": get_accounts_file_path(server_name_param),
        "generated_tokens": len(tokens),
        "output_file": get_token_file_path(server_name_param)
    })


if __name__ == '__main__':
    port = int(os.getenv("PORT", "5000"))
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)