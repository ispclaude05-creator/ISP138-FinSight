# FinSight wireframes

Low-fidelity wireframes for FinSight version 1. Each screen has an `.html` file (open it in any browser) and a `.png` picture.

```text
wireframes/
├── phone/
│   ├── user/
│   │   ├── 1-upload-statement      Upload a bank statement PDF
│   │   ├── 2-confirm-snapshot      Check and confirm the snapshot
│   │   ├── 3-safe-to-spend         Safe-to-spend result (₹4,000)
│   │   └── 3b-negative-result      Negative result (−₹3,000) and the goal that slips
│   └── admin/
│       └── admin-overview-phone    Admin overview on a phone
└── desktop/
    └── admin/
        └── admin-overview-desktop  Admin overview on desktop
```

- In the phone user HTML files, the buttons link screen 1 → 2 → 3.
- Rupee amounts are the synthetic example from the docs. `[N]`, `[date]` and `[Your goal]` are placeholders for data that does not exist yet.
- Admin screens show anonymous counts only, never individual financial data.
- Editable source: the "FinSight wireframes" design canvas.
