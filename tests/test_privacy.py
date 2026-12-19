import pandas as pd, pytest
import nikasham as nk
from nikasham.privacy.detect import luhn, verhoeff, iban_ok
from nikasham.privacy import regions


def test_validators():
    assert luhn("4111 1111 1111 1111") and not luhn("4111 1111 1111 1112")
    assert iban_ok("GB82 WEST 1234 5698 7654 32") and not iban_ok("GB82 WEST 1234 5698 7654 33")
    df = nk.datasets.sample_customers(5, dirty=False)
    assert all(verhoeff(a) for a in df.aadhaar_number)


def test_detection_by_value_and_name(df):
    det = {d.column: d for d in nk.scan_pii(df)}
    assert det["email"].entity == "EMAIL" and det["credit_card"].entity == "CREDIT_CARD"
    assert det["aadhaar_number"].entity == "IN_AADHAAR" and det["diagnosis"].special
    assert det["full_name"].method == "name" and "customer_id" not in det and "monthly_spend" not in det


def test_masked_values_count_as_protected(df):
    out = nk.mask(df, {"email": "partial", "credit_card": "partial", "phone": "hash"})
    det = {d.column: d for d in nk.scan_pii(out)}
    assert det["email"].protection == "masked" and det["phone"].protection == "hashed"
    assert "@" in out.email[0] and out.email[0].split("@")[0].endswith("***")


def test_mask_strategies_and_auto_protect(df):
    out = nk.protect(df, salt="s3cret")
    rep = nk.run(out, nk.Suite("t", governance=None), regions=["EU"], storage_region="DE")
    protect = [r for r in rep.results if r.rule_id == "gdpr.protect"][0]
    assert protect.passed, protect.message
    a, b = nk.mask(df, ["phone"], strategy="tokenize", salt="x"), nk.mask(df, ["phone"], strategy="tokenize", salt="x")
    assert a.phone.equals(b.phone) and a.phone.dropna().str.startswith("tok_").all()   # deterministic
    assert nk.mask(df, {"email": "drop"}).columns.str.contains("email").sum() == 0


def test_region_mapping():
    assert regions.to_area("eu-west-1") == "EU" and regions.to_area("eastus") == "US" and regions.to_area("uksouth") == "GB"
    assert regions.to_area("centralindia") == "IN" and regions.to_area("DE") == "EU" and regions.to_area("mars-1") is None


def test_all_packs_load_and_select_by_region():
    assert set(nk.available_packs()) == {"ccpa", "dpdp", "gdpr", "hipaa", "lgpd", "pdpa_sg", "pipeda", "uk_gdpr"}
    pick = lambda r: [p.id for p in nk.packs_for_regions(r)]
    assert pick(["DE"]) == ["gdpr"] and pick(["IN"]) == ["dpdp"] and pick(["US-CA"]) == ["ccpa"] and pick(["GB"]) == ["uk_gdpr"]
    assert sorted(pick(["EU", "IN", "BR"])) == ["dpdp", "gdpr", "lgpd"]


def test_cross_border_rules(df):
    def transfer(region, pack="gdpr", **meta):
        rep = nk.run(df, nk.Suite("t", governance=None), policies=[pack], storage_region=region, metadata={**meta})
        return [r for r in rep.results if r.rule_id == f"{pack}.transfer"][0]
    assert transfer("eu-west-1").passed and transfer("westeurope").passed
    us = transfer("us-east-1"); assert not us.passed and "Data Privacy Framework" in us.message
    assert transfer("us-east-1", transfer_safeguards=["SCC"]).passed
    assert not transfer("ap-southeast-1").passed and not transfer(None).passed
    assert transfer("ap-south-1", pack="pdpa_sg").passed is False and transfer("SG", pack="pdpa_sg").passed


def test_special_category_and_minors(report):
    by = {r.rule_id: r for r in report.results}
    assert by["gdpr.special_categories"].severity == "critical" and not by["gdpr.special_categories"].passed
    assert by["gdpr.children"].details["minors"] == 5 and by["dpdp.children"].details["minors"] == 6


def test_custom_pack_dict(df):
    pack = {"id": "acme", "name": "ACME policy", "short": "ACME", "applies_to": ["ZZ"],
            "checks": [{"id": "pii", "type": "protect", "title": "No raw contact data", "categories": ["contact"], "severity": "high"}]}
    rep = nk.run(df, nk.Suite("t", governance=None), policies=[pack])
    assert [r.rule_id for r in rep.results] == ["acme.pii"] and not rep.results[0].passed
