# Contributing

For import bugs, provide a minimal synthetic CSV, the Python version, the command, and expected output. Do not attach unpublished data or signed-in account information. Add a unit test for behavior changes. Run `python -m unittest discover -s tests -v` before opening a pull request.

Potential next feature: import a documented subset of raw TOPAS scorer files, starting with one scalar scorer per file. A contribution should include a redistribution-safe fixture and a precise description of supported layouts.
