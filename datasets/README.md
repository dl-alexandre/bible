# Bible datasets

Each UTF-8 file uses a book name, a chapter heading such as `Chapter 1`, and one numbered verse per line. The checked-in files support offline builds.

## Reproduce the import

Download the four [source archives](../DATA_SOURCES.md) and extract the `*_vpl.txt` files into one directory. Run these commands from the repository root.

```sh
python3 scripts/import_vpl.py /path/to/extracted/files
python3 scripts/check_datasets.py datasets
./scripts/build.sh
```

Review upstream changes before updating the pinned hashes in the importer. Keep each edition’s own numbering and leave empty source verses absent. Every build checks the chapter JSON against the source text and verifies each cross-reference before replacing the output.
