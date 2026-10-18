"""Validate Modal result lookups without forwarding credentials to another origin."""

from urllib.parse import urljoin, urlsplit


def modal_result_url(endpoint: str, location: str) -> str:
    try:
        source = urlsplit(endpoint)
        target_url = urljoin(endpoint, location)
        target = urlsplit(target_url)
        valid = (
            source.scheme == target.scheme == "https"
            and source.hostname is not None
            and source.hostname.endswith(".modal.run")
            and target.hostname == source.hostname
            and target.port == source.port
            and target.path == source.path
            and bool(target.query)
            and not target.username
            and not target.password
            and not target.fragment
            and len(location) <= 8192
            and not any(char.isspace() or ord(char) < 32 for char in location)
        )
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("Modal result redirect rejected")
    return target_url
