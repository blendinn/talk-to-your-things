#!/usr/bin/env bash
# Third pass: CF argument types, emulator strategies, UI test infra, TS storage options, tbel stats.
cd /opt/tbsrc/thingsboard || exit 1
sec() { echo; echo "=================== $1"; }
YML=application/src/main/resources/thingsboard.yml

sec "CF argument types + rolling window"
for f in $(find common -path '*cf*' \( -name 'ArgumentType.java' -o -name 'ReferencedEntityKey.java' \) | head -3); do echo "## $f"; grep -v -E '^\s*(\*|/\*|//|import)' "$f" | head -25; done
find common -path '*cf*' -iname '*Rolling*' | sed -E 's#.*/org/thingsboard/##' | head -5

sec "Emulator / value strategies (solution templates)"
ls application/src/main/java/org/thingsboard/server/service/solutions/data/emulator application/src/main/java/org/thingsboard/server/service/solutions/data/values application/src/main/java/org/thingsboard/server/service/solutions/data/definition 2>/dev/null | tr '\n' ' '; echo
f=$(find application/src/main -name 'ValueStrategyDefinitionType.java' | head -1); echo "## $f"; grep -v -E '^\s*(\*|/\*|//|import)' "$f" | head -20
echo "## sample entities json (water_metering) head:"
f=$(ls application/src/main/data/json/solutions/water_metering/entities/*.json | head -1); echo "$f ($(wc -c < $f) bytes)"; head -c 1800 "$f"; echo
echo "## where is emulator config defined? grep 'anomalyChance' in data/json:"
grep -rl 'anomalyChance' application/src/main/data/json 2>/dev/null | head -5

sec "UI test infrastructure"
echo "*.test.ts: $(find ui-ngx/src -name '*.test.ts' | wc -l) ; *.e2e*: $(find ui-ngx -name '*e2e*' -not -path '*/node_modules/*' | wc -l)"
grep -n -i -E 'karma|jasmine|jest|vitest|cypress|playwright|"test"' ui-ngx/package.json | head
grep -n -i -E '"test"|"lint"' msa/js-executor/package.json msa/web-ui/package.json | head -6

sec "Time-series storage options"
grep -n -i -B2 -A8 'ts:' $YML | grep -i -E 'type|timescale|cassandra|sql' | head -12
grep -rIl -i 'timescale' --include=*.java --include=*.yml --include=*.sql . 2>/dev/null | grep -v node_modules | head -8
echo "TS DAO impl dirs:"; ls dao/src/main/java/org/thingsboard/server/dao/sqlts dao/src/main/java/org/thingsboard/server/dao/timeseries 2>/dev/null | tr '\n' ' '; echo

sec "TBEL math/stat functions available to scripts (names only)"
grep -rIl -E 'class TbDate|TbUtils' --include=*.java common | head -3
f=$(find common -name TbUtils.java | head -1); echo "$f"; grep -o -E 'registerFunction\("[a-zA-Z0-9_]+"' "$f" | sed -E 's/registerFunction\("//; s/"//' | tr '\n' ' ' | head -c 2500; echo
echo "stat-like names present?"; grep -o -i -E '"(mean|median|variance|stddev|std|percentile|zscore|ewma|regression|linreg)[a-zA-Z0-9_]*"' "$f" | sort -u | head

sec "Existing rule-chain templates / default rule chains"
find application/src/main/data/json -name '*rule_chain*' | head -5
echo "rule node UI config dirs:"; ls ui-ngx/src/app/modules/home/components/rule-node | tr '\n' ' '; echo
ls ui-ngx/src/app/modules/home/components/rule-node/analytics 2>/dev/null | tr '\n' ' '; echo
