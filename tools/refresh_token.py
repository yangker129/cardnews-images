"""인스타 접속 토큰 자동 갱신 (매주 실행)
- 지금 토큰(IG_ACCESS_TOKEN)으로 60일짜리 새 토큰을 받아요(인스타 로그인 방식 토큰 · 앱 비밀키 불필요).
- 새 토큰을 GitHub 비밀값 IG_ACCESS_TOKEN에 다시 저장해요. 저장에는 비밀값 쓰기 권한 키(GH_SECRETS_TOKEN)가 필요해요.
- 결과는 token_status.txt에 남겨요(토큰 값은 절대 남기지 않아요).
"""
import os, sys, base64, datetime, requests

KST = datetime.timezone(datetime.timedelta(hours=9))
now = datetime.datetime.now(KST)
repo = os.environ["GITHUB_REPOSITORY"]
tok = os.environ.get("IG_ACCESS_TOKEN", "")
pat = os.environ.get("GH_SECRETS_TOKEN", "")


def status(line, ok):
    with open("token_status.txt", "w") as f:
        f.write(f"{'정상' if ok else '실패'} · {now:%Y-%m-%d %H:%M} KST · {line}\n")
    print(line)
    if not ok:
        sys.exit(1)


if not tok:
    status("IG_ACCESS_TOKEN 비밀값이 없어요", False)

r = requests.get("https://graph.instagram.com/refresh_access_token",
                 params={"grant_type": "ig_refresh_token", "access_token": tok}, timeout=60).json()
if "error" in r:
    e = r["error"]
    status(f"갱신 실패(#{e.get('code')}): {e.get('message')} — 토큰이 이미 만료됐으면 새 토큰을 직접 넣어 주세요", False)
new = r["access_token"]
print(f"::add-mask::{new}")
days = int(r.get("expires_in", 0)) // 86400
until = (now + datetime.timedelta(days=days)).strftime("%Y-%m-%d")

if not pat:
    status("GH_SECRETS_TOKEN 비밀값이 없어 새 토큰을 저장하지 못했어요(설정 안내 참고)", False)

from nacl import encoding, public
h = {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}
k = requests.get(f"https://api.github.com/repos/{repo}/actions/secrets/public-key", headers=h, timeout=30)
if k.status_code != 200:
    status(f"비밀값 저장 권한 확인 실패(HTTP {k.status_code}) — GH_SECRETS_TOKEN 권한(Secrets: Read and write)을 확인해 주세요", False)
k = k.json()
box = public.SealedBox(public.PublicKey(k["key"].encode(), encoding.Base64Encoder()))
enc = base64.b64encode(box.encrypt(new.encode())).decode()
p = requests.put(f"https://api.github.com/repos/{repo}/actions/secrets/IG_ACCESS_TOKEN", headers=h,
                 json={"encrypted_value": enc, "key_id": k["key_id"]}, timeout=30)
if p.status_code not in (201, 204):
    status(f"새 토큰 저장 실패(HTTP {p.status_code})", False)
status(f"토큰 갱신 완료 · {until}까지 유효(약 {days}일)", True)
