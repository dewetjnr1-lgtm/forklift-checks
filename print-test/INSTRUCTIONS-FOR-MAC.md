# Print a Christmas tree - instructions for Claude Code / Codex on Chris's Mac

Goal: print a one-page Christmas tree PDF on the home Wi-Fi printer, as a test that Pepper can route a print job through the boys to the Mac.

Steps:
1. Download print_christmas_tree.py from this folder (raw link below).
2. Run: python3 print_christmas_tree.py
   - It creates ~/Downloads/christmas-tree.pdf (A4, tree + star + baubles + "Merry Christmas").
   - It prints the PDF to the default printer with lp.
3. If printing fails, run lpstat -p to list printers, set the home printer as default (lpoptions -d <name>) or print with lp -d <name> ~/Downloads/christmas-tree.pdf, then report what happened.
4. Report back to Chris in one line: printed OK, or the exact error.

Notes: Python 3 standard library only, nothing to install. The script was written by Codex via Pepper and checked by Pepper (PDF generation verified; print step needs the Mac).
