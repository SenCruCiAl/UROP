# Never fabricate results or imply clinical competence

*2026-11-18, status: active*

- Simulator scores describe performance in a simulator only; never "competent", "clinically passed" or certification.
  Label them "Simulator metrics".
- Missing data shows `--` or an EmptyState; no placeholder scores; mock mode is labelled in the UI.
- Content is "validated" only when `validation.status = clinician-reviewed` with reviewer and date; show status verbatim.
- Interrupted sessions are never counted as completed.
- Never show status by colour alone (icon + text label).

See [design-tokens](../architecture/design-tokens.md), [package-format-and-signing](../architecture/package-format-and-signing.md).
