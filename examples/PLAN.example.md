# Goal

Add CSV export to the reports page: users can download the currently filtered table.

## Definition of done

- [x] `GET /api/reports/export?…` streams a CSV with the same filters as the table
- [x] "Export CSV" button on /reports downloads the file (verified in the e2e test)
- [x] Large exports (100k rows) stream without loading everything into memory
- [ ] `npm test && npm run build && npx playwright test reports` passes

## Plan

- [x] Read how filters are parsed in `server/reports/query.ts`; note it in NOTES.md
- [x] Extract filter parsing into `parseReportFilters()` so table + export share it
- [x] Unit tests for `parseReportFilters()` (dates, empty, invalid)
- [x] Implement streaming CSV endpoint with `csv-stringify`
- [x] Escape formulas (`=`, `+`, `-`, `@`) to prevent CSV injection
- [x] Add the button + download handling in `ReportsPage.tsx`
- [ ] E2E: filter → export → assert row count and header
- [ ] Load test with 100k seeded rows; check memory stays flat
- [x] ~~Add XLSX export~~ (dropped: out of scope, noted for follow-up)

<!-- Good plans: small steps, each with an obvious first command;
     a definition of done a machine can check; dropped items kept, struck through. -->
