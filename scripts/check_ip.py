import argparse
import sys

import requests


IPINFO_URL = "https://ipinfo.io/json"


def get_ip_info(proxy: str | None = None, timeout: int = 20) -> dict:
    proxies = None
    if proxy:
        proxies = {
            "http": proxy,
            "https": proxy,
        }

    response = requests.get(IPINFO_URL, proxies=proxies, timeout=timeout)
    response.raise_for_status()
    return response.json()


def print_result(label: str, info: dict) -> None:
    print(f"[{label}]")
    print(f"IP: {info.get('ip', '-')}")
    print(f"País: {info.get('country', '-')}")
    print(f"Región: {info.get('region', '-')}")
    print(f"Ciudad: {info.get('city', '-')}")
    print(f"ASN/Org: {info.get('org', '-')}")
    print(f"Ubicación: {info.get('loc', '-')}")
    print("")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Muestra la IP pública y geolocalización, directo o usando proxy."
    )
    parser.add_argument(
        "--proxy",
        help="Proxy opcional, por ejemplo socks5://127.0.0.1:1080 o http://host:puerto",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=20,
        help="Timeout en segundos para la consulta.",
    )
    args = parser.parse_args()

    try:
        info = get_ip_info(proxy=args.proxy, timeout=args.timeout)
        print_result("RESULTADO", info)
        return 0
    except requests.RequestException as exc:
        print(f"Error consultando IP pública: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
