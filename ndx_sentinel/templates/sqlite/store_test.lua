function test_schema_and_parameter_binding()
  sn.db.exec($schema)
  local row = sn.db.one("SELECT ? AS value", "quoted'value")
  assert(row.value == "quoted'value")
  local tables = sn.db.query("SELECT name FROM sqlite_master WHERE type = ? AND name = ?",
                             "table", "$store")
  assert(#tables == 1)
end
