# Follow-up run (Campaign 2) against Campaign 1 (MCP, matched on question id and repeat)

| Measure | Value |
|---|---|
| switches | ['short-schemas-date'] |
| conversation memory | ['ledger'] |
| commits | {'campaign_1': ['bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39'], 'follow_up': ['7e61521cb08605aec5846eb9db80569cf713c953']} |
| campaign 1 runs | 831 |
| follow up runs | 831 |
| matched runs | 831 |
| matched questions | 277 |
| campaign 1 runs not in follow up | 0 |
| matched runs with an error | 0 |
| compared runs | 831 |
| pass campaign 1 | 720 |
| pass follow up | 734 |
| answer pass campaign 1 | 726 |
| answer pass follow up | 737 |
| tool pass campaign 1 | 806 |
| tool pass follow up | 797 |
| endpoint errors campaign 1 | 0 |
| endpoint errors follow up | 0 |
| model seconds campaign 1 | 6553.6 |
| model seconds follow up | 6485.2 |
| fail to pass runs | 53 |
| pass to fail runs | 39 |
| first request prompt tokens median campaign 1 | 5067 |
| first request prompt tokens median follow up | 3934 |
| decision | comparable; a person decides from the counts above |

Single-turn questions show #138 alone; multi-turn questions show #138 with the 01A-221 conversation memory.

| Measure | single-turn | multi-turn |
|---|---|---|
| questions | 263 | 14 |
| compared runs | 789 | 42 |
| pass campaign 1 | 679 | 41 |
| pass follow up | 693 | 41 |
| answer pass campaign 1 | 685 | 41 |
| answer pass follow up | 696 | 41 |
| tool pass campaign 1 | 764 | 42 |
| tool pass follow up | 756 | 41 |
| fail to pass runs | 52 | 1 |
| pass to fail runs | 38 | 1 |

fail to pass by question: {'B010': 2, 'B012': 1, 'B018': 1, 'B024': 1, 'B026': 1, 'B027': 1, 'B047': 1, 'B051': 1, 'B052': 1, 'B054': 1, 'B061': 1, 'B067': 3, 'B085': 2, 'B110': 1, 'B119': 1, 'B128': 1, 'B133': 2, 'B142': 1, 'B143': 1, 'B153': 1, 'B156': 2, 'B186': 2, 'B189': 1, 'B190': 1, 'B192': 1, 'B193': 2, 'B194': 1, 'B198': 1, 'B200': 2, 'B206': 1, 'B212': 1, 'B221': 1, 'B233': 1, 'B246': 1, 'B248': 1, 'B250': 1, 'B262': 1, 'B263': 1, 'B266': 1, 'B268': 1, 'B269': 1, 'B271': 1, 'B272': 1, 'B274': 1}

pass to fail by question: {'B008': 1, 'B010': 1, 'B012': 1, 'B014': 1, 'B016': 2, 'B026': 1, 'B032': 1, 'B047': 1, 'B070': 1, 'B073': 1, 'B074': 1, 'B082': 2, 'B105': 2, 'B115': 1, 'B119': 1, 'B128': 1, 'B133': 1, 'B141': 1, 'B142': 1, 'B143': 2, 'B157': 1, 'B178': 1, 'B197': 1, 'B199': 1, 'B201': 1, 'B205': 1, 'B216': 1, 'B242': 1, 'B244': 1, 'B252': 1, 'B268': 1, 'B272': 1, 'B273': 2, 'B277': 1}
