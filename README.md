# IT Asset Register

A local checkout log for laptops, routers, printers, and other shared equipment. SQLite keeps the current owner and an append-only event trail. A return records the previous custodian; an assigned item must be checked in before retirement.

Requires Python 3.10 or newer. No packages to install.

### Try it

Use a fresh demo database so you don't change an existing register.

```sh
python asset_register.py --db demo.sqlite3 add LT-072 "ThinkPad T14" --serial T14DEMO
python asset_register.py --db demo.sqlite3 assign LT-072 "Service Desk"
python asset_register.py --db demo.sqlite3 list --state assigned
python asset_register.py --db demo.sqlite3 check-in LT-072
python asset_register.py --db demo.sqlite3 history LT-072
```

Asset tags are case-insensitive and unique. Supplied serials are unique, too. List and history print JSON; invalid actions exit 2 without adding an event.

This is a local lab tool, not a multi-user inventory service. Prefer team names or staff IDs; the database is not encrypted or protected from direct file edits. Keep it out of Git and use SQLite-aware backups.

### Test and extend

Run `python -m unittest -v`. Add a read-only `list --model` filter and a test that shows it can be combined with `--state`.
