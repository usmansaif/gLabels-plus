#!/usr/bin/env python3
"""
Build the gLabels Plus website into ../docs (served by GitHub Pages).

    python3 website/build.py

Each page body lives in website/pages/<name>.html. This script wraps it with the
shared header and footer and adds per-page SEO metadata: title, description,
canonical URL, Open Graph / Twitter cards and JSON-LD structured data. It also
writes sitemap.xml, robots.txt and llms.txt. Only the Python standard library
is used.

Shared data (FAQ, barcode presets, release notes) is defined once here, so the
visible text and the structured data always match.
"""

import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT.parent / "docs"

SITE_URL = "https://glabels.usmansaif.com/"
REPO_URL = "https://github.com/usmansaif/gLabels-plus"
RELEASES_URL = REPO_URL + "/releases"
NAME = "gLabels Plus"
VERSION = "5.1.8"
RELEASE_DATE = "2026-12-31"          # ISO date of the release named by VERSION
UPDATED = "2026-12-31"               # last site update; a page or post can set its own "updated"
RELEASE_TAG = "v" + VERSION          # GitHub release tag the download buttons fall back to
PKG_VERSION = "5.1"                  # version string used in the release asset file names
DOWNLOAD_BASE = f"{RELEASES_URL}/download/{RELEASE_TAG}/"
# Release asset file names, keyed by the {{dl_<key>}} placeholder used in pages.
DOWNLOADS = {
    "deb": f"glabels-qt_{PKG_VERSION}-1_amd64.deb",
    "rpm": f"glabels-qt-{PKG_VERSION}-1.x86_64.rpm",
    "appimage": f"glabels-qt-{PKG_VERSION}-x86_64.AppImage",
    "linux_tar": f"glabels-qt-{PKG_VERSION}-linux-x86_64.tar.gz",
    "win_exe": f"glabels-qt-{PKG_VERSION}-windows-x64.exe",
    "win_zip": f"glabels-qt-{PKG_VERSION}-windows-x64.zip",
    "mac_dmg": f"glabels-qt-{PKG_VERSION}-macos-arm64.dmg",
    "mac_tar": f"glabels-qt-{PKG_VERSION}-macos-arm64.tar.gz",
}
INDEXNOW_KEY = "09cba460bdca511dcb630501c6a4d1a4"   # public key file that lets Bing and others verify IndexNow pings
CONTACT_URL = "https://usmansaif.com/en/contact"   # custom barcode label printing solutions
MAINTAINER = {"@type": "Person", "@id": SITE_URL + "#maintainer", "name": "Usman Saif",
              "url": "https://usmansaif.com", "jobTitle": "Maintainer of gLabels Plus"}
OG_IMAGE = SITE_URL + "images/screenshots/editor.png"

# Design with Claude (Tools > Connect AI > Claude, the Claude chat panel).
# None until a published release includes it; then that version, e.g. "5.1.4". Pages show a
# "New in <version>" tag from then on, and the feature list, comparison table and structured
# data only claim it once it can be downloaded.
CLAUDE_VERSION = "5.1.4"
CLAUDE_TAG = (f'<span class="new-tag">New in {CLAUDE_VERSION}</span>' if CLAUDE_VERSION else "")
CLAUDE_WHEN = (f"Included from version {CLAUDE_VERSION}." if CLAUDE_VERSION
               else "It arrives in the next release.")


# --------------------------------------------------------------------------
# Shared data
# --------------------------------------------------------------------------

# (size mm, size in, typical use, width mm, height mm)
PRESETS = [
    ("30 × 15", "1.18 × 0.59", "Mini / Jewelry Tag", 30, 15),
    ("38 × 25", "1.50 × 0.98", "Compact Retail & Stock", 38, 25),
    ("38.1 × 25.4", "1.50 × 1.00", "Compact Retail & Logistics", 38.1, 25.4),
    ("40 × 30", "1.57 × 1.18", "Healthcare & Asset Tag", 40, 30),
    ("50 × 25", "1.97 × 0.98", "Standard Retail / MRP", 50, 25),
    ("50.8 × 25.4", "2.00 × 1.00", "Compact Barcode Label", 50.8, 25.4),
    ("50 × 30", "1.97 × 1.18", "Product / Shelf Label", 50, 30),
    ("50 × 50", "1.97 × 1.97", "Square Retail / Product", 50, 50),
    ("52 × 38", "2.05 × 1.50", "Compact Shelf / Bin ID", 52, 38),
    ("57 × 32", "2.24 × 1.26", "Small Retail & Logistics", 57, 32),
    ("60 × 40", "2.36 × 1.57", "Mid-Size Warehouse / Retail", 60, 40),
    ("76 × 38", "2.99 × 1.50", "Courier & Warehouse", 76, 38),
    ("76 × 50", "2.99 × 1.97", "Stock Control & Packing", 76, 50),
    ("76 × 51", "3.00 × 2.00", "Inventory / Warehouse", 76, 51),
    ("80 × 50", "3.15 × 1.97", "Wide Product & Box ID", 80, 50),
    ("89 × 28", "3.50 × 1.10", "Address / Dymo 30252", 89, 28),
    ("100 × 50", "3.94 × 1.97", "Box / Tray Marking", 100, 50),
    ("100 × 100", "3.94 × 3.94", "Pallet / Warehouse Tracking", 100, 100),
    ("100 × 150", "3.94 × 5.91", "Shipping & Courier (4×6)", 100, 150),
    ("101.6 × 76.2", "4.00 × 3.00", "Outer Box Logistics", 101.6, 76.2),
    ("101.6 × 101.6", "4.00 × 4.00", "Pallet / Location Square", 101.6, 101.6),
    ("101.6 × 152.4", "4.00 × 6.00", "Exact 4×6″ Zebra Shipping", 101.6, 152.4),
    ("102 × 38", "4.02 × 1.50", "Long Barcode / ID Strip", 102, 38),
    ("102 × 50", "4.02 × 1.97", "Carton & Inventory", 102, 50),
]

# Keyboard tool shortcuts (key, tool)
TOOL_KEYS = [("V", "Select"), ("T", "Text"), ("R", "Box"), ("L", "Line"), ("O", "Ellipse"),
             ("I", "Image"), ("B", "Barcode"), ("M", "Measure"), ("E", "Erase (delete) the selection")]

# Latest additions, shown as highlight cards on whats-new.html.
# icon: key into ICONS; keys: show TOOL_KEYS chips; how: where to find it in the app;
# short: optional one-line text for the home teaser and llms.txt (defaults to summary).
LATEST = [
    dict(icon="ai", title="Design labels with Claude",
         summary="Describe the label you need in your own words and Claude picks the label stock, lays out text, barcodes, QR codes and symbols, checks a preview and fixes anything that doesn't fit. Every change appears in the editor as it happens, and Ctrl+Z undoes any step. Works with Claude Code on your computer and your own Claude account, or connect the Claude Desktop app.",
         short="Describe a label in your own words and Claude picks the stock, lays out text, barcodes, QR codes and symbols, checks a preview and fixes what doesn't fit, while you watch in the editor.",
         how="<b>Tools &gt; Connect AI &gt; Claude</b> once · then the Claude panel (<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>K</kbd>)"),
    dict(icon="symbols", title="Social media logos and your own symbols",
         summary="31 social media and review logos (Facebook, Instagram, X, TikTok, YouTube, WhatsApp, LinkedIn, Google, Tripadvisor and more) join the symbols, now 151 in all. Add your own SVG files as symbols too; they stay on your computer and appear under My Symbols.",
         how="<b>Tools &gt; Insert Symbol</b> &gt; <b>Social media</b> category · <b>Add Your Own</b> for SVG files"),
    dict(icon="ribbon", title="Ribbon and label cost estimator",
         summary="Work out how many label rolls and thermal transfer ribbons a job needs and what they cost. Choose a product from the library or enter the label size, gap, labels across, labels per roll and roll price, the ribbon length and price, and how many labels you need. As you type you get the ribbons and rolls to buy with their amounts, what is left over, and the cost per label. Choose any currency; direct thermal jobs leave the ribbon out.",
         short="Tools &gt; Ribbon &amp; Label Cost Estimator works out the label rolls and thermal transfer ribbons a job needs, the amount to buy and the cost per label, in any currency. Enter the label size, gap, labels across, labels per roll, roll price, ribbon length and ribbon price; direct thermal jobs leave the ribbon out.",
         how="<b>Tools &gt; Ribbon &amp; Label Cost Estimator</b> · save the estimate as PDF, PNG or text"),
    dict(icon="symbols", title="Symbols for thermal labels",
         summary="151 solid black symbols that print sharply on thermal printers: handling marks (Fragile, This Way Up, Keep Dry), hazard and care signs, food marks (Keep Refrigerated, Vegetarian, Gluten Free, allergens), contact icons (phone, email, website, location), social media logos, delivery, shop, check boxes, stars and arrows.",
         how="<b>Tools &gt; Insert Symbol</b> (<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Y</kbd>) · the window stays open while you add more"),
    dict(icon="curve", title="Curved text for round labels",
         summary="Set text along an arc, round a circle, round a box or on a wave, or draw any circle, ellipse, box or line and put the text on it. Start angle turns the words round the curve a degree at a time, and distance from edge moves them in or out.",
         how="<b>Objects &gt; Put Text on Shape</b> · <b>Text</b> tab &gt; <b>Path</b>, <b>Start angle</b>, <b>Distance from edge</b>"),
    dict(icon="sticker", title="Sticker labels for thermal printers",
         summary="15 black and white sticker designs up to 4 in (101.6 mm) wide: round, oval, square and rectangle designs for cookies, bakery products, cottage food, jam, honey, candles, soap, coffee, cake boxes, spice jars, thank-you notes and box seals. Curved text around round labels, simple line drawings and clean type that prints sharply on a direct thermal printer.",
         how="<b>File &gt; New from Sample</b> &gt; <b>Stickers</b> · replace the sample business name with your own"),
    dict(icon="samples", title="Sample label library",
         summary="28 ready-made designs to start from: shipping label (4×6), sales receipt, A4 invoice, SKU, product, barcode, price tag, asset tag, address, bin location, carton/pallet, food date and QR code labels, plus 15 black and white stickers. Each one opens as an untitled copy, so the sample itself never changes.",
         how="<b>File &gt; New from Sample</b> or <b>Start from a sample</b> on the welcome screen · <b>File &gt; Save as Template</b> adds your own"),
    dict(icon="guides", title="Smart guides and snapping",
         summary="While you move or resize, red lines show the distance to the nearest object or label edge in your chosen units (mm, inches, points...). Objects snap to other objects' edges and centers and to the label's edges and center.",
         how="Just drag an object · hold <kbd>Ctrl</kbd> while dragging to turn snapping off"),
    dict(icon="ruler", title="Measure tool",
         summary="Measure anywhere on the label: between objects, to the label edge, or any two points. Shows the length, plus width × height for diagonal lines.",
         how="Press <kbd>M</kbd> or the ruler button · <kbd>Shift</kbd> keeps the line straight · <kbd>Esc</kbd> clears it"),
    dict(icon="layers", title="Layer groups and names",
         summary="Name your objects and organize them into collapsible groups in the Objects panel. Select a group to move, align or lock all of it at once.",
         how="<kbd>Ctrl</kbd>+<kbd>G</kbd> to group · double-click or <kbd>F2</kbd> to rename · toolbar at the top of the Objects panel"),
    dict(icon="keyboard", title="Single-key tool shortcuts", wide=True, keys=True,
         summary="Pick any drawing tool with one key, no menus needed.",
         how="Hover a toolbar button to see its key · change them in <b>Edit &gt; Keyboard Shortcuts</b>"),
    dict(icon="search", title="Quick font search",
         summary="Type part of a font name (<i>mono</i>, <i>sans</i>) in the Family box and pick from matches shown in their own typeface.",
         how="Press <kbd>Enter</kbd> or click a match to apply"),
    dict(icon="language", title="Urdu labels in Nastaliq",
         summary="Noto Nastaliq Urdu (regular and bold) is built in, so Urdu text is shaped and printed in true Nastaliq on every computer, even without the font installed.",
         how="Type <i>urdu</i> in the Family box · Left, Center and Right align right-to-left text exactly as shown"),
    dict(icon="folder", title="Projects",
         summary="Keep each business or client's labels together in one folder that's easy to back up or share.",
         how="<b>File &gt; New Project</b> · right-click to rename, duplicate or remove"),
    dict(icon="page", title="Page selector",
         summary="Change the page (product) at any time. Objects keep their positions and sizes, and one Undo reverts it.",
         how="Toolbar, next to Units · <b>Edit &gt; Page Setup</b> (<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>P</kbd>)"),
    dict(icon="barcode", title="24 barcode label sizes",
         summary="Thermal roll presets for Zebra, TSC, Xprinter and Godex, from 30 × 15 mm jewelry tags to 4 × 6″ shipping labels.",
         how="Product chooser &gt; <b>Barcode labels</b> category"),
]
LATEST_MINOR = [
    "The Recent list tidies itself: labels you deleted, moved or renamed are removed, while labels on a disconnected drive stay",
    "Watch Claude work: objects appear on the label one by one as Claude writes them, with the current step and time shown",
    "Paste pictures and screenshots into the Claude chat, or drop files anywhere on it; attachments show a preview",
    "New Claude chat start screen with suggestions that fit the label you have open",
    "Resize a group or several objects at once: drag a corner of the selection box, proportions stay locked",
    "Text boxes grow to fit when you pick a bigger font, around their alignment and within the label",
    "Esc on the Print page goes back to the editor",
    "Attach files to Claude chat messages: drop, paste or pick a logo or data file",
    "Install Claude Code from the chat panel or Tools &gt; Connect AI &gt; Claude, then connect it in one step",
    "Ready for Flatpak: new application ID io.github.usmansaif.gLabels-plus and a scalable app icon",
    "Rotate objects with the mouse: drag just outside a corner, Shift snaps to 15 degrees",
    "Objects panel toolbar and right-click menu: rename, lock, duplicate, group, reorder and delete",
    "Duplicate objects in one click",
    "Readable selected rows on the welcome screen",
    "Startup splash screen with loading progress",
    "Windows always open maximized",
    "gLabels Plus icon on every window and dialog",
]

ICONS = {
    "ribbon": '<path d="M4 7a3 3 0 0 1 3-3h0a3 3 0 0 1 3 3v10a3 3 0 0 1-3 3h0a3 3 0 0 1-3-3z"/><path d="M7 4h11v13a3 3 0 0 1-3 3H7"/><path d="M13 9h2.5a1.5 1.5 0 0 1 0 3h-1a1.5 1.5 0 0 0 0 3H17M15 8v1M15 15v1"/>',
    "keyboard": '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "page": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    "language": '<path d="M4 5h9M8.5 3v2M6 5c0 4 2.5 7 6 8M11 5c0 3.5-2.5 7-7 9"/><path d="m13 21 4-9 4 9M14.5 18h5"/>',
    "barcode": '<path d="M4 5v14M7 5v14M11 5v14M14 5v14M17 5v14M20 5v14"/>',
    "guides": '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="14" y="13" width="6" height="7" rx="1"/><path d="M11 7.5h9M17 3v7M4 16.5h6M7 14v5"/>',
    "ruler": '<rect x="2" y="8" width="20" height="8" rx="1"/><path d="M6 8v3M10 8v4M14 8v3M18 8v4"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "symbols": '<path d="M12 3l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.4 6.8 19.1l1-5.8L3.5 9.2l5.9-.9z"/>',
    "curve": '<path d="M4 17a8 8 0 0 1 16 0"/><path d="M8 17h.01M12 9h.01M16 17h.01"/>',
    "ai": '<path d="M10 3c.6 4.2 2.8 6.4 7 7-4.2.6-6.4 2.8-7 7-.6-4.2-2.8-6.4-7-7 4.2-.6 6.4-2.8 7-7z"/><path d="M18 14c.3 2 1.1 2.8 3 3-1.9.2-2.7 1-3 3-.3-2-1.1-2.8-3-3 1.9-.2 2.7-1 3-3z"/>',
    "sticker": '<circle cx="12" cy="12" r="9"/><path d="M7.5 9.5a6 6 0 0 1 9 0M8 15h8"/>',
    "samples": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
}


def highlight_text(h):
    """Flat one-line version of a highlight card (home teaser, llms.txt)."""
    return f"<b>{h['title']}</b>: {h.get('short', h['summary'])}"


# Release notes, mirrored from Help > What's New in the app (glabels/WhatsNewDialog.cpp)
RELEASE_NOTES = [
    ("Latest additions", [highlight_text(h) for h in LATEST] + LATEST_MINOR),
    ("Designing labels", [
        "<b>Rulers</b> along the top and left of the label. Click the units corner to switch units.",
        "<b>Objects panel</b> lists every object from top-most to bottom-most. Click the lock column to <b>lock</b> an object so it can't be selected or moved.",
        "<b>Name objects</b> and organize them into <b>layer groups</b> (<b>Ctrl+G</b>). A toolbar at the top of the Objects panel renames, locks, duplicates, groups, reorders and deletes the selection.",
        "<b>Smart guides</b> show red distance lines to nearby objects and the label edge while you move or resize, and objects snap to edges and centers (hold Ctrl to turn snapping off).",
        "<b>Measure tool</b> (<b>M</b>): drag between any two points to measure, in your chosen units.",
        "<b>Edit text in place</b>: double-click a text or barcode object (or press Enter/F2) to type directly on the label.",
        "<b>Live position and size</b> tooltip follows the cursor while you move, resize or draw objects.",
        "<b>Bring Forward / Send Backward</b> moves objects one layer at a time.",
        "<b>Rotation box</b> in the toolbar sets an exact angle for the selected objects.",
        "<b>Align to</b> the whole selection, the last selected object, or the label itself.",
        "Hold <b>Shift</b> with the arrow keys to nudge objects in larger steps.",
    ]),
    ("Mail merge", [
        "<b>Merge preview</b> shows real records on the label instead of field names, with First / Previous / Next / Last buttons to step through them.",
    ]),
    ("Products and templates", [
        "<b>Sample label library</b>: start from a ready-made shipping label, receipt, invoice, SKU, product, price, asset, address, bin, pallet, food date or QR code label, or one of 15 black and white <b>stickers</b> for bakery, cottage food, jar, candle, soap and coffee products. Opening a sample creates an untitled copy, so saving always asks for a new file name.",
        "<b>Save as Template</b> keeps your own designs under <b>My templates</b> in the sample library.",
        "<b>Redesigned product chooser</b>: search by brand, part number, description or size (for example <i>avery 5160</i> or <i>2x4</i>), with brand, category and size filters.",
        "<b>Grid and list views</b>, plus <b>favorites</b> and <b>recently used</b> products.",
        "<b>Also sold as</b>: see equivalent part numbers from other brands.",
        "The product template designer uses your preferred units and supports roll labels.",
    ]),
    ("Printing", [
        "<b>Click a label</b> in the print preview to choose where printing starts; Shift+click to choose the last label.",
        "Default <b>label outlines</b> and <b>crop marks</b> can be set in Preferences.",
    ]),
    ("Workspace", [
        "<b>New welcome screen</b> with quick actions and recent labels (right-click a label to remove it from the list).",
        "<b>Redesigned Preferences</b> with a search box and sections for general, appearance, editor and printing options.",
        "<b>Light and dark color schemes</b> and a choice of icon styles.",
        "<b>Custom keyboard shortcuts</b> for every menu command (<b>Edit &gt; Keyboard Shortcuts</b>).",
        "Show or hide <b>toolbars and panels</b>, and choose icon size and text style for the page buttons and toolbars.",
        "<b>Units selector</b> in the toolbar, and a zoom box that accepts typed values.",
        "Redesigned <b>About</b> window with About, Credits, System and License tabs, quick links to the website, source code, bug reports and donations, and one-click copy of version and system details for bug reports.",
        "Refreshed application icon and a new set of toolbar icons.",
    ]),
]

FAQ = [
    ("What is gLabels Plus?",
     "gLabels Plus is a free, open-source label and business card designer for Linux, Windows and macOS. It designs barcode, address, shipping and product labels, name badges, CD/DVD labels and business cards, with mail merge and over 1,800 ready-made templates. It is maintained by Usman Saif and built on gLabels by Jaye Evins."),
    ("Is gLabels Plus really free?",
     "Yes. gLabels Plus is free and open source under the GNU General Public License v3 or later. There is no trial period, no watermark and no account, and you may use it for business labels."),
    ("Which operating systems does gLabels Plus support?",
     "gLabels Plus runs on Linux (AppImage, .deb, .rpm, .tar.gz), Windows 10 and 11 (installer and portable .zip) and macOS (.dmg). It works fully offline."),
    ("Does gLabels Plus work with thermal label printers like Zebra, TSC or Xprinter?",
     "Yes. If your operating system can print to the printer, gLabels Plus can. It includes 24 barcode label presets for thermal roll printers, from 30 × 15 mm to 4 × 6 inch shipping labels, and you can define your own roll sizes."),
    ("Is gLabels Plus a free alternative to BarTender, ZebraDesigner or Avery Design & Print?",
     "Yes, for designing and printing barcode, product, address and shipping labels. gLabels Plus is free and open source, works offline on Windows, Linux and macOS, needs no account, and prints to any printer your computer can print to, including Zebra, TSC, Xprinter and Godex thermal printers. Avery sheet templates are built in, so you can design Avery labels without an internet connection. It prints through the normal printer driver and does not output printer languages such as ZPL."),
    ("Is there an offline alternative to Avery Design & Print Online?",
     "Yes. gLabels Plus is a free desktop program that designs and prints Avery labels without an internet connection or an account. Search for the Avery part number, such as 5160, 5163 or L7160, in the product chooser, then add text, images, barcodes or a CSV mail merge and print. Your label files stay on your own computer."),
    ("Is gLabels Plus an alternative to DYMO Connect?",
     "Yes, if your computer can print to your label printer through its normal driver. DYMO Connect is made for DYMO printers, while gLabels Plus is not tied to one brand and also runs on Linux. It includes templates for many DYMO labels, prints on sheet and thermal roll printers, and merges data from CSV files."),
    ("Can I generate bulk barcodes from a CSV file?",
     "Yes. Add a barcode object, set its data to a column from your CSV file, and gLabels Plus prints one label per row, each with its own barcode and text. Check the records in the live merge preview before printing, or print from scripts with glabels-batch-qt."),
    ("How do I make MRP barcode labels?",
     "Click New label in gLabels Plus, open the Barcode labels category and choose 50 × 25 mm or 38 × 25 mm. Press T to add the product name and MRP and B to add the barcode. To print many products, connect a CSV file with name, price and barcode columns, and each row prints as its own MRP label."),
    ("Can I print Urdu labels with gLabels Plus?",
     "Yes. gLabels Plus has the Noto Nastaliq Urdu font (regular and bold) built in, so Urdu text is shaped correctly in Nastaliq style on screen, in PDF and on paper, on Linux, Windows and macOS, even if the font is not installed. Urdu, English and numbers can be mixed on the same label, merged from a CSV file and printed next to barcodes."),
    ("Can you build a customized barcode label printing solution for my business?",
     "Yes. Usman Saif, the maintainer, builds customized barcode label printing solutions: label designs and templates, printing labels from your inventory, POS or ERP data, thermal printer setup for Zebra, TSC, Xprinter and Godex, and bilingual English and Urdu labels. Get in touch at usmansaif.com/en/contact."),
    ("Can gLabels Plus print Avery labels?",
     "Yes. gLabels Plus includes over 1,800 product templates from more than 70 brands, including Avery, Herma, Zweckform, Brother, Dymo, Uline and Worldlabel. Search by part number, for example avery 5160, in the product chooser."),
    ("Can I make barcodes and QR codes?",
     "Yes. gLabels Plus creates barcodes and QR codes, including EAN, UPC, Code 128, Code 39, DataMatrix and QR, using its built-in glbarcode++ library and optional GNU Barcode, Zint and libqrencode back ends."),
    ("How do I print labels from a spreadsheet (mail merge)?",
     "Save the spreadsheet as CSV, open the Merge page in gLabels Plus and choose the file. Insert merge fields into text or barcode objects, check the live merge preview, and print. Each record becomes one label."),
    ("How is gLabels Plus different from gLabels?",
     "gLabels Plus is built on gLabels-qt (gLabels 4). It adds Projects, a page selector, 24 thermal roll presets, single-key tool shortcuts, quick font search, a redesigned product chooser and Preferences, rulers, smart guides with snapping, a measure tool, an objects panel with layer names, groups and locking, and a refreshed interface. It opens existing .glabels files."),
    ("Does gLabels Plus have ready-made label designs?",
     "Yes. File > New from Sample opens a library of 28 ready-made designs: a 4×6 shipping label, an 80 mm sales receipt, an A4 invoice, SKU, product, barcode, sale price, asset tag, address, bin location, carton/pallet, food date and QR code labels, plus 15 black and white stickers for cookies, bakery products, cottage food, jam, honey, candles, soap, coffee, cake boxes, spice jars, thank-you notes and box seals. Each opens as an untitled copy, so you edit your text, save it under a new name and print, and the sample stays unchanged. Save your own designs with File > Save as Template."),
    ("Can I print round product stickers on a thermal label printer?",
     "Yes. gLabels Plus has 15 black and white sticker samples up to 4 inches (101.6 mm) wide, including 1.5, 2, 2.5 and 3 inch round stickers, an oval jar label and square and rectangle labels, for cookies, bakery products, cottage food, jam, honey, candles, soap, coffee and spice jars. They use only black and white, so they print sharply on direct thermal printers such as Zebra, TSC, Xprinter and Godex. Text can follow an arc or circle around the edge (Text tab > Path). Open one with File > New from Sample, choose Stickers, and type your own business name and product details."),
    ("Can I put curved text on a round label?",
     "Yes. Select a text object and choose a Path in the Text tab: Arc (top) for a name over the top of a round sticker, Arc (bottom) for a website or weight under the bottom that still reads the right way up, Circle to go all the way round, Rectangle or Wave. The curve fits the text box. You can also draw a circle, ellipse, box or line, select it with the text and choose Objects > Put Text on Shape. Start angle turns the text round the curve a degree at a time, and Distance from edge moves it in or out, for example round the outside of a circle logo."),
    ("Does gLabels Plus have symbols like Fragile, This Way Up or Keep Refrigerated?",
     "Yes. Tools > Insert Symbol (Ctrl+Shift+Y) opens 151 solid black symbols made to print sharply on thermal label printers: handling marks (Fragile, This Way Up, Keep Dry, Keep Away from Heat, Do Not Stack, Recyclable), food marks (Keep Refrigerated, Vegetarian and Non-Vegetarian, Gluten Free, Spicy, Microwave Safe), contact icons (phone, mobile, email, website, location, opening hours), social media logos (Facebook, Instagram, WhatsApp, TikTok and more), delivery and shop icons, check boxes, stars and arrows. Choose a size, press Insert, and the window stays open so you can add more. Symbols are saved inside the label file."),
    ("Can I design labels with AI, like Claude?",
     ("Yes. " if CLAUDE_VERSION else "Yes, from the next release. ") +
     "Connect Claude once in Tools > Connect AI > Claude, then describe the label in the Claude chat panel "
     "(Ctrl+Shift+K), for example a 4×6 shipping label with a tracking barcode and a QR code. Claude picks the "
     "label size, lays out text, barcodes, QR codes and symbols, checks a preview and fixes anything that "
     "doesn't fit. Every change appears in the editor as it happens and Ctrl+Z undoes it. The chat panel docks "
     "to any side of the window. It works with Claude Code installed on your computer and your own Claude "
     "account, and you can also connect the Claude Desktop app."),
    ("Does gLabels Plus work with Claude Code over MCP?",
     "Yes. gLabels Plus has a built-in MCP (Model Context Protocol) server that Claude Code and the Claude Desktop app can use to design labels. Connect it once in Tools > Connect AI > Claude. Claude can then create a label, add text, barcodes and QR codes, connect CSV data, check a preview and save or export a PDF in the open gLabels Plus window."),
    ("Does the Claude feature send my labels online?",
     "Only while you use it. The Claude feature is optional and stays off until you connect it. When you chat, "
     "Claude Code sends your message and the label you are working on to Anthropic so Claude can answer, under "
     "your own Claude account; gLabels Plus has no AI service or subscription of its own. In the chat panel "
     "Claude can only use the label tools and read files: it cannot run programs or change other files. "
     "Everything else in gLabels Plus works offline. Turn it off at any time in Tools > Connect AI > Claude."),
    ("My label sheet isn't listed. What can I do?",
     "Search by part number in the product chooser, because many sheets are listed under an equivalent brand. If it is still missing, use the built-in product template designer to measure and save it."),
    ("Where are my labels saved?",
     "On your own computer. Project labels are stored in Documents/gLabels Plus Projects, one folder per project, so you can back them up or share them like any other files. Nothing is uploaded."),
    ("What keyboard shortcuts does gLabels Plus have?",
     "Single keys pick tools: V Select, T Text, R Box, L Line, O Ellipse, I Image, B Barcode and E to erase the selection. Every menu command can also be given a custom shortcut in Edit > Keyboard Shortcuts."),
    ("How can I support gLabels Plus?",
     "Email the maintainer, Usman Saif, to donate or sponsor a feature, star the project on GitHub, report bugs, translate the app or contribute product templates."),
    ("How do I report a bug or request a feature?",
     "Open an issue on GitHub at github.com/usmansaif/gLabels-plus/issues. Pull requests, translations and new product templates are welcome."),
]

FAQ_HOME = 8   # questions shown (and marked up as FAQPage) on the home page

NAV = [("features.html", "Features"), ("download.html", "Download"), ("whats-new.html", "What's New"),
       ("blog.html", "Blog"), ("faq.html", "FAQ"), ("donate.html", "Donate")]

# Blog posts, newest first. The body of each lives in website/posts/<slug>.html.
# nav: short link text for the footer, which links every guide from every page.
# keywords: the searches the post is written to answer (from Google Keyword Planner).
BLOG = [
    dict(slug="glabels-for-windows", nav="gLabels for Windows", date="2026-12-28", read=4,
         title="gLabels for Windows: Free Download & Install Guide",
         h1="gLabels for Windows: free download and install guide",
         description="Download gLabels Plus for Windows 10 and 11, free: installer or portable .zip. Opens your old .glabels files. Linux and macOS packages too.",
         keywords="glabels for windows, glabels download, glabels windows installer, glabels 4, glabels-qt windows"),
    dict(slug="free-label-printing-software", nav="Free label printing software", date="2026-12-17", updated="2026-12-23", read=7,
         title="Free Label Printing Software: Design & Print Offline",
         h1="Free label printing software that works offline",
         description="Looking for free label printing software? Compare what to look for and design address, product, Avery sheet and thermal labels offline with gLabels Plus.",
         keywords="free label printing software, free label software, label design software, label maker software, avery label software"),
    dict(slug="thermal-printer-label-software", nav="Thermal label software", date="2026-12-14", updated="2026-12-28", read=6,
         title="Free Thermal Label Printer Software: Zebra, TSC, Xprinter",
         h1="Label software for TSC, Xprinter, Godex and Zebra thermal printers",
         description="Free thermal label printing software that works offline. Set up Xprinter, TSC, Godex and Zebra rolls and print sharp barcodes on Windows, Linux or Mac.",
         keywords="thermal printer software, label software for thermal printer, tsc label software, xprinter software, godex software, thermal label software"),
    dict(slug="barcode-maker", nav="Barcode maker", date="2026-12-11", updated="2026-12-23", read=6,
         title="Barcode Maker: How to Make and Print Barcode Labels for Free",
         h1="How to make and print barcode labels for free",
         description="Free barcode maker for Code 128, EAN-13, UPC-A and QR code labels. Choose the right barcode type and print on label sheets or a thermal printer.",
         keywords="barcode maker, barcode generator software, barcode label design software, generate bar code, barcode labels"),
    dict(slug="print-labels-from-excel", nav="Barcode labels from Excel", date="2026-12-08", updated="2026-12-28", read=6,
         title="How to Print Barcode Labels from Excel (Free, 6 Steps)",
         h1="How to print barcode labels from Excel",
         description="Turn an Excel sheet into barcode labels in 6 steps: save as CSV, choose a label, add your columns, preview every row and print. Free, no Word needed.",
         keywords="print labels from excel, mail merge labels, barcode labels from excel, excel to barcode labels"),
    dict(slug="zebra-label-software", nav="Zebra label software", date="2026-12-04", updated="2026-12-28", read=6,
         title="Zebra Label Software: A Free ZebraDesigner Alternative",
         h1="Zebra label software: a free ZebraDesigner alternative",
         description="Free Zebra label design and printing software. How gLabels Plus compares with ZebraDesigner, and how to set up 4×6 and 50×25 mm Zebra labels.",
         keywords="zebra designer, zebra label software, zebra label printer software, zebradesigner alternative"),
    dict(slug="free-bartender-alternative", nav="BarTender alternative", date="2026-12-01", updated="2026-12-23", read=6,
         title="Free BarTender Alternative for Windows, Linux & Mac",
         h1="A free BarTender alternative for barcode labels",
         description="Free, open-source BarTender alternative: design barcode, product and shipping labels with CSV merge on Windows, Linux and macOS. No licence fee.",
         keywords="bartender alternative, free bartender alternative, bartender software, nicelabel alternative"),
    dict(slug="free-barcode-label-software", nav="Barcode label software", date="2026-11-27", updated="2026-12-23", read=8,
         title="Free Barcode Label Software for Windows, Linux & Mac (2026)",
         h1="Free barcode label software for Windows, Linux and Mac",
         description="The barcode software buyer's checklist and a free, open-source pick: design, generate and print barcode labels on any printer with gLabels Plus.",
         keywords="barcode software, free barcode software, barcode label software, barcode printing software, barcode label printing software, open source barcode software"),
]
for _post in BLOG:
    _post["file"] = "blog/" + _post["slug"] + ".html"   # served at /blog/<slug>.html
    _post["label"] = _post["h1"]


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------

PAGES = {
    "index": dict(
        file="index.html", label="Home",
        title="gLabels Plus: Free Barcode Label Software (Official Site)",
        description="Download gLabels Plus free for Windows, Linux and macOS. Design barcode, QR, Avery and thermal labels offline, and print in bulk from CSV. No account.",
    ),
    "features": dict(
        file="features.html", label="Features",
        title="Barcode & Label Printing Software Features | gLabels Plus",
        description="All gLabels Plus features: barcodes and QR codes, CSV mail merge, 1,800+ templates, thermal roll presets, Projects, one-key tools and print to PDF.",
    ),
    "download": dict(
        file="download.html", label="Download",
        title=f"Download gLabels Plus {VERSION} Free: Windows, Linux & macOS",
        description=f"Download gLabels Plus {VERSION} free: AppImage, .deb and .rpm for Linux, installer and portable .zip for Windows, .dmg for macOS, or build from source.",
    ),
    "whats-new": dict(
        file="whats-new.html", label="What's New",
        title=f"What's New in gLabels Plus {VERSION}: Release Notes",
        description=f"gLabels Plus {VERSION} release notes: design labels with Claude, resize groups, symbols, curved text, sample labels, Projects and 24 thermal label sizes.",
    ),
    "barcode-labels": dict(
        file="barcode-labels.html", label="Barcode Labels", updated="2026-12-17",
        title="Barcode Label Sizes for Thermal Printers | gLabels Plus",
        description="24 free barcode label templates for Zebra, TSC, Xprinter and Godex thermal printers, from 30 × 15 mm and 50 × 25 mm to 4 × 6 inch shipping labels.",
    ),
    "blog": dict(
        file="blog.html", label="Blog",
        title="gLabels Plus Blog: Barcode and Label Printing Guides",
        description="Guides to free barcode software, printing labels from Excel, thermal printer setup for Zebra, TSC, Xprinter and Godex, and free BarTender alternatives.",
    ),
    "faq": dict(
        file="faq.html", label="FAQ",
        title="gLabels Plus FAQ: Free Label Designer Questions Answered",
        description="Is gLabels Plus free? Does it print Avery and Zebra labels, barcodes, QR codes and mail merge from Excel? Answers to the most common questions.",
    ),
    "donate": dict(
        file="donate.html", label="Donate", updated="2026-12-17",
        title="Support gLabels Plus: Donate or Sponsor a Feature",
        description="gLabels Plus is free and open source. Support it by donating, sponsoring a feature, starring it on GitHub or contributing templates and translations.",
    ),
}


# --------------------------------------------------------------------------
# Rendering helpers
# --------------------------------------------------------------------------

def esc(text):
    return html.escape(text, quote=True)


def strip_tags(text):
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def preset_cards(presets=PRESETS):
    scale = 0.62  # px per mm
    out = []
    for mm, inch, use, w, h in presets:
        group = "s" if w <= 52 else ("m" if w <= 80 else "l")
        out.append(
            f'          <li class="preset" data-size="{group}">\n'
            f'            <div class="pv" aria-hidden="true"><div class="lbl" style="width:{w*scale:.0f}px;height:{h*scale:.0f}px"><i></i></div></div>\n'
            f'            <div class="pinfo"><b>{mm} <small>mm</small></b><span>{inch} in</span><p>{esc(use)}</p></div>\n'
            f'          </li>')
    return "\n".join(out)


def preset_table():
    rows = "\n".join(f"            <tr><td>{mm} mm</td><td>{inch} in</td><td>{esc(use)}</td></tr>"
                     for mm, inch, use, *_ in PRESETS)
    return rows


def faq_html(items):
    out = []
    for q, a in items:
        out.append(f'        <details>\n          <summary><h3>{esc(q)}</h3></summary>\n          <p>{esc(a)}</p>\n        </details>')
    return "\n".join(out)


def icon_svg(name, size=22):
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


def latest_html():
    jump = "".join(f'<li><a href="#new-{i + 1}"><span class="hx-icon">{icon_svg(h["icon"], 18)}</span>'
                   f'<span class="hx-title">{esc(h["title"])}</span><span class="hx-num">{i + 1:02d}</span></a></li>'
                   for i, h in enumerate(LATEST))
    cards = []
    for i, h in enumerate(LATEST):
        keys = ""
        if h.get("keys"):
            keys = ('\n            <ul class="hl-keys">' +
                    "".join(f'<li><kbd>{k}</kbd>{esc(t.split(" (")[0])}</li>'
                            for k, t in TOOL_KEYS) + "</ul>")
        cards.append(
            f'          <article class="hl{" hl-wide" if h.get("wide") else ""}" id="new-{i + 1}">\n'
            f'            <div class="hl-head"><span class="hl-icon">{icon_svg(h["icon"])}</span>'
            f'<h3>{esc(h["title"])}</h3><span class="hl-badge">New</span></div>\n'
            f'            <p>{h["summary"]}</p>{keys}\n'
            f'            <p class="hl-how"><span>How</span>{h["how"]}</p>\n'
            f'          </article>')
    minor = "".join(f"<li>{esc(m)}</li>" for m in LATEST_MINOR)
    return (f'      <section class="notes latest" id="latest-additions" aria-labelledby="latest-additions-h">\n'
            f'        <h2 id="latest-additions-h">Latest additions</h2>\n'
            f'        <p class="latest-sub">{len(LATEST)} headline features and {len(LATEST_MINOR)} smaller touches in this release.</p>\n'
            f'        <nav aria-label="Latest additions"><ul class="hl-index">{jump}</ul></nav>\n'
            f'        <div class="hl-grid">\n' + "\n".join(cards) + '\n        </div>\n'
            f'        <div class="hl-minor"><h3>Also in {VERSION}</h3><ul>{minor}</ul></div>\n'
            f'      </section>')


def release_notes_html():
    out = [latest_html()]
    for title, items in RELEASE_NOTES[1:]:
        slug = re.sub(r"[^a-z]+", "-", title.lower()).strip("-")
        lis = "\n".join(f"          <li>{i}</li>" for i in items)
        out.append(f'      <section class="notes" id="{slug}" aria-labelledby="{slug}-h">\n'
                   f'        <h2 id="{slug}-h">{esc(title)}</h2>\n        <ul class="ticks">\n{lis}\n        </ul>\n      </section>')
    return "\n".join(out)


def whats_new_teaser():
    return "\n".join(f"        <li>{i}</li>" for i in RELEASE_NOTES[0][1][:5])


# --------------------------------------------------------------------------
# Comparison tables (home page, "Why switch")
# Cell values: True = tick, False = cross, ("part", note) = partly, str = plain text.
# A tuple (True/False, note) shows the icon with a short note under it.
# --------------------------------------------------------------------------

COMPARE_COLS = ["gLabels Plus", "gLabels (original)", "BarTender", "ZebraDesigner",
                "Avery Design &amp; Print Online", "DYMO Connect"]
COMPARE_ROWS = [
    ("Price", ["Free", "Free", "Annual licence", "Free Essentials, paid Professional", "Free", "Free"]),
    ("Platforms", ["Windows, Linux, macOS", "Linux (Windows test builds)", "Windows (Cloud: browser)", "Windows",
                   "Web browser", "Windows, macOS"]),
    ("Works offline", [True, True, True, True, False, True]),
    ("Open source", [(True, "GPL v3"), (True, "GPL"), False, False, False, False]),
    ("Barcodes and QR codes", [True, True, True, True, True, True]),
    ("Bulk labels from CSV / spreadsheet", [True, True, True, ("part", "Professional only"), True, True]),
    ("Thermal roll label presets", [(True, "Zebra, TSC, Xprinter, Godex"), False, True,
                                    ("part", "Zebra only"), False, ("part", "DYMO only")]),
    ("Any printer brand", [True, True, ("part", "Most label printers"), ("part", "Zebra only"),
                           ("part", "Avery sheets"), ("part", "DYMO only")]),
    ("Actively maintained, stable release", [(True, f"{VERSION}, Nov 2026"),
                                            ("part", "3.x unsupported since 2018; 4.0 has no stable release"),
                                            True, True, True, True]),
]

# gLabels Plus vs the original gLabels: (feature, gLabels cell)
GLABELS_SHARED = [
    ("Text, barcodes, QR codes, images and shapes", True),
    ("1,800+ label sheet templates (Avery, Herma, Brother...)", True),
    ("Product template designer", True),
    ("Mail merge from CSV files", True),
    ("Command line printing (batch)", True),
    ("Free and open source", True),
]
GLABELS_PLUS_ONLY = ([("Design labels by chatting with Claude (optional)", False)] if CLAUDE_VERSION else []) + [
    ("Ready-to-run installers for Windows, Linux and macOS", ("part", "Linux packages; Windows test builds")),
    ("Data Source import for CSV, TSV and JSON with automatic delimiter and encoding", ("part", "CSV and text files, set up by hand")),
    ("Variables panel: drag a data column onto the label", False),
    ("Live data preview with Previous / Next record", False),
    ("Sample label library: shipping, receipt, invoice, SKU, price, asset and more", False),
    ("Curved text: arc, circle and wave paths for round labels", False),
    ("Symbol set for thermal labels: handling, food, contact and delivery marks", False),
    ("Black and white sticker designs for thermal printers, with curved text", False),
    ("Projects: keep each business or client's labels together", False),
    ("Recent Labels screen with thumbnails", False),
    ("24 thermal roll presets for Zebra, TSC, Xprinter and Godex", False),
    ("Smart guides and snapping", False),
    ("Measure tool", False),
    ("Layer names and groups", False),
    ("Page selector: change the label size at any time", False),
    ("Click a label in the preview to start on a partly used sheet", False),
    ("Built-in Urdu Nastaliq font", False),
    ("Quick font search", False),
    ("Single-key tools and custom keyboard shortcuts", False),
    ("Light and dark themes", False),
]

_TICK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 12.5 4 4L18 8"/></svg>'
_CROSS = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 8l8 8M16 8l-8 8"/></svg>'
_PART = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7.5 12h9"/></svg>'


def cmp_cell(v):
    note = ""
    if isinstance(v, tuple):
        v, note = v
    if v is True:
        icon = f'<span class="cmp-ic cmp-y">{_TICK}<span class="sr">Yes</span></span>'
    elif v is False:
        icon = f'<span class="cmp-ic cmp-n">{_CROSS}<span class="sr">No</span></span>'
    elif v == "part":
        icon = f'<span class="cmp-ic cmp-p">{_PART}<span class="sr">Partly</span></span>'
    else:
        return f"<td>{v}</td>"
    note = f'<span class="cmp-note">{note}</span>' if note else ""
    return f'<td class="cmp-c">{icon}{note}</td>'


def _cmp_head(cols):
    first = (f'<th scope="col" class="cmp-hl"><span class="cmp-badge">Free &amp; recommended</span>{cols[0]}</th>')
    rest = "".join(f'<th scope="col">{c}</th>' for c in cols[1:])
    return f'<thead><tr><th scope="col"><span class="sr">Feature</span></th>{first}{rest}</tr></thead>'


def compare_table():
    rows = "\n".join(f'            <tr><th scope="row">{name}</th>{"".join(cmp_cell(c) for c in cells)}</tr>'
                     for name, cells in COMPARE_ROWS)
    cap = "gLabels Plus compared with the original gLabels, BarTender, ZebraDesigner, Avery Design &amp; Print Online and DYMO Connect"
    return (f'      <div class="table-wrap compare">\n        <table>\n          <caption class="sr">{cap}</caption>\n'
            f'          {_cmp_head(COMPARE_COLS)}\n          <tbody>\n{rows}\n          </tbody>\n        </table>\n      </div>')


def compare_glabels():
    def group(label, items):
        head = f'            <tr class="cmp-group"><th scope="rowgroup" colspan="3">{label}</th></tr>'
        body = "\n".join(f'            <tr><th scope="row">{esc(n)}</th>{cmp_cell(True)}{cmp_cell(g)}</tr>'
                         for n, g in items)
        return head + "\n" + body
    return (f'      <div class="table-wrap compare compare-gl">\n        <table>\n'
            f'          <caption class="sr">gLabels Plus compared with the original gLabels</caption>\n'
            f'          {_cmp_head(["gLabels Plus", "gLabels (original)"])}\n          <tbody>\n'
            f'{group(f"Only in gLabels Plus ({len(GLABELS_PLUS_ONLY)})", GLABELS_PLUS_ONLY)}\n'
            f'{group("In both", GLABELS_SHARED)}\n'
            f'          </tbody>\n        </table>\n      </div>')


def tool_keys_html():
    return "\n".join(f'          <li><kbd>{k}</kbd><span>{esc(t)}</span></li>' for k, t in TOOL_KEYS)


def human_date(iso):
    y, m, d = iso.split("-")
    months = ["January", "February", "March", "April", "May", "June", "July", "August",
              "September", "October", "November", "December"]
    return f"{int(d)} {months[int(m) - 1]} {y}"


def page_updated(page):
    """ISO date a page or post last changed: its own "updated", a post's date, or the site date."""
    return page.get("updated") or page.get("date") or UPDATED


def post_card(post):
    return (f'        <article class="card post-card">\n'
            f'          <p class="post-meta"><time datetime="{post["date"]}">{human_date(post["date"])}</time> · {post["read"]} min read</p>\n'
            f'          <h3><a href="{post["file"]}">{esc(post["title"])}</a></h3>\n'
            f'          <p>{esc(post["description"])}</p>\n'
            f'        </article>')


def blog_list(posts=None):
    return "\n".join(post_card(p) for p in (BLOG if posts is None else posts))


PLACEHOLDERS = {
    "{{blog_list}}": blog_list,
    "{{blog_latest}}": lambda: blog_list(BLOG[:3]),
    "{{presets}}": lambda: preset_cards(),
    "{{presets_teaser}}": lambda: preset_cards([PRESETS[i] for i in (4, 7, 12, 18)]),
    "{{preset_table}}": preset_table,
    "{{faq_all}}": lambda: faq_html(FAQ),
    "{{faq_home}}": lambda: faq_html(FAQ[:FAQ_HOME]),
    "{{release_notes}}": release_notes_html,
    "{{whats_new_teaser}}": whats_new_teaser,
    "{{tool_keys}}": tool_keys_html,
    "{{compare_table}}": compare_table,
    "{{compare_glabels}}": compare_glabels,
    "{{version}}": lambda: VERSION,
    "{{claude_tag}}": lambda: CLAUDE_TAG,
    "{{claude_when}}": lambda: CLAUDE_WHEN,
    "{{release_date}}": lambda: RELEASE_DATE,
    "{{release_date_human}}": lambda: human_date(RELEASE_DATE),
    "{{releases_url}}": lambda: RELEASES_URL,
    "{{repo_url}}": lambda: REPO_URL,
    "{{release_tag}}": lambda: RELEASE_TAG,
    "{{release_tag_url}}": lambda: f"{RELEASES_URL}/tag/{RELEASE_TAG}",
    **{"{{dl_%s}}" % k: (lambda n=n: DOWNLOAD_BASE + n) for k, n in DOWNLOADS.items()},
}


# --------------------------------------------------------------------------
# Structured data (JSON-LD)
# --------------------------------------------------------------------------

def software_app(extra=None):
    data = {
        "@type": "SoftwareApplication",
        "@id": SITE_URL + "#software",
        "name": NAME,
        "alternateName": ["gLabels+", "glabels-plus"],
        "description": "Free, open-source label and business card designer for Linux, Windows and macOS with barcodes, QR codes, mail merge, 1,800+ templates and thermal printer presets.",
        "applicationCategory": ["BusinessApplication", "DesignApplication"],
        "applicationSubCategory": "Label design software",
        "operatingSystem": "Windows 10, Windows 11, Linux, macOS",
        "softwareVersion": VERSION,
        "datePublished": RELEASE_DATE,
        "license": "https://www.gnu.org/licenses/gpl-3.0.html",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "downloadUrl": [SITE_URL + "download.html"] + [DOWNLOAD_BASE + n for n in DOWNLOADS.values()],
        "installUrl": RELEASES_URL,
        "releaseNotes": SITE_URL + "whats-new.html",
        "screenshot": [SITE_URL + "images/screenshots/" + n for n in
                       ("editor.png", "welcome.png", "product-chooser.png", "print.png")]
                      + ([SITE_URL + "images/screenshots/claude-chat.png"] if CLAUDE_VERSION else []),
        "image": OG_IMAGE,
        "url": SITE_URL,
        "sameAs": [REPO_URL, "https://sourceforge.net/projects/glabels-plus/"],
        "author": {"@id": MAINTAINER["@id"]},
        "maintainer": {"@id": MAINTAINER["@id"]},
        "contributor": {"@type": "Person", "name": "Jaye Evins"},
        "isBasedOn": {"@type": "SoftwareApplication", "name": "gLabels",
                      "url": "https://github.com/j-evins/glabels-qt"},
        "keywords": "free barcode label designer, open source thermal printer software, offline label maker, free BarTender alternative, ZebraDesigner alternative, Avery Design and Print offline alternative, bulk barcode generator from CSV, 4x6 shipping label software, 50x25 mm MRP barcode labels, Xprinter TSC Godex label software, Urdu Nastaliq labels, QR code labels, mail merge labels",
        "featureList": [
            "Barcodes and QR codes", "Bulk barcodes from CSV with live merge preview",
            "1,800+ label templates from 70+ brands", "24 thermal roll barcode label presets",
            "Projects to group labels by client", "Single-key tool shortcuts",
            "Quick font search", "Rulers, alignment and object locking",
            "Smart distance guides and snapping", "Measure tool", "Layer groups and names",
            "28 ready-made sample labels: shipping, receipt, invoice, SKU, product and asset",
            "Curved text along arcs and circles for round labels",
            "151 thermal-friendly symbols: Fragile, This Way Up, Keep Refrigerated, phone, email, social media logos and more",
            "Ribbon and label cost estimator for thermal printing jobs, in any currency",
            "15 black and white sticker designs for thermal printers: bakery, cottage food, jar, candle, soap and coffee labels",
            "Save your own designs as templates",
            "Print to PDF, crop marks and mirror printing", "Built-in Urdu Nastaliq font",
            "Works offline, no account", "Light and dark themes",
        ] + (["Optional Claude assistant: describe a label and Claude designs it in the editor"]
             if CLAUDE_VERSION else []),
    }
    if extra:
        data.update(extra)
    return data


# Short nodes for things described in full on another page, so every page's graph stands on its own.
ABOUT_SOFTWARE = {"@type": "Thing", "@id": SITE_URL + "#software", "name": NAME, "url": SITE_URL}
BLOG_NODE = {"@type": "Blog", "@id": SITE_URL + "blog.html#blog", "name": PAGES["blog"]["title"],
             "url": SITE_URL + "blog.html"}


def breadcrumb(page):
    items = [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL}]
    if page.get("slug"):
        items.append({"@type": "ListItem", "position": 2, "name": "Blog", "item": SITE_URL + "blog.html"})
    if page["file"] != "index.html":
        items.append({"@type": "ListItem", "position": len(items) + 1, "name": page["label"], "item": SITE_URL + page["file"]})
    return {"@type": "BreadcrumbList", "itemListElement": items}


def webpage(page, kind="WebPage"):
    url = SITE_URL + ("" if page["file"] == "index.html" else page["file"])
    return {
        "@type": kind, "@id": url + "#webpage", "url": url, "name": page["title"],
        "description": page["description"], "inLanguage": "en",
        "isPartOf": {"@id": SITE_URL + "#website"}, "about": ABOUT_SOFTWARE,
        "primaryImageOfPage": {"@type": "ImageObject", "url": OG_IMAGE},
        "dateModified": page_updated(page), "author": {"@id": MAINTAINER["@id"]},
        "speakable": {"@type": "SpeakableSpecification", "cssSelector": [".answer", "h1"]},
    }


def faq_schema(items):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}


def schema_for(key, page):
    graph = [
        {"@type": "WebSite", "@id": SITE_URL + "#website", "url": SITE_URL, "name": NAME,
         "alternateName": ["gLabels+", "glabels.usmansaif.com"], "description": PAGES["index"]["description"], "inLanguage": "en", "publisher": {"@id": MAINTAINER["@id"]}},
        MAINTAINER,
    ]
    if key != "index":          # a breadcrumb trail needs at least two items
        graph.append(breadcrumb(page))
    if key == "index":
        graph += [webpage(page), software_app(), faq_schema(FAQ[:FAQ_HOME])]
    elif key == "features":
        graph += [webpage(page), software_app()]
    elif key == "download":
        graph += [webpage(page), software_app(), {
            "@type": "HowTo", "name": "Build gLabels Plus from source",
            "description": "Compile gLabels Plus on Linux, macOS or Windows (Git Bash) with the included build script.",
            "tool": [{"@type": "HowToTool", "name": n} for n in ("Git", "CMake 3.22+", "C++20 compiler", "Qt 6.2+")],
            "step": [
                {"@type": "HowToStep", "name": "Clone the repository", "text": "git clone " + REPO_URL + ".git && cd gLabels-plus"},
                {"@type": "HowToStep", "name": "Install dependencies", "text": "./build.sh --deps (first time only)"},
                {"@type": "HowToStep", "name": "Build", "text": "./build.sh"},
                {"@type": "HowToStep", "name": "Run", "text": "./build/glabels/glabels-qt"},
            ]}]
    elif key == "whats-new":
        graph += [webpage(page), {
            "@type": "TechArticle", "@id": SITE_URL + "whats-new.html#article",
            "headline": f"What's new in {NAME} {VERSION}", "description": page["description"],
            "datePublished": RELEASE_DATE, "dateModified": page_updated(page), "inLanguage": "en",
            "author": {"@id": MAINTAINER["@id"]}, "publisher": {"@id": MAINTAINER["@id"]},
            "image": OG_IMAGE, "about": ABOUT_SOFTWARE,
            "mainEntityOfPage": SITE_URL + "whats-new.html"}]
    elif key == "barcode-labels":
        graph += [webpage(page), {
            "@type": "ItemList", "name": "gLabels Plus barcode label presets for thermal roll printers",
            "numberOfItems": len(PRESETS),
            "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                 "name": f"{mm} mm ({inch} in) {use}"} for i, (mm, inch, use, *_) in enumerate(PRESETS)]},
            {"@type": "HowTo", "name": "Use a barcode label preset in gLabels Plus",
             "step": [
                 {"@type": "HowToStep", "text": "Open gLabels Plus and click New label (or File > New)."},
                 {"@type": "HowToStep", "text": "In the product chooser, select the Barcode labels category."},
                 {"@type": "HowToStep", "text": "Pick your size, for example 50 × 25 mm or 100 × 150 mm."},
                 {"@type": "HowToStep", "text": "Press B to add a barcode, T to add text, then print to your thermal printer."},
             ]}]
    elif key == "faq":
        graph += [webpage(page, "WebPage"), faq_schema(FAQ)]
    elif key == "blog":
        graph += [webpage(page, "CollectionPage"), {
            **BLOG_NODE, "publisher": {"@id": MAINTAINER["@id"]},
            "blogPost": [{"@type": "BlogPosting", "@id": SITE_URL + p["file"] + "#article", "headline": p["title"],
                          "url": SITE_URL + p["file"], "datePublished": p["date"],
                          "dateModified": page_updated(p), "image": OG_IMAGE,
                          "author": {"@id": MAINTAINER["@id"]}} for p in BLOG]}]
    elif key == "post":
        url = SITE_URL + page["file"]
        graph += [webpage(page) | {"datePublished": page["date"]}, {
            "@type": "BlogPosting", "@id": url + "#article", "headline": page["title"],
            "description": page["description"], "keywords": page["keywords"],
            "datePublished": page["date"], "dateModified": page_updated(page), "inLanguage": "en",
            "author": {"@id": MAINTAINER["@id"]}, "publisher": {"@id": MAINTAINER["@id"]},
            "image": OG_IMAGE, "about": ABOUT_SOFTWARE,
            "isPartOf": BLOG_NODE, "mainEntityOfPage": url},
            software_app()]
    elif key == "donate":
        graph += [webpage(page)]
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------

GITHUB_SVG = ('<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>')


def header(current):
    links = []
    for href, label in NAV:
        cur = ' aria-current="page"' if href == current else ""
        links.append(f'      <a href="{href}"{cur}>{label}</a>')
    links = "\n".join(links)
    return f'''<a class="skip" href="#main">Skip to content</a>

<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="./" aria-label="gLabels Plus home">
      <img src="assets/icon.svg" alt="" width="32" height="32">
      <span>gLabels <b>Plus</b></span>
    </a>
    <button class="nav-toggle" aria-expanded="false" aria-controls="nav" aria-label="Menu">
      <span></span><span></span><span></span>
    </button>
    <nav id="nav" class="nav" aria-label="Main">
{links}
      <a class="btn btn-sm" href="{REPO_URL}" target="_blank" rel="noopener">
        {GITHUB_SVG}
        GitHub
      </a>
    </nav>
  </div>
</header>
'''


def custom_solution():
    """Contact band for custom barcode label printing work, shown above the footer on every page."""
    return f'''<section class="custom-solution" aria-labelledby="custom-h">
  <div class="wrap custom-inner">
    <div>
      <p class="eyebrow">Custom solutions</p>
      <h2 id="custom-h">Need a customized barcode label printing solution?</h2>
      <p>I build label printing that fits the way your business works: custom label designs and templates, printing straight from your inventory, POS or ERP data, thermal printer setup (Zebra, TSC, Xprinter, Godex) and bilingual English and Urdu labels.</p>
    </div>
    <a class="btn btn-primary" href="{CONTACT_URL}" target="_blank" rel="noopener">Contact me</a>
  </div>
</section>

'''


def footer():
    guide_links = "\n".join(f'      <a href="{p["file"]}">{p["nav"]}</a>' for p in BLOG)
    return custom_solution() + f'''<footer class="site-footer">
  <div class="wrap footer-grid">
    <div class="footer-about">
      <a class="brand" href="./"><img src="assets/icon.svg" alt="" width="28" height="28"><span>gLabels <b>Plus</b></span></a>
      <p>A free, open-source label and business card designer for Linux, Windows and macOS. Maintained by <a href="https://usmansaif.com" target="_blank" rel="noopener">Usman Saif</a>, built on gLabels by Jaye Evins.</p>
      <p class="ver"><span class="dot"></span> Latest version {VERSION} · Updated <time datetime="{UPDATED}">{human_date(UPDATED)}</time></p>
    </div>
    <nav aria-label="Product">
      <h2>Product</h2>
      <a href="features.html">Features</a>
      <a href="download.html">Download</a>
      <a href="whats-new.html">What's New</a>
      <a href="barcode-labels.html">Barcode label sizes</a>
      <a href="blog.html">Blog and guides</a>
      <a href="./#screenshots">Screenshots</a>
    </nav>
    <nav aria-label="Guides">
      <h2>Guides</h2>
{guide_links}
    </nav>
    <nav aria-label="Developers">
      <h2>Developers</h2>
      <a href="{REPO_URL}" target="_blank" rel="noopener">Source code</a>
      <a href="{REPO_URL}/blob/master/dev-docs/CONTRIBUTING.md" target="_blank" rel="noopener">Contributing</a>
      <a href="{REPO_URL}/blob/master/dev-docs/PRODUCT-TEMPLATES.md" target="_blank" rel="noopener">Product templates</a>
      <a href="{REPO_URL}/blob/master/dev-docs/TRANSLATIONS.md" target="_blank" rel="noopener">Translations</a>
    </nav>
    <nav aria-label="Support">
      <h2>Support</h2>
      <a href="faq.html">FAQ</a>
      <a href="donate.html">Donate</a>
      <a href="{REPO_URL}/issues" target="_blank" rel="noopener">Report a bug</a>
      <a href="{CONTACT_URL}" target="_blank" rel="noopener">Custom solutions</a>
      <a href="https://usmansaif.com" target="_blank" rel="noopener">Maintainer</a>
    </nav>
  </div>
  <div class="wrap footer-bottom">
    <span>© <span id="year">2026</span> Usman Saif and gLabels contributors. Licensed under the GNU GPL v3.</span>
    <a href="#top">Back to top</a>
  </div>
</footer>

<div class="lightbox" id="lightbox" hidden>
  <button class="lb-close" aria-label="Close">×</button>
  <img alt="">
</div>

<script src="assets/site.js" defer></script>
'''


def head(key, page):
    url = SITE_URL + ("" if page["file"] == "index.html" else page["file"])
    robots = "noindex, follow" if key == "404" else "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"
    ld = "" if key == "404" else f'  <script type="application/ld+json">\n{schema_for(key, page)}\n  </script>\n'
    base = f'  <base href="{SITE_URL}">\n' if key == "404" else ""
    canonical = "" if key == "404" else f'  <link rel="canonical" href="{url}">\n'
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="google-site-verification" content="Gp_U57yyeAGGdQGBVQgmgPYSD87tRu7QaAAQKwBh7Wc" />
  <meta name="viewport" content="width=device-width, initial-scale=1">
{base}  <title>{esc(page["title"])}</title>
  <meta name="description" content="{esc(page["description"])}">
  <meta name="robots" content="{robots}">
  <meta name="author" content="Usman Saif">
  <meta name="theme-color" content="#fbfaf8">
{canonical}  <link rel="icon" type="image/svg+xml" href="assets/icon.svg">
  <link rel="sitemap" type="application/xml" href="sitemap.xml">
  <link rel="alternate" type="text/plain" title="LLM summary" href="llms.txt">
  <meta property="og:type" content="{"article" if key in ("whats-new", "post") else "website"}">
{f'  <meta property="article:published_time" content="{page["date"]}">' + chr(10) + f'  <meta property="article:modified_time" content="{page_updated(page)}">' + chr(10) if key == "post" else ""}
  <meta property="og:site_name" content="{NAME}">
  <meta property="og:locale" content="en_US">
  <meta property="og:title" content="{esc(page["title"])}">
  <meta property="og:description" content="{esc(page["description"])}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{OG_IMAGE}">
  <meta property="og:image:width" content="1440">
  <meta property="og:image:height" content="880">
  <meta property="og:image:alt" content="gLabels Plus label editor designing a product label with a barcode">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(page["title"])}">
  <meta name="twitter:description" content="{esc(page["description"])}">
  <meta name="twitter:image" content="{OG_IMAGE}">
  <meta name="twitter:image:alt" content="gLabels Plus label editor designing a product label with a barcode">
  <link rel="stylesheet" href="assets/style.css">
{ld}</head>'''


def crumbs(page):
    if page["file"] == "index.html":
        return ""
    return f'''    <nav class="crumbs wrap" aria-label="Breadcrumb">
      <ol><li><a href="./">Home</a></li>{'<li><a href="blog.html">Blog</a></li>' if page.get("slug") else ""}<li aria-current="page">{esc(page["label"])}</li></ol>
    </nav>
'''


def up_one_level(page_html):
    """Make the site-relative links of a page one folder down (blog/) point back up to the site root."""
    def fix(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r"(?:[a-z]+:|#|/|\.\./)", url):
            return m.group(0)
        return f'{attr}="../{url[2:] if url.startswith("./") else url}"'
    return re.sub(r'\b(href|src)="([^"]*)"', fix, page_html)


def render(key, page, body):
    body = (body.replace("{{updated_human}}", human_date(page_updated(page)))
                .replace("{{updated}}", page_updated(page)))
    for token, fn in PLACEHOLDERS.items():
        if token in body:
            body = body.replace(token, fn())
    leftover = re.findall(r"\{\{[a-z_]+\}\}", body)
    if leftover:
        raise SystemExit(f"{key}: unknown placeholders {leftover}")
    out = (head(key, page) + '\n<body id="top">\n\n' + header("blog.html" if key == "post" else page["file"]) +
           '\n<main id="main">\n' + crumbs(page) + body.rstrip() + "\n\n</main>\n\n" + footer() +
           "</body>\n</html>\n")
    return up_one_level(out) if "/" in page["file"] else out


# --------------------------------------------------------------------------
# Extra files
# --------------------------------------------------------------------------

def post_body(post):
    """Wrap a blog post's own HTML (website/posts/<slug>.html) with its hero, byline and related posts."""
    text = (ROOT / "posts" / (post["slug"] + ".html")).read_text(encoding="utf-8")
    i = BLOG.index(post)
    related = [BLOG[(i + n) % len(BLOG)] for n in (1, 2, 3)]   # rotate, so every guide gets links
    changed = page_updated(post)
    updated = (f' · Updated <time datetime="{changed}">{human_date(changed)}</time>' if changed != post["date"] else "")
    return f'''  <section class="page-hero">
    <div class="wrap narrow">
      <p class="eyebrow">Guide</p>
      <h1>{esc(post["h1"])}</h1>
      <p class="byline">By <a href="https://usmansaif.com" rel="author">Usman Saif</a>, maintainer of gLabels Plus · <time datetime="{post["date"]}">{human_date(post["date"])}</time>{updated} · {post["read"]} min read</p>
    </div>
  </section>

  <article class="section post">
    <div class="wrap narrow post-body">
{text.rstrip()}
      <p class="post-cta"><a class="btn btn-primary" href="download.html">Download gLabels Plus free</a> <a class="btn btn-ghost" href="features.html">See all features</a></p>
    </div>
  </article>

  <section class="section section-alt" aria-labelledby="related-h">
    <div class="wrap">
      <h2 id="related-h">More guides</h2>
      <div class="cards cards-3">
{blog_list(related)}
      </div>
      <p class="more"><a href="blog.html">All guides</a></p>
    </div>
  </section>
'''


def sitemap():
    """Plain sitemaps.org 0.9 sitemap (no extensions), so every validator accepts it."""
    prio = {"index": "1.0", "download": "0.9", "features": "0.9", "whats-new": "0.8",
            "barcode-labels": "0.8", "blog": "0.7", "faq": "0.7", "donate": "0.5"}
    urls = []
    for key, page in PAGES.items():
        loc = SITE_URL + ("" if page["file"] == "index.html" else page["file"])
        lastmod = page_updated(page)
        urls.append(f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lastmod}</lastmod>\n    <priority>{prio[key]}</priority>\n  </url>")
    for post in BLOG:
        urls.append(f"  <url>\n    <loc>{SITE_URL}{post['file']}</loc>\n    <lastmod>{page_updated(post)}</lastmod>\n    <priority>0.8</priority>\n  </url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")


def image_sitemap():
    """Google image sitemap: every image shown on each page, read from the built pages."""
    ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"'
    urls = []
    for page in list(PAGES.values()) + BLOG:
        loc = SITE_URL + ("" if page["file"] == "index.html" else page["file"])
        html_text = (OUT / page["file"]).read_text(encoding="utf-8").replace('src="../', 'src="')
        seen = []
        for src in re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', html_text):
            if not src.startswith("images/") or src in seen:   # content images only, not the site logo
                continue
            seen.append(src)
        if not seen:
            continue
        images = "".join(f"\n    <image:image>\n      <image:loc>{html.escape(SITE_URL + src)}</image:loc>\n    </image:image>"
                         for src in seen)
        urls.append(f"  <url>\n    <loc>{loc}</loc>{images}\n  </url>")
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset {ns}>\n' + "\n".join(urls) + "\n</urlset>\n"


def robots():
    bots = ["Googlebot", "Bingbot", "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User",
            "Claude-SearchBot", "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended",
            "CCBot", "DuckAssistBot"]
    rules = "\n\n".join(f"User-agent: {b}\nAllow: /" for b in bots)
    return f"# gLabels Plus website: all search engines and AI assistants are welcome.\n\nUser-agent: *\nAllow: /\n\n{rules}\n\nSitemap: {SITE_URL}sitemap.xml\nSitemap: {SITE_URL}sitemap-images.xml\n"


def llms_txt():
    pages = "\n".join(f"- [{p['label']}]({SITE_URL}{'' if p['file'] == 'index.html' else p['file']}): {p['description']}"
                      for p in PAGES.values())
    pages += "\n" + "\n".join(f"- [{p['title']}]({SITE_URL}{p['file']}): {p['description']}" for p in BLOG)
    faq = "\n\n".join(f"### {q}\n{a}" for q, a in FAQ)
    presets = "\n".join(f"- {mm} mm ({inch} in): {use}" for mm, inch, use, *_ in PRESETS)
    notes = "\n".join(f"- {strip_tags(i)}" for i in RELEASE_NOTES[0][1])
    keys = ", ".join(f"{k} = {t}" for k, t in TOOL_KEYS)
    return f"""# {NAME}

> {NAME} is a free, open-source (GPL v3) label and business card designer for Linux, Windows and macOS. It makes barcode, QR code, address, shipping and product labels, name badges, CD/DVD labels and business cards, with mail merge from CSV, over 1,800 templates from 70+ brands and 24 thermal roll printer presets. Latest version: {VERSION} ({RELEASE_DATE}). Maintainer: Usman Saif (https://usmansaif.com). Based on gLabels by Jaye Evins.

## Key facts
- Price: free, no account, no trial, no watermark
- License: GNU GPL v3 or later
- Platforms: Linux (AppImage, .deb, .rpm, .tar.gz), Windows 10/11 (.exe installer, portable .zip), macOS (.dmg)
- Works offline; files are stored locally (Documents/gLabels Plus Projects)
- Built with Qt 6 and C++20
- Source code: {REPO_URL}
- Downloads: {RELEASES_URL}
- Single-key tool shortcuts: {keys}
- Urdu: Noto Nastaliq Urdu (regular and bold) is built in; Urdu labels display and print in true Nastaliq on every platform
- Custom barcode label printing solutions for businesses: contact the maintainer at {CONTACT_URL}

## Pages
{pages}

## What's new in {VERSION}
{notes}

## Barcode label presets (thermal roll printers)
{presets}

## FAQ
{faq}
"""


# --------------------------------------------------------------------------

def main():
    OUT.mkdir(exist_ok=True)
    for key, page in PAGES.items():
        body = (ROOT / "pages" / (key + ".html")).read_text(encoding="utf-8")
        (OUT / page["file"]).write_text(render(key, page, body), encoding="utf-8")
        print("wrote", page["file"])
    (OUT / "blog").mkdir(exist_ok=True)
    for post in BLOG:
        (OUT / post["file"]).write_text(render("post", post, post_body(post)), encoding="utf-8")
        print("wrote", post["file"])
    notfound = dict(file="404.html", label="Page not found", title="Page not found (404) | gLabels Plus",
                    description="This page doesn't exist. Go to the gLabels Plus home page, features, download or FAQ to find the free label designer.")
    body = (ROOT / "pages" / "404.html").read_text(encoding="utf-8")
    (OUT / "404.html").write_text(render("404", notfound, body), encoding="utf-8")
    (OUT / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    (OUT / "sitemap-images.xml").write_text(image_sitemap(), encoding="utf-8")
    (OUT / "robots.txt").write_text(robots(), encoding="utf-8")
    (OUT / "llms.txt").write_text(llms_txt(), encoding="utf-8")
    (OUT / (INDEXNOW_KEY + ".txt")).write_text(INDEXNOW_KEY, encoding="utf-8")
    (OUT / "CNAME").write_text(SITE_URL.split("/")[2] + "\n", encoding="utf-8")   # GitHub Pages custom domain
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print("wrote 404.html sitemap.xml sitemap-images.xml robots.txt llms.txt")


if __name__ == "__main__":
    main()
