#!/usr/bin/env bash
# Read-only structural analysis of the taban platform v4.4.0.2 source tree (WSL).
cd /opt/tbsrc/thingsboard || exit 1
sec() { echo; echo "=================== $1"; }

sec "LOC per module (java main / java test / ts)"
for d in application common dao edqs integration migrator monitoring msa netty-mqtt packaging report rest-client rule-engine tools transport ui-ngx; do
  jm=$(find $d -path '*/src/main/*' -name '*.java' -print0 2>/dev/null | xargs -0 cat 2>/dev/null | wc -l)
  jt=$(find $d -path '*/src/test/*' -name '*.java' -print0 2>/dev/null | xargs -0 cat 2>/dev/null | wc -l)
  ts=$(find $d -name '*.ts' -not -path '*/node_modules/*' -print0 2>/dev/null | xargs -0 cat 2>/dev/null | wc -l)
  printf "%-12s java_main=%-8s java_test=%-8s ts=%-8s\n" "$d" "$jm" "$jt" "$ts"
done

sec "Test file counts"
echo "application *Test.java : $(find application/src/test -name '*Test.java' 2>/dev/null | wc -l)"
echo "rule-engine *Test.java : $(find rule-engine -path '*src/test*' -name '*Test.java' 2>/dev/null | wc -l)"
echo "dao *Test.java         : $(find dao -path '*src/test*' -name '*Test.java' 2>/dev/null | wc -l)"
echo "common *Test.java      : $(find common -path '*src/test*' -name '*Test.java' 2>/dev/null | wc -l)"
echo "transport *Test.java   : $(find transport -path '*src/test*' -name '*Test.java' 2>/dev/null | wc -l)"
echo "ui-ngx *.spec.ts       : $(find ui-ngx/src -name '*.spec.ts' 2>/dev/null | wc -l)"
echo "black-box tests        : $(find msa/black-box-tests -name '*Test*.java' 2>/dev/null | wc -l)"

sec "Rule engine node packages (count of *Node.java in rule-engine-components main)"
find rule-engine/rule-engine-components -path '*/src/main/*' -name '*Node.java' | sed -E 's#.*/org/thingsboard/rule/engine/##' | awk -F/ 'NF>1{print $1}' | sort | uniq -c | sort -rn
echo "-- total Node classes: $(find rule-engine/rule-engine-components -path '*/src/main/*' -name '*Node.java' | wc -l)"
echo "-- all node names:"
find rule-engine/rule-engine-components -path '*/src/main/*' -name '*Node.java' | sed -E 's#.*/org/thingsboard/rule/engine/##' | sort | tr '\n' ' '
echo

sec "Rule node API: RuleNode annotation + TbNode interface"
for n in RuleNode TbNode; do
  f=$(find rule-engine/rule-engine-api -name "$n.java" | head -1)
  echo "## $f"
  grep -v -E '^\s*(\*|/\*|//)' "$f" | head -60
done

sec "Example node (TbLogNode) - what a node needs"
f=$(find rule-engine -name TbLogNode.java | head -1); echo "$f"; grep -v -E '^\s*(\*|/\*|//)' "$f" | head -70

sec "AI in the code base"
echo "files mentioning AiModel/AiProvider per module:"
grep -rIl -E "AiModel|AiProvider" --include=*.java . 2>/dev/null | sed -E 's#^\./([^/]+)/.*#\1#' | sort | uniq -c
f=$(find common -name 'AiProvider.java' | head -1); echo "## $f"; grep -v -E '^\s*(\*|/\*|//)' "$f" | head -30
echo "AI-related classes:"; find . -name '*Ai*.java' -path '*/src/main/*' | sed -E 's#.*/org/thingsboard/##' | sort | head -60
echo "AI UI dirs:"; find ui-ngx/src/app -type d -iname '*ai*' | head -20

sec "anomaly / forecast / ML mentions in source (excluding locale + node_modules)"
grep -rIli -E "anomal|forecast|predictive analytic|machine.learning|tensorflow|onnx|\bsmile\b" --include=*.java --include=*.ts --include=*.yml --include=*.md --include=*.py . 2>/dev/null | grep -v node_modules | head -30
echo "-- in locale en_US only:"
grep -n -i -E "anomal|forecast|predict" ui-ngx/src/assets/locale/locale.constant-en_US.json | head -10

sec "MCP / agent mentions"
grep -rIli -E "modelcontextprotocol|mcp.server|\bMCP\b" . 2>/dev/null | grep -v node_modules | head -15

sec "Trendz / solution creator / iot hub mentions (java+yml)"
echo "Trendz files   : $(grep -rIli 'trendz' --include=*.java --include=*.yml . 2>/dev/null | wc -l)"
echo "SolutionCreator: $(grep -rIli -E 'solution.?creator' --include=*.java --include=*.ts . 2>/dev/null | wc -l)"
echo "IoT Hub files  : $(grep -rIli -E 'iot.?hub' --include=*.java --include=*.ts . 2>/dev/null | wc -l)"

sec "Notification enums"
for n in NotificationDeliveryMethod NotificationTargetType NotificationType; do
  f=$(find common -name "$n.java" | head -1); echo "## $n  ($f)"
  grep -E '^\s+[A-Z][A-Z0-9_]+\s*(\(|,|;)' "$f" | sed -E 's/\(.*//; s/[,; ]//g' | tr '\n' ' '; echo
done

sec "Calculated fields"
f=$(find common -name 'CalculatedFieldType.java' | head -1); echo "## type enum: $f"; grep -E '^\s+[A-Z][A-Z_]+' "$f" | tr -d ' ,;' | tr '\n' ' '; echo
echo "## config subtypes:"
grep -rhn -E 'JsonSubTypes.Type|@Type\(' --include=CalculatedFieldConfiguration.java common | head -12

sec "EntityType enum"
f=$(find common -name 'EntityType.java' | head -1); echo "$f"
grep -E '^\s+[A-Z][A-Z_0-9]+\s*\(' "$f" | sed -E 's/\(.*//' | tr -d ' ' | tr '\n' ' '; echo

sec "Transports"
ls transport
for t in mqtt http coap lwm2m snmp; do echo "[$t] java_main_lines=$(find transport/$t -path '*/src/main/*' -name '*.java' -print0 | xargs -0 cat | wc -l)"; done
f=$(find common -name 'DeviceTransportType.java' | head -1); echo "## device transport types:"; grep -E '^\s+[A-Z]+' "$f" | tr -d ' ,;' | tr '\n' ' '; echo

sec "msa structure"
for d in msa/*/; do echo "[$d] $(ls $d | tr '\n' ' ')"; done

sec "Python files"
find . -name '*.py' -not -path '*/node_modules/*' | head -30

sec "Bundled data (widgets, bundles, scada, demo)"
find application/src/main/data -maxdepth 3 -type d | head -40
for d in $(find application/src/main/data/json -maxdepth 3 -type d); do c=$(ls $d/*.json 2>/dev/null | wc -l); [ "$c" -gt 0 ] && echo "$d : $c json"; done

sec "ui-ngx structure.md (head)"
sed -n '1,90p' ui-ngx/structure.md

sec "UI pages and widget libs"
ls ui-ngx/src/app/modules/home/pages | tr '\n' ' '; echo
ls ui-ngx/src/app/modules/home/components/widget/lib | tr '\n' ' '; echo
echo "components *.component.ts: $(find ui-ngx/src/app -name '*.component.ts' | wc -l)"
echo "rule-node-config components: $(find ui-ngx/src/app -path '*rule-node*' -name '*.component.ts' | wc -l)"

sec "UI key deps"
grep -E '"(echarts|leaflet|three|tinymce|ace-builds|@maplibre|maplibre-gl|flot|jquery|rxjs|@ngrx/store|@ngx-translate/core|@angular/material|tailwindcss|@mdi/svg|ngx-flowchart|jstree|moment|dayjs|mathjs|svg.js|tinycolor2|canvas-gauges|@flowjs/flow.js|@mapbox/maplibre-gl|@geoman-io/leaflet-geoman-free|tslib|zone.js|@angular/cdk)"' ui-ngx/package.json

sec "thingsboard.yml top-level sections"
grep -E '^[a-zA-Z_-]+:' application/src/main/resources/thingsboard.yml | tr -d ':' | tr '\n' ' '; echo
echo "-- metrics/prometheus:"
grep -n -i -E 'prometheus|micrometer' application/src/main/resources/thingsboard.yml | head -8

sec "monitoring module"
ls monitoring/src/main/resources 2>/dev/null
grep -v -E '^\s*#' monitoring/src/main/resources/*.yml 2>/dev/null | head -50

sec "tools module"
find tools -path '*/src/main/*' -name '*.java' | sed -E 's#.*/org/thingsboard/##' | head -30

sec "rest-client"
echo "java files: $(find rest-client -name '*.java' | wc -l)"
wc -l $(find rest-client -name 'RestClient.java' | head -1)

sec "Main application class + packaging of modules"
find application/src/main/java -maxdepth 5 -name 'ThingsboardServerApplication.java'
ls application/src/main/java/org/thingsboard/server 2>/dev/null | tr '\n' ' '; echo
ls application/src/main/java/org/thingsboard/server/service 2>/dev/null | tr '\n' ' '; echo
