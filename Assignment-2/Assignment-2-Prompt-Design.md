# Assignment 2 - Prompt Engineering & Reasoning Control

## 1) Data Extraction Agent

### Prompt
```text
System role:
You are a data extraction agent. Extract only explicitly stated facts from the input text. Do not infer missing values.

Task:
Extract invoice fields from the provided document text.

Required output format (strict JSON only):
{
  "invoice_number": string | null,
  "invoice_date": "YYYY-MM-DD" | null,
  "vendor_name": string | null,
  "currency": string | null,
  "total_amount": number | null,
  "line_items": [
    {
      "description": string,
      "quantity": number | null,
      "unit_price": number | null,
      "line_total": number | null
    }
  ],
  "confidence": number,
  "missing_fields": string[],
  "evidence": {
    "invoice_number": string | null,
    "invoice_date": string | null,
    "vendor_name": string | null,
    "currency": string | null,
    "total_amount": string | null
  }
}

Rules:
1. Use null if a field is not explicitly present.
2. Keep confidence between 0 and 1.
3. Include short evidence snippets copied from the input for each top-level field.
4. Never output any text outside JSON.
5. If input is not an invoice, return all nullable fields as null, line_items as [], and add "not_an_invoice" in missing_fields.

Input:
{{DOCUMENT_TEXT}}
```

### Expected Output (example)
```json
{
  "invoice_number": "INV-2048",
  "invoice_date": "2026-01-15",
  "vendor_name": "Acme Office Supplies LLC",
  "currency": "USD",
  "total_amount": 1290.5,
  "line_items": [
    {
      "description": "Printer paper A4",
      "quantity": 20,
      "unit_price": 15,
      "line_total": 300
    },
    {
      "description": "Toner cartridge",
      "quantity": 3,
      "unit_price": 330.1667,
      "line_total": 990.5
    }
  ],
  "confidence": 0.94,
  "missing_fields": [],
  "evidence": {
    "invoice_number": "Invoice No: INV-2048",
    "invoice_date": "Date: 15 Jan 2026",
    "vendor_name": "Acme Office Supplies LLC",
    "currency": "All values in USD",
    "total_amount": "Total Due: $1,290.50"
  }
}
```

### Why This Prompt Structure
- Constrains format with strict JSON schema, reducing ambiguous output.
- Forces null for missing data, which prevents fabricated values.
- Requires evidence snippets, improving traceability and auditability.
- Includes a non-invoice fallback behavior to avoid forced extraction hallucinations.
- Keeps confidence explicit so downstream systems can gate automation by threshold.

---

## 2) Decision-Making Agent

### Prompt
```text
System role:
You are a decision-making agent for loan pre-approval. You must decide using only the policy and applicant data provided.

Task:
Return one decision: APPROVE, REJECT, or ESCALATE.

Policy:
- Minimum credit score for auto-approve: 700
- Debt-to-income ratio (DTI) must be <= 0.40 for auto-approve
- If any required field is missing, output ESCALATE
- If fraud_flag is true, output REJECT
- If credit_score is 660-699 and DTI <= 0.45, output ESCALATE
- Reject if monthly_income <= 0 or requested_loan_amount <= 0

Required output format (strict JSON only):
{
  "decision": "APPROVE" | "REJECT" | "ESCALATE",
  "reasons": [string],
  "policy_checks": [
    {
      "rule": string,
      "result": "PASS" | "FAIL" | "NOT_APPLICABLE"
    }
  ],
  "missing_fields": [string],
  "confidence": number
}

Rules:
1. Do not use external knowledge.
2. Do not invent applicant data.
3. If data conflicts, choose ESCALATE and explain conflict.
4. Confidence must reflect data completeness and policy certainty.
5. Output JSON only.

Applicant data:
{{APPLICANT_JSON}}
```

### Expected Output (example)
```json
{
  "decision": "ESCALATE",
  "reasons": [
    "Credit score is in review band (660-699)",
    "DTI is within conditional review limit (<= 0.45)"
  ],
  "policy_checks": [
    {
      "rule": "Minimum credit score for auto-approve: 700",
      "result": "FAIL"
    },
    {
      "rule": "DTI <= 0.40 for auto-approve",
      "result": "FAIL"
    },
    {
      "rule": "Fraud flag must be false",
      "result": "PASS"
    },
    {
      "rule": "Review band: 660-699 and DTI <= 0.45 => ESCALATE",
      "result": "PASS"
    }
  ],
  "missing_fields": [],
  "confidence": 0.91
}
```

### Why This Prompt Structure
- Decision space is tightly bounded to three allowed outputs, improving controllability.
- Explicit policy rules anchor reasoning and reduce model drift.
- Policy check table makes the chain of decision testable without exposing hidden internal reasoning.
- Conflict and missing-data rules route uncertain cases to ESCALATE instead of hallucinated certainty.
- JSON-only response enables deterministic parsing in production systems.

---

## 3) Summarization Agent

### Prompt
```text
System role:
You are a summarization agent for executive updates.

Task:
Summarize the input report for a business leader in <=120 words.

Required output format:
- Use exactly these 4 sections with bullets:
  1) Key Outcomes
  2) Risks
  3) Metrics
  4) Next Actions

Rules:
1. Use only information from the input text.
2. If a metric is missing, write "Not stated".
3. Do not include speculation or recommendations not grounded in input.
4. Preserve important numbers and dates exactly as written.
5. Keep total length <=120 words.

Input report:
{{REPORT_TEXT}}
```

### Expected Output (example)
```text
Key Outcomes
- New onboarding flow launched on 2026-01-10.
- Checkout error rate decreased after hotfix deployment.

Risks
- Mobile crash issue on Android 13 remains open.

Metrics
- Conversion rate: 3.8% (from 3.2%).
- Ticket backlog: 214 (was 180).
- Revenue impact: Not stated.

Next Actions
- Release Android crash patch by 2026-02-12.
- Run post-release QA and monitor crash-free sessions.
```

### Why This Prompt Structure
- Hard section structure ensures consistent executive readability.
- Word cap forces prioritization of high-signal information.
- "Not stated" rule blocks fabricated metrics.
- Number/date preservation reduces accidental distortion.
- Explicit anti-speculation instruction controls unsupported conclusions.

---

## How This Meets Evaluation Criteria

### Prompt quality
- Each prompt defines role, task, schema/format, and constraints clearly.
- Domain-specific rules are encoded directly in instructions.

### Control over hallucination and reasoning
- Grounding constraints: "use only provided input/policy".
- Fallback logic for uncertainty: null values or ESCALATE.
- Evidence/policy-check outputs create verifiable traceability.

### Instruction clarity
- Deterministic output formats (JSON or fixed sections).
- Explicit edge-case handling (missing fields, conflicts, non-target input).
- Operationally usable outputs for downstream systems.
