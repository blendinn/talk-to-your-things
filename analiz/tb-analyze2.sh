#!/usr/bin/env bash
# Second pass: agents, AI wiring, notification channel footprint, solution templates, CF aggregations.
cd /opt/tbsrc/thingsboard || exit 1
sec() { echo; echo "=================== $1"; }
YML=application/src/main/resources/thingsboard.yml
section() { awk -v s="$1" '$0 ~ "^"s":" {f=1; print; next} f && /^[a-zA-Z_-]+:/ {exit} f {print}' "$YML" | grep -v -E '^\s*#' | head -${2:-40}; }

sec "AGENTS feature: modules / services / yml / locale intro"
find common/agent-api -type f -name '*.java' | sed -E 's#.*/org/thingsboard/##' | head -30
echo "-- service/agent:"; ls application/src/main/java/org/thingsboard/server/service/agent | tr '\n' ' '; echo
echo "-- yml agents:"; section agents 30
echo "-- en_US 'agent' locale section (first 40 lines):"
awk '/^    "agent": \{/{f=1} f{print; n++} n>40{exit}' ui-ngx/src/assets/locale/locale.constant-en_US.json | cut -c1-230

sec "AI wiring"
echo "-- chat model configs + providers:"
ls common/data/src/main/java/org/thingsboard/server/common/data/ai/model/chat common/data/src/main/java/org/thingsboard/server/common/data/ai/provider | tr '\n' ' '; echo
echo "-- yml ai:"; section ai 40
echo "-- TbAiNode annotation:"
grep -v -E '^\s*(\*|/\*|//|import)' rule-engine/rule-engine-components/src/main/java/org/thingsboard/rule/engine/ai/TbAiNode.java | head -40
echo "-- TbAiNodeConfiguration:"
grep -v -E '^\s*(\*|/\*|//|import)' rule-engine/rule-engine-components/src/main/java/org/thingsboard/rule/engine/ai/TbAiNodeConfiguration.java | head -40
echo "-- AI endpoints:"
grep -n -E '@(Get|Post|Put|Delete)Mapping' application/src/main/java/org/thingsboard/server/controller/Ai*Controller.java | sed -E 's#application/src/main/java/org/thingsboard/server/controller/##' | cut -c1-200
echo "-- token providers (keywords):"
grep -n -i -E 'http|url|license|token' application/src/main/java/org/thingsboard/server/service/ai/OnPremiseTbAiTokenProvider.java | head -12 | cut -c1-200
grep -n -i -E 'http|url|license|token' application/src/main/java/org/thingsboard/server/service/ai/LocalTbAiTokenProvider.java | head -8 | cut -c1-200

sec "Slack notification footprint (how big is adding a channel like Telegram?)"
grep -rIli slack --include=*.java --include=*.ts --include=*.html --include=*.json --include=*.yml . 2>/dev/null | grep -v -E 'node_modules|/locale/|yarn.lock|/test/' | sed -E 's#/[^/]*$##' | sort | uniq -c | sort -rn | head -25
echo "-- mentions of telegram/discord/whatsapp/webhook (non-lock, non-node_modules):"
grep -rIli -E 'telegram|discord|whatsapp' . 2>/dev/null | grep -v -E 'node_modules|yarn.lock' | head -8
echo "(webhook) $(grep -rIli webhook --include=*.java --include=*.ts . 2>/dev/null | grep -v node_modules | wc -l) files"

sec "Solution templates framework"
ls application/src/main/java/org/thingsboard/server/service/solutions application/src/main/java/org/thingsboard/server/service/solutions/data 2>/dev/null | tr '\n' ' '; echo
find application/src/main/data/json/solutions -maxdepth 2 -type f | head -12
echo "-- solution definition files elsewhere:"
find application/src -name '*solution*' -not -name '*.java' | head -10
echo "-- smart_office layout:"; find application/src/main/data/json/solutions/smart_office -type f | head -20
echo "-- telemetry generator strategies:"
grep -v -E '^\s*(\*|/\*|//|import)' application/src/main/java/org/thingsboard/server/service/solutions/data/values/EventValueStrategyDefinition.java | head -30

sec "Calculated field aggregation functions"
find common -path '*cf*' -name '*Agg*.java' | sed -E 's#.*/org/thingsboard/##' | head -15
for f in $(find common -path '*cf*' \( -name 'AggFunction.java' -o -name 'AggFunctionInput.java' -o -name 'AggMetric*.java' \) | head -3); do echo "## $f"; grep -v -E '^\s*(\*|/\*|//|import)' "$f" | head -30; done

sec "Misc counts"
echo "scada symbol files: $(ls application/src/main/data/json/system/scada_symbols | wc -l)"
echo "bundled images: $(ls application/src/main/data/resources/images | wc -l) ; js_modules: $(ls application/src/main/data/resources/js_modules | wc -l) ; js_extensions: $(ls application/src/main/data/resources/js_extensions | wc -l)"
echo "python tools:"; wc -l tools/src/main/python/*.py | tail -8
echo "hidden top-level:"; ls -a | grep '^\.' | tr '\n' ' '; echo
echo "build.sh head:"; grep -v -E '^\s*(#|$)' build.sh | head -12
echo "root pom maven version hints:"; grep -n -i -E 'maven.version|enforcer|<version>3\.' pom.xml | head -8
