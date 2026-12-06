# Documentation map

Records are named after their YouTrack task (project 01A) and keep their evidence in a sibling `evidence/` or `*-evidence/` folder.

| Folder | What is in it | Start with |
|---|---|---|
| [adr/](adr/README.md) | Architecture Decision Records: local MCP validation, output schema, bounded tool set | [adr/README.md](adr/README.md) |
| [requirements/](requirements/) | Consumer and output requirements | `01A-74-consumer-output-requirements.md` |
| [use_cases/](use_cases/) | Use cases (EV charging, warehouse) and decision-support explanation | `gsa_use_case_fitness_assessment.md` |
| [test_question_catalog/](test_question_catalog/) | The partner's question catalogue | `erasmus_partner_catalogue.md` |
| [provenance/](provenance/) | Data provenance, licences, manifests and checksums | [global_solar_atlas_provenance.md](provenance/global_solar_atlas_provenance.md) |
| [data_dictionary/](data_dictionary/README.md) | Field definitions for the processed data | [data_dictionary/README.md](data_dictionary/README.md) |
| [schema/](schema/) | Output-record samples (ADR-0002) | `samples/` |
| [eda/](eda/) | Exploratory data analysis (NASA POWER) | `nasa_power/` |
| [limitations/](limitations/) | Data quality and known limitations | [01A-68-data-quality.md](limitations/01A-68-data-quality.md) |
| [validation/](validation/) | Data validation runs | `01A-78/` |
| [updates/](updates/) | Data update workflows, configuration and validation | [01A-206 operations note](updates/01A-206-data-jobs-operations.md) |
| [design/](design/) | Place-code and scaling design notes | `place-codes-and-scaling.md` |
| [mcp/](mcp/README.md) | MCP server, tools, HTTP transport and Docker | [mcp/README.md](mcp/README.md) |
| [climategpt/](climategpt/) | ClimateGPT endpoint checks | `01A-119/` |
| [integration/](integration/) | ClimateGPT + MCP integration records | `01A-121/` |
| [analysis/](analysis/) | Analytical metrics | `01A-127_analytical_metrics.md` |
| [testing/](testing/) | Test methodology, test cases, traceability, end-to-end plan | `01A-133-testing-methodology/` |
| [evaluation/](evaluation/README.md) | Baseline vs MCP evaluation campaigns and results | [evaluation/README.md](evaluation/README.md) |
| [ci/](ci/) | VM CI runner records | `01A-95/` |
| [handoff/](handoff/) | Partner deployment guide and handoff notes (`archive/` holds the Sprint 2 data handoff) | [partner-handoff-notes.md](handoff/partner-handoff-notes.md) |

`data_dictionary.md` at this level is the short data dictionary summary.
