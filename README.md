# iniq

Query and validate INI config files from the command line. Python
standard library only — no dependencies, Python 3.8+.

For shell scripts and CI steps that need one setting out of a config
file, or a sanity check that required settings exist, without writing
a throwaway parser each time.

## Usage

Given `app.ini`:

```ini
[server]
host = localhost
port = 8080

[database]
host = db.internal
name = app
```

```sh
python3 iniq.py app.ini --get server.port
# 8080

python3 iniq.py app.ini --sections
# server
# database

python3 iniq.py app.ini --keys server
# host
# port

# Which sections define a key?
python3 iniq.py app.ini --find host
# [server] host = localhost
# [database] host = db.internal

# Fail (exit 1) if required settings are missing — repeatable
python3 iniq.py app.ini --require server.port --require database.name

# Diff two configs key by key; exit 1 if they differ
python3 iniq.py app.ini --diff app.prod.ini
# [server] port: '8080' -> '9090'

# Whole file as JSON, or read from stdin
python3 iniq.py app.ini --json
cat app.ini | python3 iniq.py - --get server.host
```

Keys are case-insensitive (lowercased, matching `configparser`);
values are returned raw with no `%()` interpolation. A missing key
exits 1, a malformed or unreadable file exits 2.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## License

MIT
