def parse_ports(spec: str) -> list[int]:
    out = set()
    for item in spec.split(","):
        item = item.strip()
        if not item:
            raise ValueError("empty item")
        lo, sep, hi = item.partition("-")
        if not lo.strip().isdigit() or (sep and not hi.strip().isdigit()):
            raise ValueError(f"bad item {item!r}")
        a = int(lo); b = int(hi) if sep else a
        if not (1 <= a <= 65535 and 1 <= b <= 65535) or a > b:
            raise ValueError(f"bad range {item!r}")
        out.update(range(a, b + 1))
    return sorted(out)
