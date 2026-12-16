"""db/schema.sql stays in step with db/schema/*.sql and with every migration (standard library only).

Every migration must also be written into the matching db/schema/<area>.sql file, and db/schema.sql rebuilt with
`python3 db/scripts/build_schema.py`. These tests fail when either step is forgotten.
"""
import importlib.util
import re
import unittest
from pathlib import Path

DB = Path(__file__).resolve().parents[2] / "db"
SPEC = importlib.util.spec_from_file_location("build_schema", DB / "scripts/build_schema.py")
build_schema = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_schema)


def _code(sql: str) -> str:
    """SQL without -- comments."""
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


class SchemaFileTests(unittest.TestCase):
    def test_schema_sql_is_rebuilt_from_the_area_files(self):
        self.assertEqual((DB / "schema.sql").read_text(encoding="utf-8"), build_schema.build(),
                         "db/schema.sql is out of date: run python3 db/scripts/build_schema.py")

    def test_area_files_run_in_a_safe_order(self):
        names = [path.name for path in sorted((DB / "schema").glob("*.sql"))]
        self.assertEqual(names[0], "00_common.sql")
        self.assertEqual(names[-1], "90_security_storage.sql")
        for name in names:
            with self.subTest(name=name):
                self.assertRegex(name, r"^\d{2}_[a-z_]+\.sql$")

    def test_every_table_and_column_added_by_a_migration_is_in_the_schema(self):
        schema = _code((DB / "schema.sql").read_text(encoding="utf-8"))
        tables = {match[1].lower(): match[2] for match in re.finditer(r"CREATE TABLE (?:IF NOT EXISTS )?(\w+) \((.*?)\n\);", schema, re.S)}
        created: dict[str, str] = {}
        dropped: set[str] = set()
        added: list[tuple[str, str, str]] = []
        gone: set[tuple[str, str]] = set()
        for path in sorted((DB / "migrations").glob("*.sql")):
            sql = _code(path.read_text(encoding="utf-8"))
            for table in re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?(\w+)", sql, re.I):
                created[table.lower()] = path.name
                dropped.discard(table.lower())
            dropped.update(table.lower() for table in re.findall(r"DROP TABLE (?:IF EXISTS )?(\w+)", sql, re.I))
            for table, rest in re.findall(r"ALTER TABLE (?:IF EXISTS )?(?:ONLY )?(\w+)(.*?);", sql, re.I | re.S):
                added += [(table.lower(), column.lower(), path.name)
                          for column in re.findall(r"ADD COLUMN (?:IF NOT EXISTS )?(\w+)", rest, re.I)]
                gone.update((table.lower(), column.lower())
                            for column in re.findall(r"(?:DROP COLUMN (?:IF EXISTS )?|RENAME COLUMN )(\w+)", rest, re.I))
        for table, migration in created.items():
            if table not in dropped:
                with self.subTest(table=table):
                    self.assertIn(table, tables, f"{table} (from {migration}) is missing in db/schema/*.sql")
        for table, column, migration in added:
            if table in dropped or (table, column) in gone:
                continue
            with self.subTest(table=table, column=column):
                in_table = re.search(rf"^\s*{column}\s", tables.get(table, ""), re.M | re.I)
                altered = re.search(rf"ALTER TABLE {table} ADD COLUMN (?:IF NOT EXISTS )?{column}\b", schema, re.I)
                self.assertTrue(in_table or altered, f"{table}.{column} (from {migration}) is missing in db/schema/*.sql")


if __name__ == "__main__":
    unittest.main()
