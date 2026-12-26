import configparser
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import iniq

SAMPLE = """\
[server]
host = localhost
port = 8080

[database]
host = db.internal
name = app
"""


class TestLoad(unittest.TestCase):
    def test_sections_and_values(self):
        data = iniq.load_ini(SAMPLE)
        self.assertEqual(data["server"]["port"], "8080")
        self.assertEqual(data["database"]["name"], "app")

    def test_keys_lowercased(self):
        self.assertEqual(iniq.load_ini("[s]\nHost = x\n")["s"], {"host": "x"})

    def test_no_interpolation(self):
        data = iniq.load_ini("[s]\na = 1\nb = %(a)s2\n")
        self.assertEqual(data["s"]["b"], "%(a)s2")

    def test_defaults_not_duplicated_into_sections(self):
        data = iniq.load_ini("[DEFAULT]\ndebug = false\n[s]\nx = 1\n")
        self.assertEqual(data["DEFAULT"], {"debug": "false"})
        self.assertEqual(data["s"], {"x": "1"})

    def test_malformed_raises(self):
        with self.assertRaises(configparser.Error):
            iniq.load_ini("key without section = 1\n")


class TestQueries(unittest.TestCase):
    def setUp(self):
        self.data = iniq.load_ini(SAMPLE)

    def test_get_value(self):
        self.assertEqual(iniq.get_value(self.data, "server", "HOST"),
                         "localhost")
        self.assertIsNone(iniq.get_value(self.data, "server", "nope"))
        self.assertEqual(iniq.get_value(self.data, "x", "y", "dflt"), "dflt")

    def test_find_key_across_sections(self):
        self.assertEqual(dict(iniq.find_key(self.data, "host")),
                         {"server": "localhost", "database": "db.internal"})

    def test_missing_keys(self):
        self.assertEqual(
            iniq.missing_keys(self.data, ["server.port", "server.tls"]),
            ["server.tls"])

    def test_diff(self):
        other = iniq.load_ini(SAMPLE.replace("8080", "9090")
                              + "\n[cache]\nttl = 60\n")
        diff = iniq.diff_ini(self.data, other)
        self.assertEqual(diff["server"]["port"], ("8080", "9090"))
        self.assertEqual(diff["cache"]["ttl"], (None, "60"))
        self.assertEqual(iniq.diff_ini(self.data, self.data), {})


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = iniq.main(argv)
        return code, out.getvalue(), err.getvalue()

    def with_file(self, text=SAMPLE):
        tmp = tempfile.NamedTemporaryFile(
            "w", suffix=".ini", delete=False)
        tmp.write(text)
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink)
        return tmp.name

    def test_get(self):
        code, out, _ = self.run_cli([self.with_file(), "--get", "server.port"])
        self.assertEqual((code, out.strip()), (0, "8080"))

    def test_get_missing_exit_1(self):
        code, _, _ = self.run_cli([self.with_file(), "--get", "server.tls"])
        self.assertEqual(code, 1)

    def test_sections_and_keys(self):
        path = self.with_file()
        self.assertEqual(self.run_cli([path, "--sections"])[1].split(),
                         ["server", "database"])
        self.assertEqual(
            self.run_cli([path, "--keys", "server"])[1].split(),
            ["host", "port"])

    def test_require(self):
        path = self.with_file()
        self.assertEqual(
            self.run_cli([path, "--require", "server.port"])[0], 0)
        self.assertEqual(
            self.run_cli([path, "--require", "server.tls"])[0], 1)

    def test_json_dump(self):
        code, out, _ = self.run_cli([self.with_file(), "--json"])
        self.assertEqual(json.loads(out)["database"]["host"], "db.internal")

    def test_diff_exit_codes(self):
        a = self.with_file()
        b = self.with_file(SAMPLE.replace("8080", "9090"))
        self.assertEqual(self.run_cli([a, "--diff", a])[0], 0)
        code, out, _ = self.run_cli([a, "--diff", b])
        self.assertEqual(code, 1)
        self.assertIn("port", out)

    def test_missing_file_exit_2(self):
        self.assertEqual(self.run_cli(["/nonexistent/x.ini"])[0], 2)


if __name__ == "__main__":
    unittest.main()
