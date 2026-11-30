import json, sys, time, urllib.request, urllib.parse, re, os
out = sys.argv[1]
projects = sys.argv[2:]
for p in projects:
    url = "https://services.nvd.nist.gov/rest/json/cves/2.0?" + urllib.parse.urlencode(
        {"cweId": "CWE-476", "keywordSearch": p, "resultsPerPage": 200})
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-script"})
            data = json.load(urllib.request.urlopen(req, timeout=60))
            break
        except Exception as e:
            time.sleep(8); data = None
    if data is None:
        print(p, "FAILED"); continue
    json.dump(data, open(os.path.join(out, p.replace(" ", "_") + ".json"), "w"))
    rows = []
    for v in data.get("vulnerabilities", []):
        c = v["cve"]
        commits = sorted({r["url"] for r in c.get("references", [])
                          if re.search(r"github\.com/[^/]+/[^/]+/commit/[0-9a-f]{7,40}", r["url"])})
        if commits:
            rows.append((c["id"], commits))
    print(f"{p}: total={data.get('totalResults')} with_github_commit={len(rows)}")
    time.sleep(7)
