---
name: Bug report
about: Report a defect found while running a test case (PA4 Section 2.7)
title: "[Bug] <action> <function> <failure>"
labels: bug
assignees: ''
---

<!-- Title example: "[Bug] Booking confirmation accepts an expired soft lock" -->

**Test case:** TC-__
**Requirement:** FR-__ / NFR-__ / AC-__
**Feature owner (assignee):** @

### Severity (pick one)
- [ ] Critical – crash, data loss, security breach, double allocation of a court interval, time rule decided by the browser clock, private data shown to an unauthorized user; no workaround
- [ ] High – main function fails; workaround difficult
- [ ] Medium – function works incorrectly; workaround exists
- [ ] Low – cosmetic or minor issue

### Priority (pick one)
- [ ] P1 – blocks testing or the demo; fix within 24 hours, retest the same day
- [ ] P2 – must be fixed before the PA5 gate; fix within 48 hours
- [ ] P3 – can wait; otherwise listed as a known issue in the PA5 test report

### Environment
- Environment: Local / CI / System test environment / Production
- Commit SHA of the build:
- Browser and version:
- Operating system:
- Viewport width (px):
- Server time set on the test clock (if any):

### Test data
<!-- Test accounts from PA4 Table 2.5c (no passwords), court, date, time, other input -->

### Steps to reproduce
1.
2.
3.

### Expected result

### Actual result

### Evidence
<!-- Screenshot, API response, log extract or Playwright trace -->

### Retest (filled in by the tester)
- [ ] Fix merged in PR #__
- [ ] Retested in the same environment: Pass / Fail
