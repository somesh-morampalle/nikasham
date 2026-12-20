# AI readiness: check documents before they feed a chatbot

Company chatbots, copilots and RAG search answer from whatever documents you index. If those documents hold a customer's
Aadhaar number, a live password, last year's refund policy or a hidden instruction aimed at the model, the assistant can
repeat it to anyone who asks. `nk.check_documents()` reads the documents the way an index would, cuts them into chunks,
and tells you in plain English what must be fixed before they go in.

```python
import nikasham as nk

rep = nk.check_documents("knowledge_base/", regions=["IN", "EU"], metadata="nikasham-docs.yaml")
rep.todo()                         # every problem, worst first, with a fix
rep.ready_chunks(redact=True)      # what you can index today, personal data replaced by tags such as [EMAIL]
rep.export("ai_readiness")         # dashboard, Excel, csv, json, markdown
```

```bash
nikasham ai-ready knowledge_base/ --meta nikasham-docs.yaml --regions IN,EU \
    --fail-on-severity critical --ready-chunks ready.jsonl --redact --out ai_readiness
```

The report never contains document text or the values it found. It names the document, the chunk and the kind of problem.

## What it checks

| Check | Area | Default severity | What fails it |
|---|---|---|---|
| `doc_personal_data` | Privacy | high | Emails, phone numbers, Aadhaar, PAN, SSN, UK NI numbers, IBANs, card numbers and public IP addresses in the text, plus labelled fields such as `Date of birth:`, `Diagnosis:` or `Passport no:` |
| Country packs (`gdpr.ai_protect`, `dpdp.ai_protect`, ...) | Privacy | from the pack | The same findings, judged against each law's categories, with its article reference. Sensitive data (health, biometric, religion and similar) gets its own check |
| Pack transfer checks (`gdpr.transfer`, ...) | Privacy | from the pack | The AI index is stored somewhere the law does not allow without safeguards (`storage_region` in the collection metadata) |
| `doc_secrets` | Security | critical | Passwords, API keys, AWS, GitHub, Slack, Google and Stripe keys, private keys, tokens and connection strings with a password |
| `doc_prompt_injection` | Security | high | Text that tries to instruct the AI ("ignore previous instructions", "do not tell the user", chat-template tokens) and invisible characters that hide text from human readers |
| `doc_stale` | Quality | medium | Not reviewed in `max_age_days` (default 365), or past its `review_by` date |
| `doc_duplicates` | Quality | medium | Exact or near-duplicate chunks (85% alike or more). When two copies have dates, the older one is the one to retire |
| `doc_text_extracted` | Quality | high | Empty files, scanned PDFs with no text layer, unreadable characters |
| `doc_chunk_size` | Quality | low | Chunks under 20 or over 800 words, which retrieve badly |
| `doc_owner` | Governance | high | No named owner |
| `doc_classification` | Governance | medium | No classification label |
| `doc_access_level` | Governance | high | Labelled above what this assistant may show (`allowed`, default public and internal) |

Number patterns are confirmed before they count: card numbers pass the Luhn check, Aadhaar numbers the Verhoeff check and IBANs
their own check digits. Phone numbers need a country code or a word such as "phone" or "mobile" nearby, so order numbers and
dates are not mistaken for them. Private network addresses and version numbers are not counted as IP addresses, and
placeholders such as `password: <your-password>` are not counted as secrets.

## Documents and metadata

`source` can be a folder (read recursively; hidden folders are skipped), a file, a list of files, or a pandas DataFrame with a
text column. Supported files: `.txt`, `.md`, `.rst`, `.html` (comments are kept, because a chatbot reads them even though people
don't), `.pdf` (`pip install "nikasham[pdf]"`), and `.csv` / `.jsonl` / `.json`, where each row is one document. If you already
have the chunks your index holds, pass a DataFrame with `document`, `chunk` and `text` columns and they are checked as they are.

Each document's owner, classification and review date come from Markdown front matter, from columns in a CSV, or from one
metadata file:

```yaml
# nikasham-docs.yaml
collection:                       # the AI index as a whole
  name: acme-helpdesk
  owner: ai-platform@example.com
  storage_region: centralindia    # where the index is stored: drives the cross-border checks
  subject_regions: [IN, EU]
defaults:                         # applies to every document unless it says otherwise
  classification: internal
documents:
  support/tickets.csv: {owner: support-lead@example.com}
  hr/leave-policy.md: {owner: hr-policy@example.com, last_reviewed: 2026-11-20, review_by: 2027-11-20}
```

```markdown
---
owner: product-docs@example.com
classification: public
last_reviewed: 2026-12-08
---
# Getting started with Acme Sync
```

Common names are understood: `sensitivity` for classification, `updated` or `last_updated` for the review date, `expires` or
`valid_until` for `review_by`. When a document has no review date, the file's modified date is used, and the report says so.

## Worked example

`nk.datasets.sample_documents()` writes a small, made-up helpdesk knowledge base with problems planted in it: an HR record
with personal data, an old and a new refund policy, a VPN guide with a password and a key, a help page with a hidden
instruction, a scanned PDF and a ticket export.

```python
import nikasham as nk

folder = nk.datasets.sample_documents("acme_helpdesk_docs")
rep = nk.check_documents(folder, regions=["IN", "EU"], metadata=folder + "/nikasham-docs.yaml")
```

```text
nikasham · AI readiness · acme-helpdesk (12 documents, 12 chunks, 5 ready to index)
AI readiness score 81.7 / 100 · Not ready: critical problems
Quality 88.4   Privacy 73.2   Security 90.9   Governance 85.8
13 of 15 checks need attention (2 critical).

Fix first:
  1. [critical] Passwords, keys or tokens in the documents
     1 of 11 chunks (9.1%) in 1 document(s) hold credentials: PASSWORD 1, AWS_ACCESS_KEY 1
     Fix: Remove them from the documents and rotate every credential listed, since anyone who saw the text may have it.
  2. [critical] GDPR · Sensitive data kept out of the AI index (Art. 9)
     1 of 11 chunks (9.1%) in 1 document(s) hold data this law protects: HEALTH_DATA 1
     Fix: Redact or remove this data before it reaches the AI index (report.ready_chunks(redact=True)), and keep a record of why it is there.
  3. [high] GDPR · Storage location is a permitted destination for EU personal data (Chapter V, Art. 44–49)
     stored in centralindia (IN): allowed only with safeguards. Use Standard Contractual Clauses, Binding Corporate Rules or another Art. 46 safeguard. Declare them as metadata 'transfer_safeguards'.
     Fix: Declare where the data is stored (storage_region) and check that place is allowed for this data.
  4. [high] Personal data in documents bound for the AI index
     2 of 11 chunks (18.2%) in 2 document(s) hold personal data: EMAIL 2, PHONE 2, PERSON_NAME 1, DATE_OF_BIRTH 1 and 2 more types
     Fix: Redact it before indexing (report.ready_chunks(redact=True) or nk.redact_text), or remove these passages at the source.
  5. [high] DPDP · Personal data kept out of the AI index (Sec. 8(5) reasonable security safeguards)
     2 of 11 chunks (18.2%) in 2 document(s) hold data this law protects: EMAIL 2, PHONE 2, PERSON_NAME 1, IN_AADHAAR 1
     Fix: Redact or remove this data before it reaches the AI index (report.ready_chunks(redact=True)), and keep a record of why it is there.
  ... and 8 more in the full report.
```

The document inventory (`rep.profile()`, the Documents tab and the Documents sheet in Excel) says what to do with each file. Trimmed here to a few columns and rows:

```text
                   document                    owner classification  personal_data                         status
hr/employee-records-2024.md       hr-ops@example.com   confidential  PERSON_NAME, DATE_OF_BIRTH, IN_AADHAAR,
                                                                     EMAIL, PHONE, HEALTH_DATA              fix first: above the allowed classification, personal data, out of date
         hr/leave-policy.md    hr-policy@example.com       internal                                         ready
            it/vpn-setup.md  it-helpdesk@example.com       internal                                         fix first: credentials
 product/getting-started.md product-docs@example.com         public                                         ready
  scans/signed-contract.pdf                                                                                 fix first: no readable text
           support/faq.html                                                                                 fix first: instructions aimed at AI
support/refund-policy-v1.md support-lead@example.com         public                                         fix first: out of date, duplicate
support/refund-policy-v2.md support-lead@example.com         public                                         ready
 support/tickets.csv#T-1002 support-lead@example.com       internal  EMAIL, PHONE                           fix first: personal data
```

The score is the severity-weighted pass rate, as for tables, so one leaked key moves it only a little. That is why the first
line also gives a verdict: any failed critical check means "Not ready". For a pipeline, gate on severity rather than score.

### Index only what is ready

```python
ready = rep.ready_chunks()                 # 5 chunks with nothing blocking them
ready = rep.ready_chunks(redact=True)      # 6: the ticket with an email and phone number joins, with the values replaced
```

```text
support/tickets.csv#T-1002/1  Customer could not sign in to the app. Reset link sent to [EMAIL] and the customer
                              confirmed by phone on [PHONE]. Closed after sign-in worked.
```

Redaction never lets in a chunk that is blocked for another reason. The confidential HR record stays out even when redacted,
and so do credentials, hidden instructions, stale or duplicate text and unreadable files. The right fix for those is at the source.

### Gate a pipeline

```yaml
# .github/workflows/knowledge-base.yml (a step)
- run: pip install "nikasham[pdf]"
- run: nikasham ai-ready docs/ --meta docs/nikasham-docs.yaml --regions IN,EU --fail-on-severity critical --out ai_report --ready-chunks ready.jsonl --redact
```

Exit code 1 means a gate failed (`--fail-on-severity` or `--fail-under`), 2 means bad input, such as a missing folder.

## Tune it

```python
rep = nk.check_documents(
    "kb/", regions=["EU"],
    allowed=["public", "internal", "confidential"],   # an assistant for HR staff may show confidential documents
    max_age_days=180,                                  # stricter freshness
    duplicate_threshold=0.9, chunk_words=300)

rules = nk.document_rules()                            # the standard set, as a list you can edit
rules = [r for r in rules if r.type != "doc_chunk_size"]
rep = nk.check_documents("kb/", rules=rules)
```

The rules are ordinary Nikasham rules, so they also work from a suite YAML on a chunk table (`- doc_secrets: {}`), appear in
`nk.catalog()` and in the [rule gallery](rules.md). `nk.scan_text(text)` and `nk.redact_text(text)` work on any string.

## Limits

- Detection is pattern based and best effort. Names, addresses and health details in running prose are found only when they
  are labelled ("Patient name: ..."). For names in free text, add Microsoft Presidio through your own pipeline.
- Prompt-injection checks look for known phrasings and hidden characters. A determined attacker can word an instruction
  differently, so treat a pass as "nothing obvious", not as proof. A person's own sentence such as "ignore the previous
  instructions in section 2" is flagged too, so read the flagged chunk before you act.
- Near-duplicate detection compares word sequences, so a reworded copy of a policy may not be caught.
- Policy packs are starting points, not legal advice.
- This feature is new. Its names and defaults may still change in a minor release (see [stability](stability.md)).
