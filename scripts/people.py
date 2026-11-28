import os
from collections import OrderedDict
from saxonche import PySaxonProcessor

def get_xml_id(xpath_processor):
    """Return the xml:id of the <person> currently in context, or None.

    Taking the first of @* is not safe: attribute order is not guaranteed by
    the processor, and <person> may also carry @role.
    """
    try:
        item = xpath_processor.evaluate_single("string(@*[local-name()='id'])")
        if item is not None:
            value = item.string_value.strip()
            return value or None
    except Exception:
        pass
    return None


# Children of <person> read as entries of the card, in document order:
# <state> (occupation, rank, numerus: the value is in its <label>) and
# <note> (role).
PERSON_ENTRIES = "./*[local-name()='state' or local-name()='note']"


def read_note(n, xpath_processor=None):
    """Read a <state> or a <note> of a person into a dict.

    For <state> the value is the text of its <label>; for <note> it is the
    text of the note. @cert is kept as data. The question mark is added at
    rendering time, so the value itself stays unfragmented in the sidebar
    facets: 'son' and 'son?' are one entry, not two.
    """
    value = n.string_value.strip()
    if n.name and n.name.endswith('state') and xpath_processor is not None:
        xpath_processor.set_context(xdm_item=n)
        labels = xpath_processor.evaluate("./*[local-name()='label']")
        value = " ".join(labels.item_at(k).string_value.strip()
                         for k in range(labels.size)) if labels and labels.size > 0 else ""
    return {
        'type': n.get_attribute_value("type") or "info",
        'value': value,
        'corresp': n.get_attribute_value("corresp"),
        'cert': n.get_attribute_value("cert"),
    }


def note_key(note):
    """Identity of a note: same type, same value, same target.

    The target is compared by identifier alone, so that '#eutyches' and
    './eutychiana.xml#eutyches' count as the same person.
    """
    target = note['corresp'].split('#')[-1] if note['corresp'] else None
    return (note['type'], note['value'], target)


# Personal relationships (kinship and colleagues) are stated once, as
# <relation> in <listRelation type="personal">.
# - A directed relation (parent, grandparent, parent-in-law) has @active and
#   @passive: every person in @active holds the role named in @name towards
#   every person in @passive ("P1 and P2 are parents of P3 and P4").
# - A symmetric relation (spouse, sibling, colleague) has @mutual: it holds
#   between every two of the people listed.
# The label shown on the card is produced here from <gender> of the person
# whose card it is: (masculine, feminine, unknown).
MUTUAL_NAMES = {'spouse', 'sibling', 'colleague'}
DIRECTED_NAMES = {'parent', 'grandparent', 'parent-in-law'}
KINSHIP_FORMS = {
    ('parent', 'active'): ('father', 'mother', 'parent'),
    ('parent', 'passive'): ('son', 'daughter', 'child'),
    ('grandparent', 'active'): ('grandfather', 'grandmother', 'grandparent'),
    ('grandparent', 'passive'): ('grandson', 'granddaughter', 'grandchild'),
    ('parent-in-law', 'active'): ('father-in-law', 'mother-in-law', 'parent-in-law'),
    ('parent-in-law', 'passive'): ('son-in-law', 'daughter-in-law', 'child-in-law'),
    ('spouse', 'mutual'): ('husband', 'wife', 'spouse'),
    ('sibling', 'mutual'): ('brother', 'sister', 'sibling'),
    ('colleague', 'mutual'): ('colleague', 'colleague', 'colleague'),
}


def kinship_label(name, side, gender):
    forms = KINSHIP_FORMS.get((name, side), (name, name, name))
    return forms[0] if gender == 'm' else forms[1] if gender == 'f' else forms[2]


def run():
    base_dir = os.getcwd()
    xml_dir = os.path.join(base_dir, 'inscriptions')
    output_dir = os.path.join(base_dir, 'docs', 'pages')
    output_file = os.path.join(output_dir, 'people.html')

    if not os.path.exists(xml_dir):
        return

    people_data = {}
    # Dictionary to map xml:id → full name (for relationship links)
    people_names = {}

    with PySaxonProcessor(license=False) as proc:
        xpath_processor = proc.new_xpath_processor()
        # sorted: the order of the cards' links and lines must not depend on
        # the order in which the file system lists the files
        files = sorted(f for f in os.listdir(xml_dir) if f.lower().endswith('.xml'))
        # (file, xml:id) of every person, to check the targets of relations
        person_index = set()

        # FIRST PASS: collect all names
        for filename in files:
            xml_path = os.path.join(xml_dir, filename)
            try:
                node = proc.parse_xml(xml_file_name=xml_path)
                xpath_processor.set_context(xdm_item=node)
                
                persons = xpath_processor.evaluate("//*[local-name()='person' or local-name()='personGrp']")
                if persons is not None and persons.size > 0:
                    for i in range(persons.size):
                        person = persons.item_at(i)
                        xpath_processor.set_context(xdm_item=person)
                        
                        # ID
                        p_id = get_xml_id(xpath_processor)
                        
                        if p_id:
                            full_name_item = xpath_processor.evaluate(".//*[local-name()='name'][@type='full']")
                            person_index.add((filename, p_id))
                            if full_name_item and full_name_item.size > 0:
                                people_names[p_id] = full_name_item.item_at(0).string_value.strip()
            except:
                pass

        # SECOND PASS: collect all data
        for filename in files:
            xml_path = os.path.join(xml_dir, filename)
            try:
                node = proc.parse_xml(xml_file_name=xml_path)
                xpath_processor.set_context(xdm_item=node)
                
                # Inscription title
                title_item = xpath_processor.evaluate("//*[local-name()='titleStmt']/*[local-name()='title'][1]")
                if title_item and title_item.size > 0:
                    display_title = title_item.item_at(0).string_value.strip()
                else:
                    display_title = filename
                target_link = "inscriptions/" + filename.replace('.xml', '.html')

                # Find all persons
                persons = xpath_processor.evaluate("//*[local-name()='person' or local-name()='personGrp']")
                
                if persons is not None and persons.size > 0:
                    for i in range(persons.size):
                        person = persons.item_at(i)
                        xpath_processor.set_context(xdm_item=person)
                        
                        # ID
                        p_id = get_xml_id(xpath_processor)
                        if p_id:
                            print(f"  File {filename}, person {i}: xml:id = '{p_id}'")
                        
                        # Fallback: generate automatic ID
                        if not p_id or p_id == "":
                            p_id = f"p_{filename}_{i}"
                        
                        print(f"DEBUG: File {filename}, person {i}, ID found: {p_id}")

                        # Detect if this is a group: <personGrp>, or the older
                        # <person role="group">
                        is_group = False
                        try:
                            if xpath_processor.evaluate_single("local-name()").string_value == 'personGrp':
                                is_group = True
                            role_attr = xpath_processor.evaluate("@role")
                            if role_attr and role_attr.size > 0:
                                role_attr_val = role_attr.item_at(0).string_value.strip().lower()
                                if role_attr_val == 'group':
                                    is_group = True
                        except:
                            pass

                        # If already exists, add link and merge notes if different
                        if p_id in people_data:
                            people_data[p_id]['links'].append({'title': display_title, 'url': target_link})
                            
                            # Add notes if not already present
                            note_elements_new = xpath_processor.evaluate(PERSON_ENTRIES)
                            if note_elements_new and note_elements_new.size > 0:
                                for j in range(note_elements_new.size):
                                    new_note = read_note(note_elements_new.item_at(j), proc.new_xpath_processor())

                                    existing = None
                                    for candidate in people_data[p_id]['notes']:
                                        if note_key(candidate) == note_key(new_note):
                                            existing = candidate
                                            break

                                    if existing is None:
                                        people_data[p_id]['notes'].append(new_note)
                                    elif existing['cert'] != new_note['cert']:
                                        # The same statement is certain in one file and
                                        # doubtful in another. Keep the cautious reading
                                        # and report it, so the divergence can be fixed
                                        # in the XML rather than silently smoothed over.
                                        print(f"  WARNING {p_id}: '{new_note['value']}' is "
                                              f"cert={existing['cert']} elsewhere and "
                                              f"cert={new_note['cert']} in {filename}")
                                        if new_note['cert'] == 'low':
                                            existing['cert'] = 'low'

                            
                            continue

                        # All names
                        names_data = []
                        name_elements = xpath_processor.evaluate(".//*[local-name()='persName']/*[local-name()='name']")
                        if name_elements and name_elements.size > 0:
                            for j in range(name_elements.size):
                                name_elem = name_elements.item_at(j)
                                name_type = name_elem.get_attribute_value("type") or "name"
                                if name_type == "full":
                                    continue
                                name_value = name_elem.string_value.strip()
                                nymref = name_elem.get_attribute_value("nymRef")
                                
                                names_data.append({
                                    'type': name_type,
                                    'value': name_value,
                                    'nymref': nymref
                                })

                        # Full name for title
                        full_name_item = xpath_processor.evaluate(".//*[local-name()='name'][@type='full']")
                        if full_name_item and full_name_item.size > 0:
                            p_name = full_name_item.item_at(0).string_value.strip()
                        else:
                            p_name = "Unknown"

                        # Gender
                        g_item = xpath_processor.evaluate(".//*[local-name()='gender']")
                        if g_item and g_item.size > 0:
                            p_gender = g_item.item_at(0).string_value.strip()
                        else:
                            p_gender = "unknown"

                        # Notes
                        notes_data = []
                        occupation = None
                        note_elements = xpath_processor.evaluate(PERSON_ENTRIES)
                        if note_elements and note_elements.size > 0:
                            for j in range(note_elements.size):
                                note = read_note(note_elements.item_at(j), proc.new_xpath_processor())
                                notes_data.append(note)

                                if note['type'] == "occupation":
                                    occupation = note['value']

                        # Silhouette logic
                        img = None
                        if is_group:
                            # Group silhouettes
                            if occupation in ['soldier', 'soldier?']:
                                img = "silhouette_group_soldiers.png"
                            elif occupation in ['civilian', 'civilian?', 'civil', 'civil?']:
                                img = "silhouette_group_civilians.png"
                        elif p_gender == 'f':
                            img = "silhouette_female.png"
                        elif p_gender == 'm':
                            if occupation in ['civilian', 'civilian?', 'civil', 'civil?']:
                                img = "silhouette_civilian.png"
                            elif occupation in ['soldier', 'soldier?']:
                                img = "silhouette_soldier.png"
                            elif occupation in ['fabricensis', 'fabricensis?']:
                                img = "silhouette_fabricensis.png"
                            elif occupation in ['functionary', 'functionary?']:
                                img = "silhouette_functionary.png"

                        people_data[p_id] = {
                            'id': p_id,
                            'name': p_name,
                            'gender': p_gender,
                            'is_group': is_group,
                            'names': names_data,
                            'notes': notes_data,
                            'img': img,
                            'links': [{'title': display_title, 'url': target_link}]
                        }
                        
            except Exception as e:
                print(f"Error on {filename}: {e}")

        # THIRD PASS: personal relationships, from <listRelation type="personal">.
        # Each relation gives a RELATIONSHIP line to every person it names, with
        # the label in that person's gender and a link to the other person.
        # A relation recorded in two files yields one line.
        def resolve(token, filename):
            """'#id' or './file.xml#id' -> bare id, or None if no such person."""
            if '#' not in token:
                return None
            file_part, pid = token.split('#', 1)
            target_file = os.path.basename(file_part) if file_part else filename
            if (target_file, pid) not in person_index:
                return None
            return pid

        def unique(tokens):
            seen = []
            for t in tokens:
                if t not in seen:
                    seen.append(t)
            return seen

        for filename in files:
            xml_path = os.path.join(xml_dir, filename)
            try:
                node = proc.parse_xml(xml_file_name=xml_path)
                xpath_processor.set_context(xdm_item=node)
                rels = xpath_processor.evaluate(
                    "//*[local-name()='listRelation'][@type='personal']/*[local-name()='relation']")
                if rels is None or rels.size == 0:
                    continue
                for i in range(rels.size):
                    rel = rels.item_at(i)
                    name = (rel.get_attribute_value("name") or "").strip()
                    cert = rel.get_attribute_value("cert")
                    mutual = unique((rel.get_attribute_value("mutual") or "").split())
                    active = unique((rel.get_attribute_value("active") or "").split())
                    passive = unique((rel.get_attribute_value("passive") or "").split())
                    where = f"{filename}, relation {i + 1} ({name or 'no @name'})"

                    # Malformed relations are reported and skipped, never guessed.
                    if not name:
                        print(f"  WARNING {where}: relation without @name, skipped")
                        continue
                    if mutual and (active or passive):
                        print(f"  WARNING {where}: @mutual together with @active/@passive, skipped")
                        continue
                    if not mutual and not (active and passive):
                        print(f"  WARNING {where}: needs @mutual, or both @active and @passive; skipped")
                        continue
                    if mutual and len(mutual) < 2:
                        print(f"  WARNING {where}: @mutual names fewer than two people, skipped")
                        continue
                    if mutual and name in DIRECTED_NAMES:
                        print(f"  WARNING {where}: '{name}' has a direction, but is written with @mutual")
                    if not mutual and name in MUTUAL_NAMES:
                        print(f"  WARNING {where}: '{name}' is symmetric, but is written with @active/@passive")
                    if name not in MUTUAL_NAMES | DIRECTED_NAMES:
                        print(f"  WARNING {where}: no gendered forms for '{name}', shown as written")

                    # Every token must name a person; otherwise the relation is
                    # reported once and only its valid pairs are kept.
                    for token in (mutual or active + passive):
                        if resolve(token, filename) is None:
                            print(f"  WARNING {where}: '{token}' points to no person, its pairs skipped")

                    # Every pair the relation states, as (me, side, other).
                    if mutual:
                        pairs = [(me, 'mutual', other) for me in mutual for other in mutual if other != me]
                    else:
                        pairs = []
                        for a in active:
                            for b in passive:
                                if a == b:
                                    print(f"  WARNING {where}: {a} is both @active and @passive, pair skipped")
                                    continue
                                pairs.append((a, 'active', b))
                                pairs.append((b, 'passive', a))
                        # keep the lines of each person together, in the order of the XML
                        pairs.sort(key=lambda x: 0 if x[1] == 'active' else 1)

                    for me, side, other in pairs:
                        pid = resolve(me, filename)
                        other_id = resolve(other, filename)
                        if pid is None or other_id is None:
                            continue
                        if pid not in people_data:
                            print(f"  WARNING {where}: no card for '{pid}', pair skipped")
                            continue
                        # a symmetric name written with a direction still gets the
                        # symmetric forms (husband/wife), on both sides
                        form_side = 'mutual' if name in MUTUAL_NAMES else side
                        new_note = {
                            'type': 'relationship',
                            'value': kinship_label(name, form_side, people_data[pid]['gender']),
                            'corresp': other,
                            'cert': cert,
                        }
                        existing = None
                        for candidate in people_data[pid]['notes']:
                            if note_key(candidate) == note_key(new_note):
                                existing = candidate
                                break
                        if existing is None:
                            people_data[pid]['notes'].append(new_note)
                        elif existing['cert'] != new_note['cert']:
                            print(f"  WARNING {pid}: '{new_note['value']}' is "
                                  f"cert={existing['cert']} elsewhere and "
                                  f"cert={new_note['cert']} in {filename}")
                            if new_note['cert'] == 'low':
                                existing['cert'] = 'low'
            except Exception as e:
                print(f"Error on {filename}: {e}")

    # Helper: capitalize first letter of a string
    def cap(s):
        return s[0].upper() + s[1:] if s else s

    # Helper: the Krummrey-Panciera question mark, produced from @cert at
    # display time rather than typed into the XML.
    def label(note):
        text = cap(note['value'])
        if note.get('cert') == 'low':
            text += '?'
        return text

    # Card generation
    cards = ""
    for pid in sorted(people_data.keys(), key=lambda x: people_data[x]['name']):
        p = people_data[pid]
        
        # Prepare data-* attributes for JavaScript filters
        data_attrs = []
        data_attrs.append(f'data-gender="{p["gender"]}"')
        
        # Collect all values for filters
        # lists, not sets: a set comes out in a different order at every run,
        # so the page would change at each build with the same data
        gens_vals = []
        origin_vals = []
        occupation_val = ""
        role_vals = []
        relationship_vals = []
        
        for name in p['names']:
            if name['type'] == 'gens' and name['value']:
                if name['value'] not in gens_vals:
                    gens_vals.append(name['value'])
            if name['type'] == 'cognomen' and name.get('nymref'):
                if name['nymref'] not in origin_vals:
                    origin_vals.append(name['nymref'])
        
        for note in p['notes']:
            if note['type'] == 'occupation':
                occupation_val = note['value']
            elif note['type'] == 'role':
                role_vals.append(note['value'])
            elif note['type'] == 'relationship':
                relationship_vals.append(note['value'])
        
        data_attrs.append(f'data-gens="{",".join(gens_vals)}"')
        data_attrs.append(f'data-origin="{",".join(origin_vals)}"')
        data_attrs.append(f'data-occupation="{occupation_val}"')
        data_attrs.append(f'data-role="{",".join(role_vals)}"')
        data_attrs.append(f'data-relationship="{",".join(relationship_vals)}"')
        data_attrs.append(f'data-name="{p["name"].lower()}"')
        if p.get('is_group'):
            data_attrs.append('data-group="true"')
        
        data_attrs_str = " ".join(data_attrs)
        
        # Image
        img_html = ""
        if p['img']:
            img_html = f'<img src="../images/silhouette/{p["img"]}" alt="silhouette">'
        
        # Build dl
        dl_content = ""
        
        # Names
        for name in p['names']:
            dl_content += f"<dt>{name['type'].upper()}</dt><dd>{cap(name['value'])}</dd>"
            if name['type'] == 'cognomen' and name['nymref']:
                dl_content += f"<dt>ORIGIN (of the cognomen {cap(name['value'])})</dt><dd>{cap(name['nymref'])}</dd>"
        
        # Gender
        gender_display = "Male" if p['gender'] == 'm' else ("Female" if p['gender'] == 'f' else "Unknown")
        dl_content += f"<dt>GENDER</dt><dd>{gender_display}</dd>"

        # Group
        if p.get('is_group'):
            dl_content += "<dt>TYPE</dt><dd>Group</dd>"
        
        # Notes (occupation, role, relationship)
        # Group notes by type to combine values (e.g. role: "dedicator & deceased")
        notes_grouped = OrderedDict()
        for note in p['notes']:
            n_type = note['type']
            if n_type not in notes_grouped:
                notes_grouped[n_type] = []
            notes_grouped[n_type].append(note)
        
        for n_type, notes_list in notes_grouped.items():
            note_type_upper = n_type.upper()
            
            if n_type == 'relationship':
                # Each relationship gets its own line (different targets)
                for note in notes_list:
                    if note['corresp']:
                        corresp_raw = note['corresp']
                        corresp_id = corresp_raw.split('#')[-1] if '#' in corresp_raw else corresp_raw
                        corresp_name = people_names.get(corresp_id, corresp_id)
                        dl_content += f"<dt>{note_type_upper}</dt><dd>{label(note)} (→ <a href=\"#{corresp_id}\">{corresp_name}</a>)</dd>"
                    else:
                        dl_content += f"<dt>{note_type_upper}</dt><dd>{label(note)}</dd>"
            else:
                # Combine values with " & " (e.g. "Dedicator & Deceased")
                combined = " & ".join(label(n) for n in notes_list)
                dl_content += f"<dt>{note_type_upper}</dt><dd>{combined}</dd>"
        
        # Inscriptions
        links_str = " - ".join([f'<a href="{l["url"]}">{l["title"]}</a>' for l in p['links']])
        dl_content += f"<dt>INSCRIPTION(S)</dt><dd>{links_str}</dd>"
        
        cards += f"""
        <div class="person" id="{p['id']}" {data_attrs_str}>
            {img_html}
            <h3>{p['name']}</h3>
            <dl>
                {dl_content}
            </dl>
        </div>"""

    # Full HTML template with inline CSS and JavaScript
    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Prosopographic Records | Tituli Concordienses</title>
    <link rel="stylesheet" href="../css/style.css">
</head>
<body>
    <header class="site-header">
        <h1 class="main_title"><strong><em>Tituli Concordienses</em></strong></h1>
        <h2 class="main_subtitle"><strong><em>Sepulcretum orientale</em> – The Eastern Necropolis of <em>Iulia Concordia</em></strong></h2>
        <nav class="navbar">
            <ul class="menu">
                <li><a href="../index.html">Home</a></li>
                <li><a href="./inscriptions.html">Inscriptions</a></li>
                <li><a href="people.html">People</a></li>
                <li><a href="./map.html">Map</a></li>
                <li class="dropdown">
                    <a href="#">Study &amp; Context ▾</a>
                    <ul class="submenu">
                        <li><a href="./context/history.html">History</a></li>
                        <li><a href="./context/about_people.html">About People Buried</a></li>
                        <li><a href="./context/supports.html">Supports &amp; Monuments</a></li>
                        <li><a href="./context/chronology.html">Dating &amp; Chronology</a></li>
                    </ul>
                </li>
                <li><a href="./krummrey-panciera_epidoc.html">Krummrey-Panciera Conventions &amp; EpiDoc</a></li>
                <li class="dropdown">
                    <a href="#">References ▾</a>
                    <ul class="submenu">
                        <li><a href="./references/bibliography.html">Bibliography</a></li>
                        <li><a href="./references/corpora_databases.html">Corpora and Databases</a></li>
                      </ul>
                </li>
            </ul>
        </nav>
    </header>
    <main class="container">
        <h2>People in the Inscriptions</h2>
        
        <div class="search-filter-section">
            <div class="search-box">
                <input type="text" id="searchInput" placeholder="Search by name..." />
                <button id="searchBtn">🔍</button>
                <span id="resultCount" class="result-count">Showing: <strong id="countCurrent">{len(people_data)}</strong>/<strong id="countTotal">{len(people_data)}</strong></span>
            </div>
        </div>
        
        <div class="people-container">
            <aside class="filters-sidebar">
                <h3>Filters</h3>
                
                <div class="filter-group">
                    <h4>Gender</h4>
                    <div class="filter-options" id="filterGender"></div>
                </div>
                
                <div class="filter-group">
                    <h4>Gens</h4>
                    <div class="filter-options" id="filterGens"></div>
                    <button class="show-more" id="showMoreGens" style="display:none">+ more</button>
                </div>
                
                <div class="filter-group">
                    <h4>Origin</h4>
                    <div class="filter-options" id="filterOrigin"></div>
                    <button class="show-more" id="showMoreOrigin" style="display:none">+ more</button>
                </div>
                
                <div class="filter-group">
                    <h4>Occupation</h4>
                    <div class="filter-options" id="filterOccupation"></div>
                </div>
                
                <div class="filter-group">
                    <h4>Role</h4>
                    <div class="filter-options" id="filterRole"></div>
                    <button class="show-more" id="showMoreRole" style="display:none">+ more</button>
                </div>
                
                <div class="filter-group">
                    <h4>Relationship</h4>
                    <div class="filter-options" id="filterRelationship"></div>
                    <button class="show-more" id="showMoreRelationship" style="display:none">+ more</button>
                </div>
                
                <button id="clearFilters" class="clear-btn">Clear all filters</button>
            </aside>
            
            <div class="people-list" id="peopleList">
                {cards if cards else "<p>No people found.</p>"}
            </div>
        </div>
        
        <div class="pagination-controls" id="paginationControls">
            <button id="prevPage" class="page-btn" disabled>&laquo; Prev</button>
            <span id="pageNumbers" class="page-numbers"></span>
            <button id="nextPage" class="page-btn">Next &raquo;</button>
            <div class="page-size-selector">
                <label for="pageSize">Per page:</label>
                <select id="pageSize">
                    <option value="12">12</option>
                    <option value="24" selected>24</option>
                    <option value="48">48</option>
                    <option value="0">All</option>
                </select>
            </div>
        </div>
    </main>
    <style>
        /* Search and filter section */
        .search-filter-section {{
            margin: 20px 0;
            padding: 15px;
            background: rgba(255, 255, 252, 0.6);
            border-left: 5px solid #8B3A3A;
            box-shadow: 0 2px 10px rgba(0,0,0,0.03);
        }}
        .search-box {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        #searchInput {{
            flex: 1;
            padding: 10px;
            border: 1px solid rgba(139, 58, 58, 0.3);
            border-radius: 2px;
            font-size: 14px;
            font-family: 'Cardo', serif;
            background: white;
        }}
        #searchInput:focus {{
            outline: none;
            border-color: #8B3A3A;
        }}
        #searchBtn {{
            padding: 10px 20px;
            background: #8B3A3A;
            color: #FDFaf0;
            border: none;
            border-radius: 2px;
            cursor: pointer;
            font-family: 'Cardo', serif;
            transition: background 0.2s ease;
        }}
        #searchBtn:hover {{
            background: #6D2D2D;
        }}
        .result-count {{
            font-size: 14px;
            color: #2c3e50;
            font-family: 'Cardo', serif;
        }}
        .result-count strong {{
            color: #8B3A3A;
        }}
        
        /* Container with sidebar and list */
        .people-container {{
            display: flex;
            gap: 20px;
            margin-top: 20px;
        }}
        
        /* Filters sidebar */
        .filters-sidebar {{
            width: 250px;
            flex-shrink: 0;
            background: rgba(255, 255, 252, 0.6);
            border-left: 5px solid #8B3A3A;
            padding: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.03);
            height: fit-content;
            max-height: calc(100vh - 100px);
            overflow-y: auto;
            position: sticky;
            top: 20px;
        }}
        .filters-sidebar::-webkit-scrollbar {{
            width: 8px;
        }}
        .filters-sidebar::-webkit-scrollbar-track {{
            background: rgba(239, 235, 216, 0.3);
            border-radius: 2px;
        }}
        .filters-sidebar::-webkit-scrollbar-thumb {{
            background: #8B3A3A;
            border-radius: 2px;
        }}
        .filters-sidebar::-webkit-scrollbar-thumb:hover {{
            background: #6D2D2D;
        }}
        .filters-sidebar h3 {{
            margin-top: 0;
            margin-bottom: 15px;
            font-size: 1.2rem;
            color: #6D2D2D;
            font-family: 'Cardo', serif;
            text-align: left;
            border-bottom: 1px solid rgba(139, 58, 58, 0.2);
            padding-bottom: 5px;
        }}
        .filter-group {{
            margin-bottom: 20px;
        }}
        .filter-group h4 {{
            font-size: 0.85rem;
            margin: 0 0 10px 0;
            color: #8B3A3A;
            font-weight: bold;
            font-family: 'Cardo', serif;
            text-transform: uppercase;
            letter-spacing: 0.8px;
        }}
        .filter-options {{
            display: flex;
            flex-direction: column;
            gap: 5px;
        }}
        .filter-option {{
            display: grid;
            grid-template-columns: auto 1fr auto;
            align-items: center;
            gap: 8px;
            font-size: 13px;
            cursor: pointer;
            padding: 3px 0;
            font-family: 'Cardo', serif;
        }}
        .filter-option input[type="checkbox"] {{
            cursor: pointer;
            margin: 0;
            accent-color: #8B3A3A;
        }}
        .filter-option label {{
            cursor: pointer;
            text-align: left;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            color: #2c3e50;
        }}
        .filter-option:hover label {{
            color: #8B3A3A;
        }}
        .filter-count {{
            color: #888;
            font-size: 12px;
            justify-self: end;
        }}
        .show-more {{
            background: none;
            border: none;
            color: #8B3A3A;
            cursor: pointer;
            font-size: 12px;
            padding: 5px 0;
            text-decoration: underline;
            font-family: 'Cardo', serif;
        }}
        .show-more:hover {{
            color: #6D2D2D;
            text-decoration-style: solid;
        }}
        .clear-btn {{
            width: 100%;
            padding: 10px;
            background: #8B3A3A;
            color: #FDFaf0;
            border: none;
            border-radius: 2px;
            cursor: pointer;
            font-size: 13px;
            margin-top: 10px;
            font-family: 'Cardo', serif;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            transition: background 0.2s ease;
        }}
        .clear-btn:hover {{
            background: #6D2D2D;
        }}
        
        /* People list */
        .people-list {{
            flex: 1;
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
            gap: 20px;
        }}
        .person.hidden {{
            display: none;
        }}
        /* the card reached through a link is highlighted for a moment */
        .person.person-target {{
            animation: person-target 2.5s ease-out;
        }}
        @keyframes person-target {{
            0%, 40% {{ box-shadow: 0 0 0 3px #6D2D2D; }}
            100% {{ box-shadow: 0 0 0 3px transparent; }}
        }}
        
        /* Responsive */
        @media (max-width: 768px) {{
            .people-container {{
                flex-direction: column;
            }}
            .filters-sidebar {{
                width: 100%;
                position: relative;
                top: 0;
                max-height: none;
            }}
            .people-list {{
                grid-template-columns: 1fr;
            }}
            .pagination-controls {{
                flex-wrap: wrap;
            }}
        }}

        /* Pagination */
        .pagination-controls {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
            margin: 30px 0 20px;
            padding: 15px;
            background: rgba(255, 255, 252, 0.6);
            border-left: 5px solid #8B3A3A;
            box-shadow: 0 2px 10px rgba(0,0,0,0.03);
            font-family: 'Cardo', serif;
        }}
        .page-btn {{
            padding: 8px 16px;
            background: #8B3A3A;
            color: #FDFaf0;
            border: none;
            border-radius: 2px;
            cursor: pointer;
            font-family: 'Cardo', serif;
            font-size: 14px;
            transition: background 0.2s ease;
        }}
        .page-btn:hover:not(:disabled) {{
            background: #6D2D2D;
        }}
        .page-btn:disabled {{
            background: #bbb;
            cursor: not-allowed;
        }}
        .page-numbers {{
            display: flex;
            gap: 4px;
            align-items: center;
        }}
        .page-num {{
            padding: 6px 12px;
            border: 1px solid rgba(139, 58, 58, 0.3);
            background: white;
            cursor: pointer;
            font-family: 'Cardo', serif;
            font-size: 14px;
            border-radius: 2px;
            color: #2c3e50;
            transition: all 0.2s ease;
        }}
        .page-num:hover {{
            border-color: #8B3A3A;
            color: #8B3A3A;
        }}
        .page-num.active {{
            background: #8B3A3A;
            color: #FDFaf0;
            border-color: #8B3A3A;
            font-weight: bold;
        }}
        .page-ellipsis {{
            padding: 6px 4px;
            color: #888;
            font-family: 'Cardo', serif;
        }}
        .page-size-selector {{
            margin-left: 20px;
            font-size: 13px;
            color: #2c3e50;
        }}
        .page-size-selector select {{
            padding: 6px 8px;
            border: 1px solid rgba(139, 58, 58, 0.3);
            border-radius: 2px;
            font-family: 'Cardo', serif;
            font-size: 13px;
            background: white;
            cursor: pointer;
            color: #2c3e50;
        }}
        .page-size-selector select:focus {{
            outline: none;
            border-color: #8B3A3A;
        }}
    </style>
    <footer>
      <p><strong><em>Tituli Concordienses</em></strong> – The Eastern Necropolis of <em>Iulia Concordia</em></p>
      <p>&copy; 2026 Leonardo Battistella · Contact: <a href="mailto:info@tituliconcordienses.eu">info@tituliconcordienses.eu</a></p>
      <p>Originated as an MA thesis in Digital and Public Humanities, Ca’ Foscari University of Venice. A non-commercial, open-access research project.</p>
      <p>Data: CC BY 4.0 · Code: MIT · Cite as: <a href="https://doi.org/10.5281/zenodo.22995898">doi:10.5281/zenodo.22995898</a> · Source on <a href="https://github.com/EasternNecropolisofConcordia/EasternNecropolisofConcordia_EpiDoc_project">GitHub</a></p>
      <p>________________________________________________________________________________________________________________________________</p>
      <p>Images are not covered by these licences. Images provided by the Ministry of Culture – Regional Directorate of National Museums of Veneto (Italy) are for non-commercial and non-profit use only.</p>
      <p>Any use of these images is strictly prohibited unless specifically authorized by the Regional Directorate of National Museums of Veneto.</p>
    </footer>
    <script>
    // =============================================
    // 1. FILTERS + PAGINATION
    // =============================================
    document.addEventListener('DOMContentLoaded', function() {{
        const peopleCards = document.querySelectorAll('.person');
        const totalCount = peopleCards.length;

        // Pagination state
        let currentPage = 1;
        let itemsPerPage = parseInt(document.getElementById('pageSize').value) || 24;
        let filteredCards = [];

        // Collect filter values from cards
        const filterData = {{
            gender: {{}}, gens: {{}}, origin: {{}},
            occupation: {{}}, role: {{}}, relationship: {{}}
        }};

        peopleCards.forEach(card => {{
            const gender = card.getAttribute('data-gender');
            if (gender) filterData.gender[gender] = (filterData.gender[gender] || 0) + 1;

            const gens = card.getAttribute('data-gens');
            if (gens) gens.split(',').filter(g => g).forEach(g => {{
                filterData.gens[g] = (filterData.gens[g] || 0) + 1;
            }});

            const origin = card.getAttribute('data-origin');
            if (origin) origin.split(',').filter(o => o).forEach(o => {{
                filterData.origin[o] = (filterData.origin[o] || 0) + 1;
            }});

            const occupation = card.getAttribute('data-occupation');
            if (occupation) filterData.occupation[occupation] = (filterData.occupation[occupation] || 0) + 1;

            const role = card.getAttribute('data-role');
            if (role) role.split(',').filter(r => r).forEach(r => {{
                filterData.role[r] = (filterData.role[r] || 0) + 1;
            }});

            const relationship = card.getAttribute('data-relationship');
            if (relationship) relationship.split(',').filter(r => r).forEach(r => {{
                filterData.relationship[r] = (filterData.relationship[r] || 0) + 1;
            }});
        }});

        // Populate sidebar filters
        populateFilter('filterGender', filterData.gender, 'gender');
        populateFilter('filterGens', filterData.gens, 'gens', 5);
        populateFilter('filterOrigin', filterData.origin, 'origin', 5);
        populateFilter('filterOccupation', filterData.occupation, 'occupation');
        populateFilter('filterRole', filterData.role, 'role', 5);
        populateFilter('filterRelationship', filterData.relationship, 'relationship', 5);

        function populateFilter(containerId, data, attribute, limit) {{
            const container = document.getElementById(containerId);
            const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);

            entries.forEach(([value, count], index) => {{
                const option = createFilterOption(value, count, attribute);
                if (limit && index >= limit) {{
                    option.style.display = 'none';
                    option.classList.add('extra-option');
                }}
                container.appendChild(option);
            }});

            if (limit && entries.length > limit) {{
                const showMoreBtn = document.getElementById('showMore' + containerId.replace('filter', ''));
                if (showMoreBtn) {{
                    showMoreBtn.style.display = 'block';
                    showMoreBtn.addEventListener('click', function() {{
                        container.querySelectorAll('.extra-option').forEach(opt => opt.style.display = 'flex');
                        showMoreBtn.style.display = 'none';
                    }});
                }}
            }}
        }}

        function createFilterOption(value, count, attribute) {{
            const div = document.createElement('div');
            div.className = 'filter-option';

            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.id = 'filter_' + attribute + '_' + value;
            checkbox.value = value;
            checkbox.dataset.attribute = attribute;

            const label = document.createElement('label');
            label.htmlFor = checkbox.id;
            let displayValue = value;
            if (attribute === 'gender') {{
                displayValue = value === 'm' ? 'Male' : (value === 'f' ? 'Female' : 'Unknown');
            }}
            label.textContent = displayValue.charAt(0).toUpperCase() + displayValue.slice(1);

            const countSpan = document.createElement('span');
            countSpan.className = 'filter-count';
            countSpan.textContent = '(' + count + ')';

            div.appendChild(checkbox);
            div.appendChild(label);
            div.appendChild(countSpan);

            checkbox.addEventListener('change', function() {{
                currentPage = 1;
                applyFilters();
            }});

            return div;
        }}

        // Search
        const searchInput = document.getElementById('searchInput');
        const searchBtn   = document.getElementById('searchBtn');

        searchInput.addEventListener('input', function() {{ currentPage = 1; applyFilters(); }});
        searchBtn.addEventListener('click',   function() {{ currentPage = 1; applyFilters(); }});

        // Clear all
        document.getElementById('clearFilters').addEventListener('click', function() {{
            document.querySelectorAll('.filter-option input[type="checkbox"]').forEach(cb => cb.checked = false);
            searchInput.value = '';
            currentPage = 1;
            applyFilters();
        }});

        // Pagination controls
        document.getElementById('prevPage').addEventListener('click', function() {{
            if (currentPage > 1) {{ currentPage--; renderPage(); scrollToList(); }}
        }});
        document.getElementById('nextPage').addEventListener('click', function() {{
            if (currentPage < getTotalPages()) {{ currentPage++; renderPage(); scrollToList(); }}
        }});
        document.getElementById('pageSize').addEventListener('change', function() {{
            itemsPerPage = parseInt(this.value) || 0;
            currentPage = 1;
            renderPage();
        }});

        function scrollToList() {{
            var el = document.getElementById('peopleList');
            if (el) el.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
        }}

        function getTotalPages() {{
            if (itemsPerPage === 0) return 1;
            return Math.max(1, Math.ceil(filteredCards.length / itemsPerPage));
        }}

        // ---------- applyFilters ----------
        function applyFilters() {{
            const searchTerm = searchInput.value.toLowerCase().trim();
            const af = {{ gender: [], gens: [], origin: [], occupation: [], role: [], relationship: [] }};

            document.querySelectorAll('.filter-option input[type="checkbox"]:checked').forEach(cb => {{
                af[cb.dataset.attribute].push(cb.value);
            }});

            filteredCards = [];

            peopleCards.forEach(card => {{
                let ok = true;

                if (searchTerm) {{
                    if (!(card.getAttribute('data-name') || '').includes(searchTerm)) ok = false;
                }}
                if (ok && af.gender.length > 0) {{
                    if (!af.gender.includes(card.getAttribute('data-gender'))) ok = false;
                }}
                if (ok && af.gens.length > 0) {{
                    const v = (card.getAttribute('data-gens') || '').split(',').filter(Boolean);
                    if (!v.some(g => af.gens.includes(g))) ok = false;
                }}
                if (ok && af.origin.length > 0) {{
                    const v = (card.getAttribute('data-origin') || '').split(',').filter(Boolean);
                    if (!v.some(o => af.origin.includes(o))) ok = false;
                }}
                if (ok && af.occupation.length > 0) {{
                    if (!af.occupation.includes(card.getAttribute('data-occupation'))) ok = false;
                }}
                if (ok && af.role.length > 0) {{
                    const v = (card.getAttribute('data-role') || '').split(',').filter(Boolean);
                    if (!v.some(r => af.role.includes(r))) ok = false;
                }}
                if (ok && af.relationship.length > 0) {{
                    const v = (card.getAttribute('data-relationship') || '').split(',').filter(Boolean);
                    if (!v.some(r => af.relationship.includes(r))) ok = false;
                }}

                if (ok) filteredCards.push(card);
            }});

            document.getElementById('countCurrent').textContent = filteredCards.length;
            document.getElementById('countTotal').textContent   = totalCount;

            var tp = getTotalPages();
            if (currentPage > tp) currentPage = tp;
            renderPage();
        }}

        // ---------- renderPage ----------
        function renderPage() {{
            var tp    = getTotalPages();
            var start = (itemsPerPage === 0) ? 0 : (currentPage - 1) * itemsPerPage;
            var end   = (itemsPerPage === 0) ? filteredCards.length : start + itemsPerPage;

            peopleCards.forEach(c => c.classList.add('hidden'));
            filteredCards.forEach((c, i) => {{ if (i >= start && i < end) c.classList.remove('hidden'); }});

            updatePaginationUI(tp);
        }}

        function updatePaginationUI(totalPages) {{
            var prevBtn     = document.getElementById('prevPage');
            var nextBtn     = document.getElementById('nextPage');
            var pageNumbers = document.getElementById('pageNumbers');
            var controls    = document.getElementById('paginationControls');

            prevBtn.disabled = (currentPage <= 1);
            nextBtn.disabled = (currentPage >= totalPages);
            controls.style.display = (totalPages <= 1 && itemsPerPage === 0) ? 'none' : 'flex';

            pageNumbers.innerHTML = '';
            var maxVis = 7, pages = [];

            if (totalPages <= maxVis) {{
                for (var i = 1; i <= totalPages; i++) pages.push(i);
            }} else {{
                pages.push(1);
                if (currentPage > 3) pages.push('...');
                var rs = Math.max(2, currentPage - 1);
                var re = Math.min(totalPages - 1, currentPage + 1);
                if (currentPage <= 3)              re = Math.min(4, totalPages - 1);
                if (currentPage >= totalPages - 2) rs = Math.max(totalPages - 3, 2);
                for (var i = rs; i <= re; i++) pages.push(i);
                if (currentPage < totalPages - 2) pages.push('...');
                pages.push(totalPages);
            }}

            pages.forEach(function(p) {{
                if (p === '...') {{
                    var span = document.createElement('span');
                    span.className = 'page-ellipsis';
                    span.textContent = '\u2026';
                    pageNumbers.appendChild(span);
                }} else {{
                    var btn = document.createElement('button');
                    btn.className = 'page-num' + (p === currentPage ? ' active' : '');
                    btn.textContent = p;
                    btn.addEventListener('click', (function(page) {{
                        return function() {{ currentPage = page; renderPage(); scrollToList(); }};
                    }})(p));
                    pageNumbers.appendChild(btn);
                }}
            }});
        }}

        // ---------- Links to a person's card ----------
        // The cards are paginated and may be hidden by a filter, so a plain
        // #id link cannot reach a card that is not on the current page:
        // open the card's page first, then scroll to it.
        function showCard(id) {{
            var card = document.getElementById(id);
            if (!card || !card.classList.contains('person')) return false;
            if (filteredCards.indexOf(card) === -1) {{
                // the card is hidden by a filter or by the search: clear them
                document.querySelectorAll('.filter-option input[type="checkbox"]').forEach(cb => cb.checked = false);
                searchInput.value = '';
                applyFilters();
            }}
            var idx = filteredCards.indexOf(card);
            if (idx === -1) return false;
            currentPage = (itemsPerPage === 0) ? 1 : Math.floor(idx / itemsPerPage) + 1;
            renderPage();
            // instant: the site's CSS makes scrolling smooth, which over a long
            // distance can be cut short when the layout changes
            card.scrollIntoView({{ behavior: 'instant', block: 'center' }});
            card.classList.remove('person-target');
            void card.offsetWidth;  // restart the highlight if it is already running
            card.classList.add('person-target');
            return true;
        }}

        function idFromHash() {{
            return location.hash ? decodeURIComponent(location.hash.slice(1)) : '';
        }}

        // A click on a link to another card (the RELATIONSHIP lines)
        document.getElementById('peopleList').addEventListener('click', function(e) {{
            var a = e.target.closest('a[href^="#"]');
            if (!a) return;
            var id = decodeURIComponent(a.getAttribute('href').slice(1));
            if (showCard(id)) {{
                e.preventDefault();
                history.pushState(null, '', '#' + encodeURIComponent(id));
            }}
        }});
        // The browser's back and forward buttons, and a #id typed in the address bar
        window.addEventListener('popstate', function() {{ if (idFromHash()) showCard(idFromHash()); }});
        window.addEventListener('hashchange', function() {{ if (idFromHash()) showCard(idFromHash()); }});

        // Initial render; a page opened as people.html#id shows that card,
        // again once the images have loaded, since they change the layout
        applyFilters();
        if (idFromHash()) showCard(idFromHash());
        window.addEventListener('load', function() {{ if (idFromHash()) showCard(idFromHash()); }});
    }});

    // =============================================
    // 2. STICKY HEADER (peek on hover)
    // =============================================
    (function() {{
        var header = document.querySelector('.site-header');
        if (!header) return;
        var headerH = header.offsetHeight;
        var peeking = false;

        window.addEventListener('scroll', function() {{
            if (window.scrollY <= headerH) {{
                header.classList.remove('header-fixed', 'header-animate', 'header-visible');
                peeking = false;
            }} else if (!peeking) {{
                header.classList.add('header-fixed');
                header.classList.remove('header-animate', 'header-visible');
            }}
        }});

        document.addEventListener('mousemove', function(e) {{
            if (window.scrollY <= headerH) return;
            if (e.clientY < 40 && !peeking) {{
                header.classList.add('header-fixed', 'header-animate', 'header-visible');
                peeking = true;
            }} else if (e.clientY > headerH && peeking) {{
                header.classList.remove('header-visible');
                peeking = false;
            }}
        }});
    }})();
    </script>
</body>
</html>"""

    os.makedirs(output_dir, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(full_html)
    print(f"Done: Page generated with {len(people_data)} people.")

if __name__ == "__main__":
    run()
