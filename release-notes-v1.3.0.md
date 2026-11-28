# v1.3.0 — Person records: relationships, states and groups

This release changes how people are encoded. Relationships between people are
now formal relations instead of notes, the occupation, rank and unit of a
person are recorded with the element TEI and EpiDoc provide for them, and
groups are encoded as groups. No reading of the editions has changed. The
scripts and the stylesheet that build the website were updated with the data,
so the two must be used together.

## Personal relationships

- The 111 relationship notes of version 1.2.1 are now 54 `<relation>` elements
  in a `<listRelation type="personal">`, in 37 inscriptions. It records kinship
  and the bond between colleagues; the acts by which a tomb was procured or
  entrusted stay in their own `<listRelation>`.
- Relationship names are gender-neutral. The gendered form shown on the website
  (father, mother, husband, wife, son, daughter…) is produced from the person's
  `<gender>`, so that it is not stated twice.
- Relationships with a direction (`parent`, `grandparent`, `parent-in-law`) use
  `@active` and `@passive`: every person in `@active` holds the role towards
  every person in `@passive`, so that two parents of one child are a single
  relation.
- Symmetric relationships (`spouse`, `sibling`, `colleague`) use `@mutual` and
  name two people each, one relation for each bond. A person recorded with a
  different spouse in two inscriptions has two `spouse` relations (Fl.
  Romulianus; Cocceius Ursus).
- A relationship with a person recorded in another inscription points to that
  file (`./eutychiana.xml#eutyches`), is recorded in both files, and is kept
  apart from the relationships read in the text of the inscription.
- The colleague relations of Fl. Andia and Fl. Iovinianus, previously recorded
  on one side only, are now complete.
- The two unknown spouses of the *coniuges ignoti* are no longer marked as
  uncertain.

## Occupation, rank and unit

- 185 notes are now `<state>` elements, with the value in a `<label>`:
  occupation (121), rank (36) and unit (`numerus`, 28). EpiDoc does not include
  the TEI elements `<occupation>` and `<affiliation>`; `<state>` is its element
  for a status attributed to a person.
- The unit points with `@ref` to the same organization as the `<rs>` that names
  it in the edition (26 people; the unit of two is unknown).
- The role of a person in the inscription remains a `<note type="role">`.

## Groups and unnamed people

- The three groups — the Flavii Servilii and the colleagues of Fl. Cascinivus
  and of Fl. Iovinianus — are now `<personGrp>` instead of
  `<person role="group">`.
- Unnamed people have a descriptive name in English, the language of the
  website: *Unknown colleagues*, *Unknown husband*, *Unknown wife*. The lost
  cognomen of the wife of Cocceius Ursus is recorded as `[---]`, and her
  inscription is now *The Inscription of Ursus and his Unknown Wife*.
- `<gender>` is written in one form throughout: the redundant `@value` was
  removed from eight people.
- The origin of the cognomen of Cocceius Ursus, who is recorded in two
  inscriptions, is now the same in both.

## Website

- The pages read relationships from `<listRelation type="personal">`, with a
  line for every pair of people a relation names. Malformed relations are
  reported by `people.py` and left out rather than guessed; a relationship
  recorded in two files is shown once.
- Links to people recorded in another inscription now work and show the
  person's name (the families of Eutychis and Eutychiana, and the two records of
  Aurelia Dionisia); they previously pointed to the XML file and showed no
  name. A duplicated line on Aurelia Dionisia's profile was removed.
- On the People page, a link to another person's profile now reaches it: the
  page turns to the profile's page of results, clears a filter or search that
  hides it, and highlights it. Since the page was split into pages of results,
  such links did nothing when the profile was not on the current one.
- The People page no longer changes from one build to the next when the data
  have not changed: files, *gentes* and cognomen origins are read in a fixed
  order.
- The map reads the occupation from `<state>`.
- When several commits arrive in quick succession, only the latest run of the
  workflow publishes the site.
- `taxonomy.xml` documents the conventions for person records and relations.

## Known issues

- Seven military units and the veterans of Concordia are referenced but not yet
  in `organizations.xml`. The same holds for the general `commendatio` formula
  in `taxonomy.xml`. These pointers will resolve once the entries are added.
- The emperors named in dating formulae are not yet in an authority file.
- The inscription files still carry their own copy of the taxonomies.
- Twelve inscriptions remain marked as unfinished.
