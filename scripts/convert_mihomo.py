#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mihomo classical → Xray / Sing-box / Geosite / v2rayNG / v2rayN
"""

import re
import sys
import json
from pathlib import Path


def parse_line(line: str):
    line = line.strip()
    if not line or line.startswith(("#", "//", ";")):
        return None

    # 去掉策略和 no-resolve
    line = re.split(r",\s*(PROXY|DIRECT|REJECT|no-resolve|FORCE-REMOTE-DNS)", line, flags=re.I)[0].strip()
    parts = [p.strip() for p in line.split(",", 1)]
    if len(parts) < 2:
        return None

    rule_type = parts[0].upper()
    value = parts[1].strip()

    if rule_type in ("DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN", "DOMAIN-REGEX"):
        return rule_type, value.lower() if rule_type != "DOMAIN-REGEX" else value
    elif rule_type in ("IP-CIDR", "IP-CIDR6"):
        return rule_type, value
    return None


def unique(seq):
    seen = set()
    return [x for x in seq if not (x in seen or seen.add(x))]


def convert(input_path: Path, output_dir: Path, prefix: str, outbound_tag: str = "low-quality"):
    domain_suffix, domain_keyword, domain_full, domain_regex = [], [], [], []
    ip_cidr, ip_cidr6 = [], []

    with open(input_path, "r", encoding="utf-8") as f:
        for line in f:
            parsed = parse_line(line)
            if not parsed:
                continue
            rtype, value = parsed
            if rtype == "DOMAIN-SUFFIX":
                domain_suffix.append(value)
            elif rtype == "DOMAIN-KEYWORD":
                domain_keyword.append(value)
            elif rtype == "DOMAIN":
                domain_full.append(value)
            elif rtype == "DOMAIN-REGEX":
                domain_regex.append(value)
            elif rtype == "IP-CIDR":
                ip_cidr.append(value)
            elif rtype == "IP-CIDR6":
                ip_cidr6.append(value)

    domain_suffix = unique(domain_suffix)
    domain_keyword = unique(domain_keyword)
    domain_full = unique(domain_full)
    domain_regex = unique(domain_regex)
    ip_cidr = unique(ip_cidr)
    ip_cidr6 = unique(ip_cidr6)

    output_dir.mkdir(parents=True, exist_ok=True)

    # ---------- Xray ----------
    xray_domains = (
        [f"domain:{d}" for d in domain_suffix] +
        [f"keyword:{k}" for k in domain_keyword] +
        [f"full:{f}" for f in domain_full] +
        [f"regexp:{r}" for r in domain_regex]
    )
    xray_rule = {
        "type": "field",
        "outboundTag": outbound_tag,
        "domain": xray_domains
    }
    if ip_cidr or ip_cidr6:
        xray_rule["ip"] = ip_cidr + ip_cidr6

    with open(output_dir / f"{prefix}_xray.json", "w", encoding="utf-8") as f:
        json.dump(xray_rule, f, indent=2, ensure_ascii=False)

    # ---------- Sing-box ----------
    singbox_rule = {"outbound": outbound_tag}
    if domain_suffix:
        singbox_rule["domain_suffix"] = domain_suffix
    if domain_keyword:
        singbox_rule["domain_keyword"] = domain_keyword
    if domain_full:
        singbox_rule["domain"] = domain_full
    if domain_regex:
        singbox_rule["domain_regex"] = domain_regex
    if ip_cidr or ip_cidr6:
        singbox_rule["ip_cidr"] = ip_cidr + ip_cidr6

    with open(output_dir / f"{prefix}_singbox.json", "w", encoding="utf-8") as f:
        json.dump(singbox_rule, f, indent=2, ensure_ascii=False)

    # ---------- Geosite ----------
    geosite_lines = [
        f"# Auto-generated from {input_path.name}",
        f"# Do not edit manually",
        ""
    ]
    geosite_lines.extend(domain_suffix)
    geosite_lines.extend(f"full:{f}" for f in domain_full)
    geosite_lines.extend(f"keyword:{k}" for k in domain_keyword)
    geosite_lines.extend(f"regexp:{r}" for r in domain_regex)

    with open(output_dir / f"{prefix}_geosite.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(geosite_lines) + "\n")

    # ---------- v2ray（换行分隔） ----------
    v2ray_lines = (
        [f"domain:{d}" for d in domain_suffix] +
        [f"keyword:{k}" for k in domain_keyword] +
        [f"full:{f}" for f in domain_full] +
        [f"regexp:{r}" for r in domain_regex]
    )
    with open(output_dir / f"{prefix}_v2ray.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(v2ray_lines) + "\n")

    # ---------- v2rayN（半角逗号分隔） ----------
    with open(output_dir / f"{prefix}_v2rayn.txt", "w", encoding="utf-8") as f:
        f.write(",".join(v2ray_lines) + "\n")

    print(f"Converted {input_path.name} → {prefix}_xray.json / _singbox.json / _geosite.txt / _v2rayng.txt / _v2rayn.txt")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python convert_mihomo.py <input.list> [prefix] [outbound_tag]")
        sys.exit(1)

    input_file = Path(sys.argv[1])
    prefix = sys.argv[2] if len(sys.argv) > 2 else input_file.stem
    outbound = sys.argv[3] if len(sys.argv) > 3 else "low-quality"
    output_dir = Path("generated")

    convert(input_file, output_dir, prefix, outbound)
