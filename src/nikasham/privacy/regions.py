"""Map storage / cloud regions to a legal area (EU, UK, US, IN, ...)."""
from __future__ import annotations

EEA = {"AT","BE","BG","HR","CY","CZ","DK","EE","FI","FR","DE","GR","HU","IE","IT","LV","LT","LU","MT","NL","PL","PT","RO","SK","SI","ES","SE","IS","LI","NO"}
_CLOUD = {  # exact cloud-region names -> country / area code
    "us-east-1":"US","us-east-2":"US","us-west-1":"US","us-west-2":"US","eastus":"US","eastus2":"US","westus":"US","westus2":"US","westus3":"US",
    "centralus":"US","northcentralus":"US","southcentralus":"US","westcentralus":"US",
    "eu-west-1":"IE","eu-west-2":"GB","eu-west-3":"FR","eu-central-1":"DE","eu-north-1":"SE","eu-south-1":"IT","eu-central-2":"CH",
    "westeurope":"NL","northeurope":"IE","francecentral":"FR","germanywestcentral":"DE","swedencentral":"SE","switzerlandnorth":"CH",
    "italynorth":"IT","polandcentral":"PL","norwayeast":"NO","spaincentral":"ES",
    "uksouth":"GB","ukwest":"GB","ap-south-1":"IN","ap-south-2":"IN","centralindia":"IN","southindia":"IN","westindia":"IN",
    "ap-southeast-1":"SG","southeastasia":"SG","ap-southeast-2":"AU","australiaeast":"AU","australiasoutheast":"AU",
    "ap-northeast-1":"JP","japaneast":"JP","japanwest":"JP","ap-northeast-2":"KR","koreacentral":"KR",
    "ca-central-1":"CA","canadacentral":"CA","canadaeast":"CA","sa-east-1":"BR","brazilsouth":"BR",
    "me-south-1":"BH","uaenorth":"AE","me-central-1":"AE","af-south-1":"ZA","southafricanorth":"ZA","ap-east-1":"HK","eastasia":"HK",
}
_PREFIX = [("us-", "US"), ("eu-", "EU"), ("ca-", "CA"), ("sa-", "BR")]

def to_country(region: str | None) -> str | None:
    if not region: return None
    r = region.strip()
    if r.upper() in ("EU", "EEA"): return "EU"
    if len(r) == 2: return "GB" if r.upper() == "UK" else r.upper()
    low = r.lower()
    if low in _CLOUD: return _CLOUD[low]
    for p, c in _PREFIX:
        if low.startswith(p): return c
    return None

def to_area(region: str | None) -> str | None:
    """'eu-west-1' -> 'EU' (EEA member), 'eastus' -> 'US', 'GB' -> 'GB', unknown -> None."""
    c = to_country(region)
    if c is None: return None
    return "EU" if c in EEA or c == "EU" else c
