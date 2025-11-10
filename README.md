# DOCX to HTML Framework

This lightweight framework converts `.docx` files placed in `./docx-pages` into HTML pages inside `./html-pages`, extracting embedded images into `./html-pages/images`.

## Features
- Batch converts all `.docx` files in the input directory.
- Extracts images with unique filenames.
- Generates standalone, minimally styled HTML documents.
- CLI flags for custom input/output directories and cleaning old HTML files.

## Requirements
Install Python 3.10+ and dependencies:

```bash
pip install -r requirements.txt
```

## Usage
Place your Word documents (`.docx`) into `./docx-pages` then run:

```bash
python convert_docx_to_html.py
```
Converted HTML files will appear in `./html-pages` and images in `./html-pages/images`.

## view web pages
Run the commands

```bash
cd html-pages
```
```bash
python3 -m http.server 8000
```

### Optional Arguments
```bash
python convert_docx_to_html.py --input ./docx-pages --output ./html-pages --clean
```
- `--input/-i`  Change input directory.
- `--output/-o` Change output directory.
- `--clean`     Remove existing HTML files before converting.
