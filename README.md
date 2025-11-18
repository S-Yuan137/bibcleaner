# bibcleaner

A small, single-file Python utility to normalize BibTeX journal fields. It recognizes many astronomy and physics journals and can convert `journal` fields to one of three output formats:

- `cmd` — LaTeX command (e.g. `\apj`)
- `abbr` — common abbreviation (e.g. `ApJ`)
- `full` — full journal name (e.g. "The Astrophysical Journal")

The script is implemented in `bib_cleaner.py` and uses an internal `JOURNAL_DB` dictionary for mappings.

**Requirements**:

- Python 3.8+ (no external dependencies)

**Quick Start**:

From the project root:

```powershell
# Convert `test.bib` journal fields to abbreviations and write to the `cleaned.bib` file
python bib_cleaner.py -f abbr -i test.bib -o cleaned.bib -v
```

**Usage**:

```powershell
python bib_cleaner.py -f <cmd|abbr|full> -i <input_file_or_glob> -o <output_file_or_dir> [-v]
```

- `-f/--format`: required; target format (`cmd`, `abbr`, or `full`).
- `-i/--input`: required; input filepath or glob pattern (e.g. `*.bib`).
- `-o/--output`: required; output file path or directory. If multiple input files are matched or the output path ends with `/`, the script treats the output as a directory and writes files with the same names.
- `-v/--verbose`: optional; print per-line conversion details.

**Behavior notes**:

- The script only writes output files when actual changes are made (it avoids rewriting unchanged files).
- Journal lines are detected by searching for a `journal = ...` field and supports braces `{...}`, quoted `"..."`, and bare values.
- Matching is robust: LaTeX commands, abbreviations, and full names are recognized; there is also a fuzzy word-sequence matcher to allow partial matches for multi-word full names.
- The journal database is the `JOURNAL_DB` dictionary inside `bib_cleaner.py`. To add or improve mappings, edit this dictionary and re-run the script.

**Example**:

```powershell
# Convert to LaTeX commands and overwrite a single output file
python bib_cleaner.py -f cmd -i my_raw.bib -o cleaned.bib -v
```

**Contributing**:

If you'd like to contribute, feel free to submit issues or pull requests.

**License**

MIT License. Free to use and modify. :)
