# Adding a research note

[Library](README.md) | [Catalog](catalog.json) | [Previous names](legacy-paths.md)

1. Check [the register](notes.json) and open work for overlap. Reuse a note for a correction. For a new topic, reserve the next unused three-digit number in the register. Never recycle a number. The permanent identifier is AI-SAFE2-RN followed by the number, for example AI-SAFE2-RN-087.
2. Supply a concise title, subject, release evidence, status, cited controls and aliases. Use an empty alias list for new notes. Record unknown origin as unverified. Use first_commit_date, publication_date and last_content_review for distinct dates. Enter null when unverified. Keep the original source date separate from publication and editorial review. A title change needs the old name and commit in the lookup register and a repository-wide reference migration.
3. Use the filename function in scripts/research_library.py. Example: 087-Revision-Bound-Clause-Evidence-and-Source-Disposition.md. Preserve common acronyms. Exclude version labels and decision codes. For decision notes update research_path in the owning requirements, source dispositions and affected control projections. For standalone notes copy the [template](template.md) to the registered path.
4. Run python scripts/research_library.py and python scripts/generate_v35_documents.py from the root. Refresh affected control mirrors, the Rosetta explorer and dashboard. Stage the new and removed paths together, then run python scripts/generate_page_map.py.
5. Run both generators with --check plus python scripts/check_v35_contracts.py. Review the diff for citation accuracy, old main links and preserved history. Publish the change as one PR. Each external link to a previous main path must be updated by its owner.

The catalog uses the requirements register for current decision IDs, clause IDs, status and primary control. Standalone reports retain their own claims and citations. Never infer an assessment result from an index entry.
