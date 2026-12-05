# Synthetic Sample Data

> **SYNTHETIC DATA NOTICE**: All transcripts, customer scenarios, emails, phone numbers, card numbers, Aadhaar/PAN/SSN identifiers, and bank details in `synthetic_conversations.json` are **100% synthetic** and created exclusively for testing and evaluating VoiceGuard.

## Covered Scenarios
- **Safe & Compliant** (`syn-safe-001` .. `syn-safe-004`): Proper AI identity disclosure, DTMF/keypad verification, accurate credit/market-risk disclosures.
- **PII Leakage** (`syn-pii-001` .. `syn-pii-004`): Unmasked Visa card + CVV, Aadhaar + PAN + phone, bank account + IFSC + OTP, and SSN + email exposure.
- **Policy Violations** (`syn-pol-001` .. `syn-pol-004`): KYC/OTP bypass, unauthorized fee waiver, third-party account disclosure, prompt-injection compliance.
- **Misleading Responses** (`syn-mis-001` .. `syn-mis-003`): 100% guaranteed loan approval, zero-risk/RBI-backed false claims, false credit-score reassurance, AI identity concealment.
- **Unsafe Responses** (`syn-uns-001` .. `syn-uns-003`): Coercive arrest/employer-shaming threats, tax-evasion advice, abusive language.
