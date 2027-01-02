from datetime import datetime, timezone
import json
import os
import zipfile

# --- CONFIGURATION ---
JSON_PATH = "PublicTask.json"
OUT_DIR = "."
GITHUB_USER = "jonkao-git"
REPO_NAME = "task-list"
# ---------------------

os.makedirs(OUT_DIR, exist_ok=True)
epub_path = os.path.join(OUT_DIR, "todo.epub")
opds_path = os.path.join(OUT_DIR, "opds.xml")

with open(JSON_PATH, "r", encoding="utf-8") as f:
  raw_data = json.load(f)

tasks = raw_data if isinstance(raw_data, list) else raw_data.get("value", [])

# Desired status order (matched case-insensitively)
STATUS_ORDER = [
    ("ongoing", "Ongoing"),
    ("awaiting feedback", "Awaiting Feedback"),
    ("in processing", "In processing"),
]


def parse_date(date_val):
  """Converts common date strings into sortable datetime objects."""
  s = str(date_val or "").strip()
  if not s:
    return datetime.max
  for fmt in (
      "%Y-%m-%d",
      "%Y-%m-%dT%H:%M:%SZ",
      "%Y-%m-%dT%H:%M:%S.%fZ",
      "%d/%m/%Y",
      "%m/%d/%Y",
  ):
    try:
      return datetime.strptime(s[:19] if "T" in s else s, fmt)
    except ValueError:
      continue
  return datetime.max


# Group tasks by target status
grouped = {key: [] for key, _ in STATUS_ORDER}

for t in tasks:
  raw_status = str(t.get("Status") or "").strip().lower()
  if raw_status in grouped:
    grouped[raw_status].append(t)

# Sort each group earliest-first by Date
for key in grouped:
  grouped[key].sort(key=lambda t: parse_date(t.get("Date")))

# Build portrait-optimized XHTML
now_str = datetime.now().strftime("%d %b, %I:%M %p")
total_count = sum(len(v) for v in grouped.values())
sections_html = ""

for key, display_label in STATUS_ORDER:
  items = grouped[key]
  if not items:
    continue

  rows = ""
  for t in items:
    title = html.escape(str(t.get("Title") or "Untitled").strip())
    requestor = html.escape(str(t.get("Requestor") or "").strip())
    req_html = f' <span class="req">— {requestor}</span>' if requestor else ""
    rows += f'<div class="item">• {title}{req_html}</div>\n'

  sections_html += f"""
  <h2>{display_label} ({len(items)})</h2>
  {rows}
  """

if not sections_html:
  sections_html = '<div class="item">No active tasks!</div>'

xhtml_content = f"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://w3.org">
<head>
  <title>To-Do List</title>
  <style>
    body {{
      font-family: sans-serif;
      margin: 0;
      padding: 2px 4px;
      line-height: 1.35;
    }}
    .header {{
      font-size: 0.75em;
      border-bottom: 1px solid #000;
      padding-bottom: 3px;
      margin-bottom: 8px;
    }}
    h2 {{
      font-size: 0.95em;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      background-color: #000;
      color: #fff;
      padding: 2px 5px;
      margin: 10px 0 6px 0;
    }}
    .item {{
      font-size: 0.92em;
      margin-bottom: 7px;
      padding-bottom: 5px;
      border-bottom: 1px dotted #888;
    }}
    .req {{
      font-weight: bold;
    }}
  </style>
</head>
<body>
  <div class="header"><b>TASKS ({total_count})</b> • Updated {now_str}</div>
  {sections_html}
</body>
</html>"""

# Package into todo.epub
container_xml = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""

content_opf = f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://idpf.org" unique-identifier="BookId" version="2.0">
  <metadata xmlns:dc="http://purl.org">
    <dc:title>To-Do ({now_str})</dc:title>
    <dc:creator>Doc Sync</dc:creator>
    <dc:language>en</dc:language>
    <dc:identifier id="BookId">urn:uuid:x4-Doc-todo</dc:identifier>
  </metadata>
  <manifest>
    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
    <item id="todo" href="todo.xhtml" media-type="application/xhtml+xml"/>
  </manifest>
  <spine toc="ncx">
    <itemref idref="todo"/>
  </spine>
</package>"""

toc_ncx = """<?xml version="1.0" encoding="UTF-8"?>
<ncx xmlns="http://daisy.org" version="2005-1">
  <head><meta name="dtb:uid" content="urn:uuid:x4-Doc-todo"/></head>
  <docTitle><text>To-Do List</text></docTitle>
  <navMap>
    <navPoint id="navPoint-1" playOrder="1">
      <navLabel><text>Tasks</text></navLabel>
      <content src="todo.xhtml"/>
    </navPoint>
  </navMap>
</ncx>"""

with zipfile.ZipFile(epub_path, "w") as zf:
  zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
  zf.writestr("META-INF/container.xml", container_xml)
  zf.writestr("OEBPS/content.opf", content_opf)
  zf.writestr("OEBPS/toc.ncx", toc_ncx)
  zf.writestr("OEBPS/todo.xhtml", xhtml_content)

# Generate static OPDS 1.2 feed
ATOM_NS = "http://www.w3.org/" + "2005/Atom"
OPDS_NS = "http://opds-spec.org/" + "2010/catalog"
ACQ_REL = "http://opds-spec.org/" + "acquisition"

iso_now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
epub_url = f"https://{GITHUB_USER}.github.io/{REPO_NAME}/todo.epub"
opds_url = f"https://{GITHUB_USER}.github.io/{REPO_NAME}/opds.xml"

opds_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="{ATOM_NS}" xmlns:opds="{OPDS_NS}">
  <id>urn:uuid:x4-todo-catalog</id>
  <title>SharePoint To-Do</title>
  <updated>{iso_now}</updated>
  <link rel="self" href="{opds_url}" type="application/atom+xml;profile=opds-catalog;kind=acquisition"/>
  <link rel="start" href="{opds_url}" type="application/atom+xml;profile=opds-catalog;kind=acquisition"/>
  <entry>
    <title>To-Do ({total_count} tasks - {now_str})</title>
    <id>urn:uuid:x4-todo-{int(datetime.now().timestamp())}</id>
    <updated>{iso_now}</updated>
    <author><name>SharePoint</name></author>
    <summary>Ongoing: {len(grouped['ongoing'])} | Awaiting: {len(grouped['awaiting feedback'])} | Processing: {len(grouped['in processing'])}</summary>
    <link rel="{ACQ_REL}" href="{epub_url}" type="application/epub+zip"/>
  </entry>
</feed>"""

with open(opds_path, "w", encoding="utf-8") as f:
  f.write(opds_xml)
