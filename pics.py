import os
import time
import requests
from urllib.parse import urlparse, unquote

URLS_FILE = "urls.txt"
OUT_DIR = "teamsnap_fullsize"

# OPTIONAL:
# If the download returns 403/401 because TeamSnap requires auth on these GCS objects,
# paste your browser cookie header string below, same way we discussed earlier.
# If they're public, leave this "" and it'll still work.
RAW_COOKIE = ""  # e.g. 'teamsnap_session=abc123; ...'

def cookie_header_to_dict(raw_cookie_header):
    """
    Turn a 'name=value; name2=value2; ...' string into {name: value, ...}
    """
    cookies = {}
    if not raw_cookie_header.strip():
        return cookies
    parts = [p.strip() for p in raw_cookie_header.split(";")]
    for part in parts:
        if "=" in part:
            name, value = part.split("=", 1)
            cookies[name.strip()] = value.strip()
    return cookies

def make_original_url(u):
    """
    Take a thumbnail URL like:
    https://storage.googleapis.com/ts_assets_prod-user_files/130622616/thumb/20251004_RVP-0011.jpg
    and return:
    https://storage.googleapis.com/ts_assets_prod-user_files/130622616/original/20251004_RVP-0011.jpg
    If it doesn't match the user_files/thumb pattern, return None so we can skip it.
    """
    # We only care about user_files with /thumb/
    marker = "/ts_assets_prod-user_files/"
    if marker not in u:
        return None
    # safety: must have /thumb/ segment
    parts = u.split("/")
    # example parts:
    # ['https:', '', 'storage.googleapis.com', 'ts_assets_prod-user_files', '130622616', 'thumb', '20251004_RVP-0011.jpg']
    try:
        idx = parts.index("thumb")
    except ValueError:
        return None
    parts[idx] = "original"
    return "/".join(parts)

def filename_from_url(u):
    """
    Get a clean filename from the URL path, decode %20, etc.
    """
    path = urlparse(u).path
    base = os.path.basename(path)
    base = unquote(base)
    if not base:
        base = "file"
    return base

def ensure_unique_path(folder, fname):
    """
    Avoid clobbering files. Append (2), (3), ... if needed.
    """
    base, ext = os.path.splitext(fname)
    candidate = fname
    i = 2
    while os.path.exists(os.path.join(folder, candidate)):
        candidate = f"{base} ({i}){ext}"
        i += 1
    return os.path.join(folder, candidate)

def main():
    # prep output dir
    os.makedirs(OUT_DIR, exist_ok=True)

    # read all URLs from file
    with open(URLS_FILE, "r", encoding="utf-8") as f:
        raw_urls = [line.strip() for line in f if line.strip()]

    # build list of fullsize/original URLs
    original_urls = []
    for u in raw_urls:
        full_u = make_original_url(u)
        if full_u:
            original_urls.append(full_u)

    # dedupe while preserving order
    seen = set()
    deduped = []
    for u in original_urls:
        if u not in seen:
            deduped.append(u)
            seen.add(u)

    # prep requests session
    sess = requests.Session()
    sess.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome Safari"
        ),
        "Referer": "https://go.teamsnap.com/",
    })
    if RAW_COOKIE:
        sess.cookies.update(cookie_header_to_dict(RAW_COOKIE))

    # download each original
    for u in deduped:
        fname = filename_from_url(u)
        save_path = ensure_unique_path(OUT_DIR, fname)

        print(f"Downloading {u} -> {os.path.basename(save_path)}")
        r = sess.get(u)
        if r.status_code == 200:
            with open(save_path, "wb") as imgf:
                imgf.write(r.content)
        else:
            print(f"!! HTTP {r.status_code} for {u} (skipped)")

        # tiny pause so we don't hammer storage
        time.sleep(0.25)

    print("All done. Check the 'teamsnap_fullsize' folder.")

if __name__ == "__main__":
    main()
