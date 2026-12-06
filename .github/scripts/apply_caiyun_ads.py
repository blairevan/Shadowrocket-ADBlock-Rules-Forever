"""Retain narrowly scoped Caiyun Weather ad overrides when lazy configs are refreshed."""

from pathlib import Path
import re
import sys


MITM_HOSTS = (
    "ad.caiyunapp.com",
    "biz.cyapi.cn",
    "wrapper.cyapi.cn",
    "starplucker.cyapi.cn",
)
AD_REWRITES = (
    r"^https:\/\/ad\.caiyunapp\.com\/ - reject",
    r"^https:\/\/biz\.cyapi\.cn\/(?:p\/v1\/(?:entries|trial_card\/info|banner|popup|ad)|v[0-9]+\/(?:ad|ads|splash|popup|banner|promotion))(?:\?|$|\/) - reject-dict",
    r"^https:\/\/starplucker\.cyapi\.cn\/v[0-9]+\/(?:config\/cypage\/[^\/]+\/conditions|notification\/message_center|operation\/homefeatures|ad|ads|splash|banner|popup)(?:\?|$|\/) - reject-dict",
    r"^https:\/\/wrapper\.cyapi\.cn\/v[0-9]+\/(?:ad|ads|splash|popup|banner)(?:\?|$|\/) - reject-dict",
)
BEGIN = "# BEGIN Caiyun Weather ad overrides"
END = "# END Caiyun Weather ad overrides"


def append_overrides(body: str, rules: tuple[str, ...]) -> str:
    """Replace only our managed block at the end of [URL Rewrite] without disturbing earlier blocks."""
    pattern = rf"(?m)\n?^{re.escape(BEGIN)}\n.*?^{re.escape(END)}\n?"
    cleaned = re.sub(pattern, "\n", body, flags=re.DOTALL).rstrip("\n")
    block = BEGIN + "\n" + "\n".join(rules) + "\n" + END + "\n"
    if not cleaned:
        return block + "\n"
    return cleaned + "\n" + block + "\n"


def add_mitm_hosts(body: str) -> str:
    """Append required Caiyun MITM hosts while preserving existing hosts and certificate settings."""
    pattern = re.compile(r"(?m)^(hostname[ \t]*=[ \t]*)([^\r\n]*)$")
    matches = list(pattern.finditer(body))
    if len(matches) > 1:
        raise ValueError("multiple MITM hostname settings")
    if not matches:
        return body.rstrip("\n") + "\nhostname = " + ", ".join(MITM_HOSTS) + "\n"
    match = matches[0]
    hosts = [host.strip() for host in match[2].split(",") if host.strip()]
    for host in MITM_HOSTS:
        if "-" + host in hosts:
            raise ValueError(f"required MITM host is explicitly excluded: {host}")
        if host not in hosts:
            hosts.append(host)
    return body[:match.start()] + match[1] + ", ".join(hosts) + body[match.end():]


def patch_config(text: str) -> str:
    """Validate required sections and apply Caiyun Weather URL Rewrite and MITM overrides."""
    for section in ("URL Rewrite", "MITM"):
        pattern = re.compile(
            rf"(?ms)^(\[{re.escape(section)}\][ \t]*\n)(.*?)(?=^\[|\Z)"
        )
        matches = list(pattern.finditer(text))
        if len(matches) != 1:
            raise ValueError(f"expected exactly one [{section}] section")
        match = matches[0]
        body = match[2]
        if section == "URL Rewrite":
            body = append_overrides(body, AD_REWRITES)
        else:
            body = add_mitm_hosts(body)
        text = text[:match.start()] + match[1] + body + text[match.end():]
    return text


def main(arguments: list[str]) -> int:
    """Validate every input before updating any generated configuration."""
    if not arguments:
        print("usage: apply_caiyun_ads.py CONFIG [CONFIG ...]", file=sys.stderr)
        return 2
    try:
        updates = [(Path(name), patch_config(Path(name).read_text(encoding="utf-8"))) for name in arguments]
        for path, content in updates:
            path.write_text(content, encoding="utf-8")
    except (OSError, UnicodeError, ValueError) as error:
        print(f"Cannot apply Caiyun Weather ad overrides: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
