"""List third-party org.thingsboard artifacts the main build manages (i.e. NOT ${project.version} modules)
and check whether each is present on Maven Central. Usage: python3 -I tb-pomscan.py <root pom.xml>"""
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

ns = {"m": "http://maven.apache.org/POM/4.0.0"}
root = ET.parse(sys.argv[1]).getroot()
props = {e.tag.split('}')[1]: (e.text or "").strip() for e in root.find("m:properties", ns)}


def resolve(v):
    for _ in range(4):
        if v and v.startswith("${") and v.endswith("}"):
            v = props.get(v[2:-1], v)
    return v


rows = []
for dep in root.findall(".//m:dependencyManagement/m:dependencies/m:dependency", ns):
    g = dep.findtext("m:groupId", "", ns)
    a = dep.findtext("m:artifactId", "", ns)
    v = dep.findtext("m:version", "", ns)
    t = dep.findtext("m:type", "jar", ns)
    if g.startswith("org.thingsboard") and v and "${project.version}" not in v and "${pom.version}" not in v:
        rows.append((g, a, resolve(v), t))

print(f"third-party org.thingsboard artifacts in dependencyManagement: {len(rows)}")
for g, a, v, t in rows:
    ext = "pom" if t == "pom" else "jar"
    url = f"https://repo1.maven.org/maven2/{g.replace('.', '/')}/{a}/{v}/{a}-{v}.{ext}"
    try:
        code = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20).status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:  # noqa: BLE001
        code = f"ERR {type(e).__name__}"
    print(f"  {g}:{a}:{v}  central={code}")
