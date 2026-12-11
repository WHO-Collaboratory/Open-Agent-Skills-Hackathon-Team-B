# {{section_title}}

> [!NOTE]
> **Status:** Living section auto-maintained by the `wiki-publisher` skill. Re-run any analytical skill and publish via `wiki-publisher` to refresh pages, figures, and aggregate tables in place.

[[_TOC_]]

## Published Analyses

<!-- wiki-publisher:start -->
| Page | Originating Skill | Status | Data Cut-Off | Summary |
|---|---|---|---|---|
{{table_rows}}
<!-- wiki-publisher:end -->

## How Analytical Skills Populate This Section

Analytical skills remain standalone and repo-agnostic; the separate `wiki-publisher` skill handles wiki formatting, `.attachments/` routing, `.order` maintenance, PII gating, and link verification.

::: mermaid
flowchart LR
  D["Processed Surveillance Data"] --> N["nowcasting"]
  D --> R["rt-estimation"]
  D --> F["forecasting"]
  D --> S["severity-estimation"]
  D --> I["intervention-effectiveness"]
  N --> P["wiki-publisher skill"]
  R --> P
  F --> P
  S --> P
  I --> P
  P --> W["Living Wiki (Pages + .attachments/)"]
  P --> V["check_wiki.mjs (12/12 Gates)"]
:::
