#!/usr/bin/env python3
"""Query NVD for all CVEs of a project (no CWE filter), with paging.
Usage: nvd_query_all.py <out-dir> <project>..."""
import json, sys, time, urllib.request, urllib.parse, os
out = sys.argv[1]
for p in sys.argv[2:]:
    vulns, start, total = [], 0, None
    while total is None or start < total:
        url = "https://services.nvd.nist.gov/rest/json/cves/2.0?" + urllib.parse.urlencode(
            {"keywordSearch": p, "resultsPerPage": 500, "startIndex": start})
        data = None
        for attempt in range(6):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "research-script"})
                data = json.load(urllib.request.urlopen(req, timeout=90)); break
            except Exception as e:
                print(p, "retry", e); time.sleep(10)
        if data is None:
            print(p, "FAILED at", start); break
        total = data["totalResults"]; vulns += data["vulnerabilities"]; start += 500
        time.sleep(7)
    json.dump({"totalResults": total, "vulnerabilities": vulns}, open(os.path.join(out, p + ".json"), "w"))
    print(p, "total", total, "fetched", len(vulns))
