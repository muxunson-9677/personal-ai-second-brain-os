# Canonical Brain Directory

This directory holds durable open-file assets. Application services write canonical objects only through repository ports; generated candidates enter `07_staging` before curation. SQLite databases and logs belong under ignored runtime paths and can be rebuilt from these files and audit events.

Do not place secrets here. Do not overwrite Raw files with summaries. Do not manually invent execution or capability metrics.
