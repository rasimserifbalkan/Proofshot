# Proofshot

**Proofshot** is a Windows desktop application that captures web pages into verifiable evidence packages. It opens the target URL in a separate Microsoft Edge (or Google Chrome) profile via CDP and records full-page screenshots, network logs, and SHA-256 manifests into a structured case folder.

All features—including RFC 3161 timestamping, PDF reports, HTML/WARC archiving, video recording, scrolling capture, and batch URL capture—are **100% Free & Open Source** under the [MIT License](LICENSE).

- **Website:** https://gelkansoft.com/proofshot/
- **Repository:** https://github.com/rasimserifbalkan/Proofshot

## Features

- **Full-page screenshot & scrolling capture** via browser CDP
- **SHA-256 manifest & package verification** for tamper detection
- **RFC 3161 trusted timestamps** from independent Time Stamping Authorities
- **PDF evidence reports** with capture metadata and hashes
- **MHTML & WARC web archiving**
- **Video recording** (Qt Multimedia, no separate FFmpeg download required)
- **Batch URL capture**

## Requirements

- Windows 10/11 (x64)
- Python 3.12+
- Microsoft Edge or Google Chrome installed

## Running from Source

```bash
pip install -r requirements-dev.txt
python giris.py
```

Or run as a module:

```bash
python -m webproof.main
```

## Running Tests

```bash
python -m compileall -q webproof
python -m pytest -q
```

Network-dependent tests (marked with `@pytest.mark.ag`) are excluded by default. To run them:

```bash
python -m pytest -q -m ag
```

## Project Structure

- `webproof/cekirdek/` — Pure Python core (case management, SHA-256 manifest, RFC 3161, report model, WARC, integrity verification)
- `webproof/sistem/` — Windows & browser integration (CDP, Job Object, capture engine, TSA, certificate chain, settings)
- `webproof/arayuz/` — PySide6 user interface
- `webproof/diller/`, `webproof/yardim/` — Localization (EN/TR) and built-in help
- `araclar/` — Build, signing, installer, and third-party license notices
- `tests/` — `pytest` test suite

## Disclaimer

Proofshot documents how a web page appeared from your computer at the time of capture. It does not replace a notarized record or guarantee admissibility in legal proceedings. Pages requiring authentication are captured in an isolated profile without existing session cookies.

## License

MIT License — Copyright (c) 2026 Rasim Serif Balkan / Gelkansoft. See [LICENSE](LICENSE) for details.
