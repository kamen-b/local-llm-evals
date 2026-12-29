def parse_gnmap(text):
    res = {}
    for line in text.splitlines():
        if not line.startswith("Host:") or "Ports:" not in line:
            continue
        ip = line.split()[1]
        ports_part = line.split("Ports:", 1)[1].split("\t")[0]
        found = []
        for entry in ports_part.split(","):
            f = entry.strip().split("/")
            if len(f) >= 5 and f[1] == "open":
                found.append((int(f[0]), f[2], f[4]))
        if found:
            res.setdefault(ip, []).extend(found)
            res[ip].sort()
    return res
